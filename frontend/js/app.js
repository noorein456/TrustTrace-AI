
const API_BASE_URL = "http://127.0.0.1:8000";

// Sample data for testing the model comparison workflow.
const sampleData = {
    clean_train_data: [
        { feature1: 1, feature2: 2, label: 0 },
        { feature1: 2, feature2: 3, label: 0 },
        { feature1: 3, feature2: 2, label: 0 },
        { feature1: 2, feature2: 4, label: 0 },
        { feature1: 7, feature2: 8, label: 1 },
        { feature1: 8, feature2: 7, label: 1 },
        { feature1: 9, feature2: 8, label: 1 },
        { feature1: 8, feature2: 9, label: 1 }
    ],

    manipulated_train_data: [
        { feature1: 1, feature2: 2, label: 0 },
        { feature1: 2, feature2: 3, label: 0 },
        { feature1: 3, feature2: 2, label: 1 },
        { feature1: 2, feature2: 4, label: 0 },
        { feature1: 7, feature2: 8, label: 1 },
        { feature1: 8, feature2: 7, label: 0 },
        { feature1: 9, feature2: 8, label: 1 },
        { feature1: 8, feature2: 9, label: 1 }
    ],

    test_data: [
        { feature1: 1, feature2: 3, label: 0 },
        { feature1: 3, feature2: 3, label: 0 },
        { feature1: 7, feature2: 7, label: 1 },
        { feature1: 9, feature2: 9, label: 1 }
    ]
};


// Get HTML elements.
const connectionStatus = document.getElementById("connectionStatus");
const statusDot = document.querySelector(".status-dot");

const cleanDataInput = document.getElementById("cleanData");
const manipulatedDataInput = document.getElementById("manipulatedData");
const testDataInput = document.getElementById("testData");
const targetColumnInput = document.getElementById("targetColumn");

const sampleDataBtn = document.getElementById("sampleDataBtn");
const compareBtn = document.getElementById("compareBtn");
const refreshReportsBtn = document.getElementById("refreshReportsBtn");

const analysisMessage = document.getElementById("analysisMessage");
const resultsSection = document.getElementById("results");
const resultsContent = document.getElementById("resultsContent");
const reportsList = document.getElementById("reportsList");

const modelsEvaluated = document.getElementById("modelsEvaluated");
const reportsGenerated = document.getElementById("reportsGenerated");


// Display a message to the user.
function showMessage(message, type = "") {
    analysisMessage.textContent = message;
    analysisMessage.className = `message ${type}`;
}


// Safely format values received from the API.
function formatValue(value) {
    if (value === null || value === undefined) {
        return "—";
    }

    if (typeof value === "number") {
        return Number.isInteger(value)
            ? value.toString()
            : value.toFixed(4);
    }

    if (typeof value === "boolean") {
        return value ? "Yes" : "No";
    }

    if (Array.isArray(value)) {
        return value.map(formatValue).join(", ");
    }

    if (typeof value === "object") {
        return JSON.stringify(value);
    }

    return String(value);
}


// Convert an object into a readable results table.
function createResultTable(data) {
    if (!data || typeof data !== "object") {
        return `<p>${formatValue(data)}</p>`;
    }

    if (Array.isArray(data)) {
        return `
            <table class="result-table">
                <tbody>
                    ${data.map((item, index) => `
                        <tr>
                            <th>${index + 1}</th>
                            <td>${formatValue(item)}</td>
                        </tr>
                    `).join("")}
                </tbody>
            </table>
        `;
    }

    const entries = Object.entries(data);

    return `
        <table class="result-table">
            <tbody>
                ${entries.map(([key, value]) => {
                    const displayKey = key
                        .replaceAll("_", " ")
                        .replace(/\b\w/g, letter => letter.toUpperCase());

                    if (value && typeof value === "object") {
                        return `
                            <tr>
                                <th colspan="2">${displayKey}</th>
                            </tr>
                            <tr>
                                <td colspan="2">
                                    ${createResultTable(value)}
                                </td>
                            </tr>
                        `;
                    }

                    return `
                        <tr>
                            <th>${displayKey}</th>
                            <td>${formatValue(value)}</td>
                        </tr>
                    `;
                }).join("")}
            </tbody>
        </table>
    `;
}


// Display model comparison results.
function displayResults(data) {
    resultsContent.innerHTML = "";

    const modelData = data.models;

    if (!modelData) {
        resultsContent.innerHTML = `
            <div class="analysis-card">
                <h3>API Response</h3>
                ${createResultTable(data)}
            </div>
        `;
        resultsSection.hidden = false;
        return;
    }

    let models;

    if (Array.isArray(modelData)) {
        models = modelData.map((model, index) => ({
            name: model.model_name || model.name || `Model ${index + 1}`,
            details: model
        }));
    } else if (typeof modelData === "object") {
        models = Object.entries(modelData).map(([name, details]) => ({
            name,
            details
        }));
    } else {
        models = [{
            name: "Model Results",
            details: modelData
        }];
    }

    const resultGrid = document.createElement("div");
    resultGrid.className = "result-grid";

    models.forEach(model => {
        const card = document.createElement("div");
        card.className = "result-card";

        const heading = document.createElement("h3");
        heading.textContent = model.name
            .replaceAll("_", " ")
            .replace(/\b\w/g, letter => letter.toUpperCase());

        const content = document.createElement("div");
        content.innerHTML = createResultTable(model.details);

        card.appendChild(heading);
        card.appendChild(content);
        resultGrid.appendChild(card);
    });

    resultsContent.appendChild(resultGrid);

    // Display additional comparison information, if present.
    const additionalData = { ...data };
    delete additionalData.models;

    if (Object.keys(additionalData).length > 0) {
        const extraCard = document.createElement("div");
        extraCard.className = "result-card";
        extraCard.style.marginTop = "18px";

        const heading = document.createElement("h3");
        heading.textContent = "Evaluation Summary";

        const content = document.createElement("div");
        content.innerHTML = createResultTable(additionalData);

        extraCard.appendChild(heading);
        extraCard.appendChild(content);

        resultsContent.appendChild(extraCard);
    }

    modelsEvaluated.textContent = models.length;
    resultsSection.hidden = false;
}


// Load the sample datasets into the input fields.
sampleDataBtn.addEventListener("click", () => {
    cleanDataInput.value = JSON.stringify(
        sampleData.clean_train_data,
        null,
        2
    );

    manipulatedDataInput.value = JSON.stringify(
        sampleData.manipulated_train_data,
        null,
        2
    );

    testDataInput.value = JSON.stringify(
        sampleData.test_data,
        null,
        2
    );

    targetColumnInput.value = "label";

    showMessage("Sample datasets loaded successfully.", "success");
});


// Check the backend connection.
async function checkBackendConnection() {
    try {
        const response = await fetch(`${API_BASE_URL}/health`);

        if (!response.ok) {
            throw new Error("Backend is unavailable.");
        }

        connectionStatus.textContent = "Connected";
        statusDot.style.background = "#16a36a";

    } catch (error) {
        connectionStatus.textContent = "Disconnected";
        statusDot.style.background = "#dc5555";

        console.error("Backend connection error:", error);
    }
}


// Run model comparison.
compareBtn.addEventListener("click", async () => {
    try {
        const cleanData = JSON.parse(cleanDataInput.value);
        const manipulatedData = JSON.parse(manipulatedDataInput.value);
        const testData = JSON.parse(testDataInput.value);
        const targetColumn = targetColumnInput.value.trim();

        if (!Array.isArray(cleanData) ||
            !Array.isArray(manipulatedData) ||
            !Array.isArray(testData)) {
            throw new Error(
                "All three datasets must be JSON arrays."
            );
        }

        if (!targetColumn) {
            throw new Error("Please enter the target column name.");
        }

        const requestData = {
            clean_train_data: cleanData,
            manipulated_train_data: manipulatedData,
            test_data: testData,
            target_column: targetColumn
        };

        compareBtn.disabled = true;
        compareBtn.textContent = "Analyzing...";
        showMessage("Running model comparison. Please wait...");

        const response = await fetch(
            `${API_BASE_URL}/model-impact/compare`,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify(requestData)
            }
        );

        const result = await response.json();

        if (!response.ok) {
            const detail = result.detail || "Comparison failed.";
            throw new Error(
                typeof detail === "string"
                    ? detail
                    : JSON.stringify(detail)
            );
        }

        displayResults(result);

        showMessage(
            "Model comparison completed successfully. Report saved.",
            "success"
        );

        await loadReports();

    } catch (error) {
        showMessage(error.message, "error");
        console.error("Comparison error:", error);

    } finally {
        compareBtn.disabled = false;
        compareBtn.textContent = "Run Comparison";
    }
});


// Retrieve saved reports from the backend.
async function loadReports() {
    reportsList.innerHTML = `
        <p class="empty-state">Loading reports...</p>
    `;

    try {
        const response = await fetch(
            `${API_BASE_URL}/model-impact/reports`
        );

        if (!response.ok) {
            throw new Error("Unable to retrieve saved reports.");
        }

        const reports = await response.json();

        reportsGenerated.textContent = reports.length;

        if (reports.length === 0) {
            reportsList.innerHTML = `
                <p class="empty-state">
                    No reports available yet. Run a model comparison
                    to generate your first report.
                </p>
            `;
            return;
        }

        reportsList.innerHTML = "";

        reports.forEach(report => {
            const item = document.createElement("div");
            item.className = "report-item";

            const information = document.createElement("div");

            const heading = document.createElement("h4");
            heading.textContent = `Report #${report.id}`;

            const details = document.createElement("p");
            const date = report.created_at
                ? new Date(report.created_at).toLocaleString()
                : "Date unavailable";

            details.textContent =
                `Target: ${report.target_column} · ${date}`;

            information.appendChild(heading);
            information.appendChild(details);

            const identifier = document.createElement("span");
            identifier.className = "report-id";
            identifier.textContent = "Saved";

            item.appendChild(information);
            item.appendChild(identifier);

            reportsList.appendChild(item);
        });

    } catch (error) {
        reportsList.innerHTML = `
            <p class="empty-state">
                Could not load reports: ${formatValue(error.message)}
            </p>
        `;

        console.error("Report loading error:", error);
    }
}


// Refresh report history.
refreshReportsBtn.addEventListener("click", loadReports);


// Initialize dashboard.
document.addEventListener("DOMContentLoaded", () => {
    checkBackendConnection();
    loadReports();
});

// Also initialize immediately because this script is loaded at
// the end of the HTML body.
checkBackendConnection();
loadReports();
