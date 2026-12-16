
/* =========================================================
   TRUSTTRACE AI — FRONTEND / BACKEND INTEGRATION
   API: FastAPI
   ========================================================= */

const API_BASE_URL = "http://127.0.0.1:8000";

let currentDatasetId = localStorage.getItem("trusttrace_active_dataset") || "";
let datasets = JSON.parse(localStorage.getItem("trusttrace_datasets") || "[]");
let latestScan = null;
let latestComparison = null;

const viewContent = document.getElementById("viewContent");
const pageTitle = document.getElementById("pageTitle");
const pageDescription = document.getElementById("pageDescription");
const navLinks = document.querySelectorAll(".nav-link");

/* -------------------- GENERAL HELPERS -------------------- */

function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, char => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#039;"
    })[char]);
}

function humanize(value) {
    return String(value ?? "")
        .replace(/[_-]/g, " ")
        .replace(/\b\w/g, char => char.toUpperCase());
}

function showNotice(message, type = "") {
    return `<p class="notice ${type}">${escapeHTML(message)}</p>`;
}

function setNotice(id, message, type = "") {
    const element = document.getElementById(id);
    if (element) {
        element.className = `notice ${type}`;
        element.textContent = message;
    }
}

function setLoading(button, loading, originalText = "Please wait...") {
    if (!button) return;

    if (loading) {
        button.dataset.originalText = button.textContent;
        button.disabled = true;
        button.textContent = originalText;
    } else {
        button.disabled = false;
        button.textContent = button.dataset.originalText || "Submit";
    }
}

async function apiRequest(path, options = {}) {
    let response;

    try {
        response = await fetch(`${API_BASE_URL}${path}`, options);
    } catch (error) {
        throw new Error(
            "Cannot connect to the TrustTrace backend. Make sure the FastAPI server is running."
        );
    }

    const contentType = response.headers.get("content-type") || "";
    let data;

    if (contentType.includes("application/json")) {
        data = await response.json();
    } else {
        data = await response.text();
    }

    if (!response.ok) {
        const message = typeof data === "string"
            ? data
            : data.detail || data.message || JSON.stringify(data);

        throw new Error(`${response.status}: ${message}`);
    }

    return data;
}

function saveDatasets() {
    localStorage.setItem("trusttrace_datasets", JSON.stringify(datasets));
    localStorage.setItem("trusttrace_active_dataset", currentDatasetId);
}

function rememberDataset(dataset) {
    const index = datasets.findIndex(
        item => item.dataset_id === dataset.dataset_id
    );

    if (index >= 0) {
        datasets[index] = { ...datasets[index], ...dataset };
    } else {
        datasets.unshift(dataset);
    }

    currentDatasetId = dataset.dataset_id;
    saveDatasets();
    updateDashboardStats();
}

function getActiveDataset() {
    return datasets.find(item => item.dataset_id === currentDatasetId);
}

function requireDataset() {
    if (!currentDatasetId) {
        alert("Upload a dataset first.");
        navigateTo("datasets");
        return false;
    }

    return true;
}

function formatNumber(value, digits = 2) {
    const number = Number(value);

    if (!Number.isFinite(number)) return value ?? "—";

    return number.toLocaleString(undefined, {
        maximumFractionDigits: digits
    });
}

function formatPercent(value) {
    if (value === null || value === undefined || value === "") {
        return "—";
    }

    let number = Number(value);

    if (!Number.isFinite(number)) return escapeHTML(value);

    if (number <= 1) number *= 100;

    return `${number.toFixed(2)}%`;
}

function formatDate(value) {
    if (!value) return "—";

    const date = new Date(value);

    return Number.isNaN(date.getTime())
        ? String(value)
        : date.toLocaleString();
}

function objectTable(object, limit = 30) {
    if (!object || typeof object !== "object") {
        return `<p class="empty">${escapeHTML(object ?? "No information available.")}</p>`;
    }

    const entries = Array.isArray(object)
        ? object.slice(0, limit).map((value, index) => [index + 1, value])
        : Object.entries(object).slice(0, limit);

    if (!entries.length) {
        return `<p class="empty">No records available.</p>`;
    }

    return `
        <div class="table-wrap">
            <table class="data-table">
                <thead><tr><th>Property</th><th>Value</th></tr></thead>
                <tbody>
                    ${entries.map(([key, value]) => `
                        <tr>
                            <td>${escapeHTML(humanize(key))}</td>
                            <td>${escapeHTML(
                                typeof value === "object"
                                    ? JSON.stringify(value)
                                    : value
                            )}</td>
                        </tr>
                    `).join("")}
                </tbody>
            </table>
        </div>
    `;
}

function resultCard(title, value, description = "") {
    return `
        <article class="result-card">
            <h3>${escapeHTML(title)}</h3>
            <h2>${escapeHTML(value)}</h2>
            ${description ? `<p>${escapeHTML(description)}</p>` : ""}
        </article>
    `;
}

function sectionHeading(title, description) {
    return `
        <div class="section-head">
            <h2>${escapeHTML(title)}</h2>
            <p>${escapeHTML(description)}</p>
        </div>
    `;
}

/* -------------------- DASHBOARD -------------------- */

function updateDashboardStats() {
    const datasetCount = document.getElementById("datasetCount");
    const scanCount = document.getElementById("scanCount");
    const reportCount = document.getElementById("reportCount");

    if (datasetCount) {
        datasetCount.textContent = datasets.length;
    }

    if (scanCount) {
        scanCount.textContent = latestScan
            ? formatNumber(latestScan.review_required_count ?? 0, 0)
            : "—";
    }

    if (reportCount) {
        reportCount.textContent =
            localStorage.getItem("trusttrace_report_count") || "0";
    }
}

async function checkBackendConnection() {
    const status = document.getElementById("connectionStatus");
    const apiStatus = document.getElementById("apiStatus");
    const dot = document.querySelector(".connection .status-dot");

    try {
        await apiRequest("/health");

        if (status) status.textContent = "Backend connected";
        if (apiStatus) apiStatus.textContent = "Online";
        if (dot) dot.style.background = "#4ade80";
    } catch (error) {
        if (status) status.textContent = "Backend offline";
        if (apiStatus) apiStatus.textContent = "Offline";
        if (dot) dot.style.background = "#fb7185";
    }
}

/* -------------------- NAVIGATION -------------------- */

const pageInfo = {
    datasets: {
        title: "Dataset Workspace",
        description: "Upload, prepare, and inspect your machine learning dataset."
    },
    scan: {
        title: "Detection & Scan",
        description: "Inspect a prepared dataset for suspicious or potentially manipulated records."
    },
    simulate: {
        title: "Data Manipulation Simulation",
        description: "Run controlled manipulation scenarios and inspect the resulting detection output."
    },
    compare: {
        title: "Model Impact Analysis",
        description: "Compare model performance on clean and manipulated training data."
    },
    provenance: {
        title: "Dataset Provenance",
        description: "Inspect dataset fingerprints, version history, and recorded provenance events."
    }
};

function navigateTo(view) {
    if (!pageInfo[view]) view = "datasets";

    navLinks.forEach(link => {
        link.classList.toggle("active", link.dataset.view === view);
    });

    pageTitle.textContent = pageInfo[view].title;
    pageDescription.textContent = pageInfo[view].description;

    if (view === "datasets") renderDatasets();
    if (view === "scan") renderScan();
    if (view === "simulate") renderSimulate();
    if (view === "compare") renderCompare();
    if (view === "provenance") renderProvenance();
}

navLinks.forEach(link => {
    link.addEventListener("click", () => navigateTo(link.dataset.view));
});

/* -------------------- DATASET UPLOAD -------------------- */

function renderDatasets() {
    viewContent.innerHTML = `
        ${sectionHeading(
            "Upload your dataset",
            "Upload a CSV file. TrustTrace registers it, generates a SHA-256 fingerprint, and prepares it for integrity analysis."
        )}

        <div class="panel glass">
            <h3>Dataset registration</h3>

            <form id="uploadForm">
                <div class="field">
                    <label for="datasetFile">Choose CSV dataset</label>
                    <input type="file" id="datasetFile"
                        accept=".csv,text/csv" required>
                </div>

                <p class="notice">
                    You do not need to identify a target column.
                    TrustTrace can scan feature patterns and missing values
                    without requiring machine-learning labels.
                </p>

                <div class="actions">
                    <button class="btn btn-primary" id="uploadButton" type="submit">
                        Upload and Prepare Dataset
                    </button>
                </div>

                <div id="uploadStatus" aria-live="polite"></div>
            </form>
        </div>

        <div id="datasetSummary"></div>

        <div class="panel glass">
            <h3>Previously uploaded datasets</h3>
            <div id="datasetList"></div>
        </div>
    `;

    renderDatasetList();

    document.getElementById("uploadForm")
        .addEventListener("submit", uploadDataset);

    showActiveDatasetSummary();
}

async function uploadDataset(event) {
    event.preventDefault();

    const fileInput = document.getElementById("datasetFile");
    const button = document.getElementById("uploadButton");
    const status = document.getElementById("uploadStatus");

    const file = fileInput.files[0];

    if (!file) {
        setNotice("uploadStatus", "Choose a CSV file first.", "error");
        return;
    }

    if (!file.name.toLowerCase().endsWith(".csv")) {
        setNotice("uploadStatus", "Only CSV files are supported.", "error");
        return;
    }

    const formData = new FormData();
    formData.append("file", file);

    setLoading(button, true, "Uploading dataset...");
    status.innerHTML = showNotice("Uploading CSV and registering dataset...");

    try {
        const uploadResult = await apiRequest("/api/datasets/upload", {
            method: "POST",
            body: formData
        });

        const datasetId = uploadResult.dataset_id || uploadResult.id;

        if (!datasetId) {
            throw new Error("The upload response did not contain a dataset ID.");
        }

        const dataset = {
            dataset_id: datasetId,
            filename: uploadResult.filename || file.name,
            target_column: uploadResult.target_column || null,
            rows: uploadResult.rows ?? uploadResult.row_count ?? "—",
            columns: uploadResult.columns ?? uploadResult.column_count ?? "—",
            file_hash: uploadResult.sha256 || uploadResult.file_hash || "",
            version: uploadResult.version_number ?? uploadResult.version ?? 1,
            uploaded_at: new Date().toISOString()
        };

        rememberDataset(dataset);

        status.innerHTML = showNotice(
            "CSV uploaded successfully. Preparing the dataset..."
        );

        let profile = null;
        let preprocess = null;

        try {
            profile = await apiRequest(
                `/api/datasets/${encodeURIComponent(datasetId)}/profile`
            );
        } catch (error) {
            console.warn("Dataset profile could not be loaded:", error);
        }

        try {
            preprocess = await apiRequest(
                `/api/datasets/${encodeURIComponent(datasetId)}/preprocess`,
                {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({})
                }
            );
        } catch (error) {
            console.warn("Preprocessing response:", error.message);
        }

        dataset.profile = profile;
        dataset.preprocess = preprocess;

        rememberDataset(dataset);

        status.innerHTML = showNotice(
            preprocess
                ? "Dataset uploaded and preprocessing completed successfully."
                : "Dataset uploaded, but preprocessing could not be completed. Check the backend response.",
            preprocess ? "success" : "error"
        );

        showActiveDatasetSummary();
        renderDatasetList();
        updateDashboardStats();

    } catch (error) {
        status.innerHTML = showNotice(error.message, "error");
    } finally {
        setLoading(button, false);
    }
}

function showActiveDatasetSummary() {
    const container = document.getElementById("datasetSummary");
    if (!container) return;

    const dataset = getActiveDataset();

    if (!dataset) {
        container.innerHTML = `
            <div class="panel glass">
                <p class="empty">No active dataset selected. Upload a CSV to begin.</p>
            </div>
        `;
        return;
    }

    container.innerHTML = `
        <div class="panel glass">
            <h3>Active dataset</h3>

            <div class="grid-three">
                ${resultCard("File name", dataset.filename || "—")}
                ${resultCard("Rows", formatNumber(dataset.rows, 0))}
                ${resultCard("Columns", formatNumber(dataset.columns, 0))}
            </div>

            <div style="margin-top:18px">
                <p class="notice">
                    Dataset ID: ${escapeHTML(dataset.dataset_id)}
                </p>
                <p class="notice">
                    Integrity scanning does not require a target column.
                </p>
                <p class="notice">
                    Version: ${escapeHTML(dataset.version ?? "—")}
                </p>

                ${dataset.file_hash
                    ? `<p class="notice">SHA-256: ${escapeHTML(dataset.file_hash)}</p>`
                    : ""}
            </div>

            <div class="actions">
                <button class="btn btn-secondary"
                    onclick="navigateTo('scan')">Run detection</button>
                <button class="btn btn-secondary"
                    onclick="navigateTo('provenance')">View provenance</button>
            </div>
        </div>

        ${dataset.preprocess ? `
            <div class="panel glass">
                <h3>Preprocessing summary</h3>
                ${renderPreprocessSummary(dataset.preprocess)}
            </div>
            ${dataset.profile ? renderDatasetInsights(dataset.profile) : ""}
        ` : ""}
    `;
}

function renderDatasetInsights(profile) {
    const summary = Array.isArray(profile.dataset_summary)
        ? profile.dataset_summary
        : [];

    const suggestions = Array.isArray(profile.improvement_suggestions)
        ? profile.improvement_suggestions
        : [];

    if (!summary.length && !suggestions.length) return "";

    return `
        <div class="panel glass">
            <h3>What this dataset tells us</h3>

            <p class="notice">
                These observations are generated from the uploaded
                values and column patterns. They are descriptive,
                not a guarantee of the dataset's real-world meaning.
            </p>

            <ul class="insight-list">
                ${summary.map(item =>
                    `<li>${escapeHTML(item)}</li>`
                ).join("")}
            </ul>
        </div>

        <div class="panel glass">
            <h3>Suggested data improvements</h3>

            <ul class="insight-list">
                ${suggestions.map(item =>
                    `<li>${escapeHTML(item)}</li>`
                ).join("")}
            </ul>
        </div>
    `;
}


function renderPreprocessSummary(data) {
    const rowsBefore = data.rows_before ?? data.original_rows ?? "—";
    const rowsAfter = data.rows_after ?? data.processed_rows ?? "—";

    return `
        <div class="grid-three">
            ${resultCard("Rows before", formatNumber(rowsBefore, 0))}
            ${resultCard("Rows after", formatNumber(rowsAfter, 0))}
            ${resultCard(
                "Rows removed",
                rowsBefore !== "—" && rowsAfter !== "—"
                    ? formatNumber(Number(rowsBefore) - Number(rowsAfter), 0)
                    : "—"
            )}
        </div>

        ${data.notes
            ? `<p class="notice">${escapeHTML(
                Array.isArray(data.notes) ? data.notes.join("; ") : data.notes
            )}</p>`
            : ""}
    `;
}

function renderDatasetList() {
    const container = document.getElementById("datasetList");
    if (!container) return;

    if (!datasets.length) {
        container.innerHTML = `<p class="empty">No datasets uploaded yet.</p>`;
        return;
    }

    container.innerHTML = datasets.map(dataset => `
        <div class="report-row">
            <div>
                <strong>${escapeHTML(dataset.filename || "Dataset")}</strong>
                <p>${escapeHTML(dataset.dataset_id)} · ${escapeHTML(dataset.rows)} rows</p>
            </div>

            <button class="btn btn-secondary"
                onclick="selectDataset('${escapeHTML(dataset.dataset_id)}')">
                ${dataset.dataset_id === currentDatasetId ? "Selected" : "Use dataset"}
            </button>
        </div>
    `).join("");
}

function selectDataset(id) {
    currentDatasetId = id;
    saveDatasets();
    renderDatasets();
    updateDashboardStats();
}

/* -------------------- DETECTION / SCAN -------------------- */

function renderScan() {
    if (!requireDataset()) return;

    viewContent.innerHTML = `
        ${sectionHeading(
            "Dataset integrity scan",
            "TrustTrace examines the prepared dataset for unusual feature patterns and missing original values."
        )}

        <div class="panel glass">
            <h3>Ready to scan</h3>

            <p class="notice">
                Active dataset: ${escapeHTML(currentDatasetId)}
            </p>

            <p>
                No technical configuration is needed. TrustTrace uses its
                default detection settings and evaluates each record.
            </p>

            <p class="notice">
                A flagged record is a record that deserves closer inspection.
                It is not automatically proof of fraud or manipulation.
            </p>

            <div class="actions">
                <button class="btn btn-primary" id="runScanButton"
                    onclick="runDetection()">
                    Run integrity scan
                </button>
            </div>

            <div id="scanStatus"></div>
        </div>

        <div id="scanResults"></div>
    `;
}

async function runDetection() {
    const button = document.getElementById("runScanButton");

    setLoading(button, true, "Scanning dataset...");

    setNotice(
        "scanStatus",
        "TrustTrace is analysing the prepared dataset. This may take a little time for larger files."
    );

    try {
        const result = await apiRequest(
            `/api/datasets/${encodeURIComponent(currentDatasetId)}/detect`,
            {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({})
            }
        );

        latestScan = result;
        updateDashboardStats();

        document.getElementById("scanStatus").innerHTML =
            showNotice("Integrity scan completed successfully.", "success");

        displayDetectionResults(result, "scanResults");

    } catch (error) {
        setNotice("scanStatus", error.message, "error");
    } finally {
        setLoading(button, false);
    }
}

/*
 * Displays only records flagged for review.
 * No arbitrary first-50-record limit is applied.
 */
function displayDetectionResults(result, containerId) {
    const container = document.getElementById(containerId);
    if (!container) return;

    const records = Array.isArray(result.records)
        ? result.records
        : [];

    const isFlagged = record =>
        record.review_status === "review_required" ||
        record.review_required === true ||
        record.flagged === true;

    const flaggedRecords = records.filter(isFlagged);

    const total = Number(
        result.record_count ?? result.total_records ?? records.length
    );

    const flaggedCount = Number(
        result.review_required_count ?? flaggedRecords.length
    );

    const notFlaggedCount = Number(
        result.not_flagged_count ?? Math.max(0, total - flaggedCount)
    );

    const flaggedPercentage = total > 0
        ? (flaggedCount / total) * 100
        : 0;

    const recordRows = flaggedRecords.map((record, index) => {
        const recordId = record.record_id ?? index + 1;
        const score = record.suspiciousness_score ??
            record.anomaly_score ??
            record.score ??
            0;

        const explanation = Array.isArray(record.explanation)
            ? record.explanation.join("; ")
            : record.explanation ||
              record.reason ||
              "The detector identified an unusual pattern.";

        return `
            <tr>
                <td>${escapeHTML(recordId)}</td>
                <td>${escapeHTML(formatPercent(score))}</td>
                <td>${escapeHTML(explanation)}</td>
                <td>
                    <span class="tag">Review required</span>
                </td>
            </tr>
        `;
    }).join("");

    const labelExplanation = result.label_consistency_available
        ? "Label consistency was also evaluated."
        : "No target column was provided, so the scan evaluated feature patterns and missingness without label comparison.";

    let recordsSection = "";

    if (flaggedRecords.length > 0) {
        recordsSection = `
            <div class="table-wrap">
                <table class="data-table">
                    <thead>
                        <tr>
                            <th>Record ID</th>
                            <th>Suspiciousness score</th>
                            <th>Why it was flagged</th>
                            <th>Review status</th>
                        </tr>
                    </thead>
                    <tbody>${recordRows}</tbody>
                </table>
            </div>

            <p class="notice">
                Showing all ${flaggedRecords.length} flagged records returned by the detector.
                Records that were not flagged are excluded from this table.
            </p>
        `;
    } else if (flaggedCount > 0) {
        recordsSection = `
            <p class="notice">
                The detector reports ${formatNumber(flaggedCount, 0)} records
                requiring review, but did not return their individual record
                details. The summary is shown above; the backend response
                needs to include the flagged record details to display them here.
            </p>
        `;
    } else {
        recordsSection = `
            <p class="notice success">
                No records were flagged for review in this scan.
            </p>
        `;
    }

    container.innerHTML = `
        <div class="panel glass">
            <h3>Detection results</h3>

            <div class="grid-three">
                ${resultCard(
                    "Records analysed",
                    formatNumber(total, 0),
                    "Records examined by the detector"
                )}

                ${resultCard(
                    "Flagged for review",
                    formatNumber(flaggedCount, 0),
                    `${flaggedPercentage.toFixed(1)}% of analysed records`
                )}

                ${resultCard(
                    "Not flagged",
                    formatNumber(notFlaggedCount, 0),
                    "Records below the review threshold"
                )}
            </div>

            <p class="notice">
                ${escapeHTML(labelExplanation)}
            </p>

            <p class="notice">
                The suspiciousness score measures how strongly a record
                matches the detector's anomaly criteria. It is not a
                probability of fraud and is not proof of malicious manipulation.
            </p>
        </div>

        <div class="panel glass">
            <h3>How to interpret the results</h3>

            <p>
                <strong>Flagged for review:</strong>
                these records have unusual patterns that deserve investigation.
            </p>

            <p>
                <strong>Not flagged:</strong>
                these records did not cross the detector's review threshold.
                This does not guarantee that they are completely free of issues.
            </p>

            <p>
                <strong>Detection explanation:</strong>
                describes the indicator that contributed to a record's score.
            </p>
        </div>

        <div class="panel glass">
            <h3>Flagged records requiring review</h3>
            ${recordsSection}
        </div>
    `;
}


/* -------------------- SIMULATION -------------------- */

function getSimulationDescription(attackType) {
    const descriptions = {
        feature_manipulation:
            "Feature manipulation changes selected values in existing records. For example, a property's recorded value could be artificially increased or decreased. This helps test whether TrustTrace can identify unusual changes to existing data.",

        data_injection:
            "Data injection adds new records to a dataset. In this simulation, copies of selected existing records are created and their feature values are altered. This represents a situation where fabricated or manipulated records are inserted into a dataset.",

        label_flipping:
            "Label flipping changes the category or outcome assigned to existing records. For example, a record labelled Low could be changed to High. This simulates incorrect labels being introduced into machine-learning training data."
    };

    return descriptions[attackType] ||
        "Select a simulation scenario to see its explanation.";
}


async function loadSimulationTargetColumns() {
    const select = document.getElementById("simulationTargetColumn");

    if (!select) return;

    select.innerHTML = `<option value="">Loading dataset columns...</option>`;

    try {
        const profile = await apiRequest(
            `/api/datasets/${encodeURIComponent(currentDatasetId)}/profile`
        );

        const columns = profile.column_names ||
            Object.keys(profile.column_types || {});

        if (!columns.length) {
            select.innerHTML =
                `<option value="">No columns available</option>`;
            return;
        }

        select.innerHTML = `
            <option value="">Choose the target column</option>
            ${columns.map(column => `
                <option value="${escapeHTML(column)}">
                    ${escapeHTML(column)}
                </option>
            `).join("")}
        `;

    } catch (error) {
        select.innerHTML =
            `<option value="">Could not load dataset columns</option>`;

        setNotice(
            "simulationStatus",
            `Could not retrieve dataset columns: ${error.message}`,
            "error"
        );
    }
}


function renderSimulate() {
    if (!requireDataset()) return;

    viewContent.innerHTML = `
        ${sectionHeading(
            "Controlled manipulation simulation",
            "Apply a controlled data manipulation scenario to a copy of the prepared dataset and inspect how the detector responds."
        )}

        <div class="panel glass">
            <h3>Choose a simulation</h3>

            <p class="notice">
                Simulations do not overwrite your original uploaded CSV.
                The default simulation affects approximately 10% of records.
            </p>

            <div class="field">
                <label for="attackType">Manipulation scenario</label>

                <select id="attackType">
                    <option value="feature_manipulation">
                        Feature manipulation
                    </option>

                    <option value="data_injection">
                        Data injection
                    </option>

                    <option value="label_flipping">
                        Label flipping
                    </option>
                </select>
            </div>

            <div class="panel glass" id="simulationExplanation">
                <h3>What does feature manipulation mean?</h3>
                <p>${escapeHTML(
                    getSimulationDescription("feature_manipulation")
                )}</p>
            </div>

            <div class="field" id="simulationTargetField"
                style="display:none">

                <label for="simulationTargetColumn">
                    Select the target column
                </label>

                <select id="simulationTargetColumn">
                    <option value="">Choose the target column</option>
                </select>

                <p class="notice">
                    Choose the column containing the actual category or
                    outcome labels, such as Class, Category, or Outcome.
                </p>
            </div>

            <p class="notice">
                Feature manipulation and data injection do not require
                a target column. Label flipping does.
            </p>

            <div class="actions">
                <button class="btn btn-primary" id="runSimulationButton"
                    onclick="runSimulation()">
                    Run simulation
                </button>
            </div>

            <div id="simulationStatus"></div>
        </div>

        <div id="simulationResults"></div>
        <div id="simulationDetectionResults"></div>
    `;

    const attackSelect = document.getElementById("attackType");
    const targetField = document.getElementById("simulationTargetField");

    attackSelect.addEventListener("change", async () => {
        const selectedType = attackSelect.value;

        const titles = {
            feature_manipulation: "What does feature manipulation mean?",
            data_injection: "What does data injection mean?",
            label_flipping: "What does label flipping mean?"
        };

        document.getElementById("simulationExplanation").innerHTML = `
            <h3>${escapeHTML(titles[selectedType])}</h3>
            <p>${escapeHTML(getSimulationDescription(selectedType))}</p>
        `;

        if (selectedType === "label_flipping") {
            targetField.style.display = "block";
            await loadSimulationTargetColumns();
        } else {
            targetField.style.display = "none";
        }
    });
}


async function runSimulation() {
    const button = document.getElementById("runSimulationButton");
    const attackType = document.getElementById("attackType").value;
    const description = getSimulationDescription(attackType);

    const body = {
        attack_simulation: attackType,
        attack_fraction: 0.10
    };

    // Label flipping requires a user-selected target column.
    if (attackType === "label_flipping") {
        const targetColumn =
            document.getElementById("simulationTargetColumn").value;

        if (!targetColumn) {
            setNotice(
                "simulationStatus",
                "Please select the target column before running label flipping.",
                "error"
            );
            return;
        }

        body.target_column = targetColumn;
    }

    setLoading(button, true, "Running simulation...");

    setNotice(
        "simulationStatus",
        "Applying the selected scenario to a temporary copy and running detection..."
    );

    try {
        const result = await apiRequest(
            `/api/datasets/${encodeURIComponent(currentDatasetId)}/detect`,
            {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(body)
            }
        );

        // Update the dashboard with the latest detection result.
        latestScan = result;
        updateDashboardStats();

        document.getElementById("simulationStatus").innerHTML =
            showNotice(
                "Simulation and detection completed successfully.",
                "success"
            );

        const container =
            document.getElementById("simulationResults");

        container.innerHTML = `
            <div class="panel glass">
                <h3>Simulation report</h3>

                <div class="grid-three">
                    ${resultCard(
                        "Scenario",
                        humanize(attackType)
                    )}

                    ${resultCard(
                        "Affected data",
                        "Approximately 10%",
                        "Default simulation fraction"
                    )}

                    ${resultCard(
                        "Records flagged",
                        formatNumber(
                            result.review_required_count ?? 0,
                            0
                        ),
                        "Records requiring further inspection"
                    )}
                </div>

                ${attackType === "label_flipping" ? `
                    <p class="notice">
                        Target column: ${escapeHTML(result.target_column)}
                    </p>
                ` : ""}

                <div class="panel glass">
                    <h3>What happened in this simulation?</h3>
                    <p>${escapeHTML(description)}</p>
                </div>

                <p class="notice">
                    This is a controlled simulation result. It is not
                    evidence that the original uploaded file was
                    maliciously altered.
                </p>
            </div>
        `;

        displayDetectionResults(
            result,
            "simulationDetectionResults"
        );

    } catch (error) {
        setNotice("simulationStatus", error.message, "error");

    } finally {
        setLoading(button, false);
    }
}

/* -------------------- CSV PARSING FOR MODEL IMPACT -------------------- */

function parseCSV(text) {
    const rows = [];
    let row = [];
    let cell = "";
    let insideQuotes = false;

    for (let i = 0; i < text.length; i++) {
        const char = text[i];
        const next = text[i + 1];

        if (char === '"' && insideQuotes && next === '"') {
            cell += '"';
            i++;
        } else if (char === '"') {
            insideQuotes = !insideQuotes;
        } else if (char === "," && !insideQuotes) {
            row.push(cell);
            cell = "";
        } else if (
            (char === "\n" || char === "\r") &&
            !insideQuotes
        ) {
            if (char === "\r" && next === "\n") i++;

            row.push(cell);

            if (row.some(value => value.trim() !== "")) {
                rows.push(row);
            }

            row = [];
            cell = "";
        } else {
            cell += char;
        }
    }

    row.push(cell);

    if (row.some(value => value.trim() !== "")) {
        rows.push(row);
    }

    if (rows.length < 2) {
        throw new Error(
            "The CSV file must contain a header and at least one data row."
        );
    }

    const headers = rows[0].map(
        value => value.trim().replace(/^\uFEFF/, "")
    );

    return rows.slice(1).map(values => {
        const record = {};

        headers.forEach((header, index) => {
            const value = (values[index] ?? "").trim();

            if (value === "") {
                record[header] = null;
            } else if (!Number.isNaN(Number(value))) {
                record[header] = Number(value);
            } else {
                record[header] = value;
            }
        });

        return record;
    });
}

async function readCSVFile(inputId) {
    const input = document.getElementById(inputId);
    const file = input?.files?.[0];

    if (!file) {
        throw new Error(
            `Please select ${input?.dataset.label || "all required CSV files"}.`
        );
    }

    return parseCSV(await file.text());
}

/* -------------------- MODEL IMPACT COMPARISON -------------------- */

function renderCompare() {
    viewContent.innerHTML = `
        ${sectionHeading(
            "Compare clean and manipulated training data",
            "Evaluate models trained on clean and manipulated data using the same untouched test dataset."
        )}

        <div class="panel glass">
            <h3>Experiment datasets</h3>

            <div class="field">
                <label for="cleanFile">1. Clean training dataset</label>
                <input type="file" id="cleanFile" accept=".csv"
                    data-label="the clean training CSV">
                <p class="notice" id="cleanStatus">
                    Select the original, clean training data.
                </p>
            </div>

            <div class="field">
                <label for="manipulatedFile">2. Manipulated training dataset</label>
                <input type="file" id="manipulatedFile" accept=".csv"
                    data-label="the manipulated training CSV">
                <p class="notice" id="manipulatedStatus">
                    Select the manipulated training data.
                </p>
            </div>

            <div class="field">
                <label for="testFile">3. Untouched test dataset</label>
                <input type="file" id="testFile" accept=".csv"
                    data-label="the test CSV">
                <p class="notice" id="testStatus">
                    Select the same untouched test dataset used for both evaluations.
                </p>
            </div>

            <div class="field">
                <label for="compareTarget">Target column</label>
                <input type="text" id="compareTarget"
                    value="recovery_performance"
                    placeholder="Example: recovery_performance">
                <p class="notice">
                    This field is needed for supervised model training.
                    It is separate from the target-free integrity scan.
                </p>
            </div>

            <div class="actions">
                <button class="btn btn-primary" id="compareButton"
                    onclick="runComparison()">
                    Run model impact analysis
                </button>
            </div>

            <div id="compareStatus"></div>
        </div>

        <div id="comparisonResults"></div>

        <div class="panel glass">
            <div class="report-row">
                <div>
                    <strong>Saved model impact reports</strong>
                    <p>Reports retrieved from the backend database.</p>
                </div>

                <button class="btn btn-secondary" onclick="loadReports()">
                    Refresh reports
                </button>
            </div>

            <div id="savedReports">
                <p class="empty">Click refresh to retrieve saved reports.</p>
            </div>
        </div>
    `;

    ["cleanFile", "manipulatedFile", "testFile"].forEach(id => {
        document.getElementById(id).addEventListener("change", event => {
            const file = event.target.files[0];

            const statusId = {
                cleanFile: "cleanStatus",
                manipulatedFile: "manipulatedStatus",
                testFile: "testStatus"
            }[id];

            setNotice(
                statusId,
                file ? `Selected: ${file.name}` : "No file selected.",
                file ? "success" : ""
            );
        });
    });
}

async function runComparison() {
    const button = document.getElementById("compareButton");
    const targetColumn = document.getElementById("compareTarget").value.trim();

    if (!targetColumn) {
        setNotice("compareStatus", "Enter the target column.", "error");
        return;
    }

    setLoading(button, true, "Analysing model performance...");
    setNotice("compareStatus", "Reading the three CSV files...");

    try {
        const [clean, manipulated, test] = await Promise.all([
            readCSVFile("cleanFile"),
            readCSVFile("manipulatedFile"),
            readCSVFile("testFile")
        ]);

        setNotice(
            "compareStatus",
            "Sending datasets to the model impact API..."
        );

        const result = await apiRequest("/model-impact/compare", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                target_column: targetColumn,
                clean_train_data: clean,
                manipulated_train_data: manipulated,
                test_data: test
            })
        });

        latestComparison = result;

        const reportCount =
            Number(localStorage.getItem("trusttrace_report_count") || 0) + 1;

        localStorage.setItem(
            "trusttrace_report_count",
            String(reportCount)
        );

        updateDashboardStats();

        document.getElementById("compareStatus").innerHTML =
            showNotice(
                "Model impact analysis completed and submitted to the backend.",
                "success"
            );

        renderComparisonResults(result);
        loadReports();

    } catch (error) {
        setNotice("compareStatus", error.message, "error");
    } finally {
        setLoading(button, false);
    }
}

function metricDelta(clean, manipulated) {
    if (clean === undefined || manipulated === undefined) return "—";

    const a = Number(clean);
    const b = Number(manipulated);

    if (!Number.isFinite(a) || !Number.isFinite(b)) return "—";

    const difference = (a - b) * 100;

    return `${difference >= 0 ? "+" : ""}${difference.toFixed(2)} percentage points`;
}

function renderComparisonResults(result) {
    const container = document.getElementById("comparisonResults");
    if (!container) return;

    const models = result.models || {};

    const modelEntries = Object.entries(models);

    if (!modelEntries.length) {
        container.innerHTML = `
            <div class="panel glass">
                <h3>Model impact results</h3>
                <p class="empty">
                    The backend returned no model comparison details.
                </p>
                ${objectTable(result)}
            </div>
        `;
        return;
    }

    const modelCards = modelEntries.map(([modelName, model]) => {
        const clean = model.clean_model || {};
        const manipulated = model.manipulated_model || {};
        const impact = model.impact || {};

        return `
            <div class="panel glass">
                <h3>${escapeHTML(humanize(modelName))}</h3>

                <div class="grid-two">
                    <article class="result-card">
                        <h3>Clean training data</h3>
                        <p>Accuracy: <strong>${escapeHTML(formatPercent(clean.accuracy))}</strong></p>
                        <p>F1 score: <strong>${escapeHTML(formatPercent(clean.f1_score))}</strong></p>
                        <p>Precision: <strong>${escapeHTML(formatPercent(clean.precision))}</strong></p>
                        <p>Recall: <strong>${escapeHTML(formatPercent(clean.recall))}</strong></p>
                    </article>

                    <article class="result-card">
                        <h3>Manipulated training data</h3>
                        <p>Accuracy: <strong>${escapeHTML(formatPercent(manipulated.accuracy))}</strong></p>
                        <p>F1 score: <strong>${escapeHTML(formatPercent(manipulated.f1_score))}</strong></p>
                        <p>Precision: <strong>${escapeHTML(formatPercent(manipulated.precision))}</strong></p>
                        <p>Recall: <strong>${escapeHTML(formatPercent(manipulated.recall))}</strong></p>
                    </article>
                </div>

                <h3 style="margin-top:18px">Performance impact</h3>

                <div class="grid-two">
                    ${resultCard(
                        "Accuracy change",
                        impact.accuracy !== undefined
                            ? `${impact.accuracy >= 0 ? "+" : ""}${(impact.accuracy * 100).toFixed(2)} pp`
                            : metricDelta(clean.accuracy, manipulated.accuracy),
                        "Clean model minus manipulated model"
                    )}

                    ${resultCard(
                        "F1 score change",
                        impact.f1_score !== undefined
                            ? `${impact.f1_score >= 0 ? "+" : ""}${(impact.f1_score * 100).toFixed(2)} pp`
                            : metricDelta(clean.f1_score, manipulated.f1_score),
                        "Clean model minus manipulated model"
                    )}
                </div>
            </div>
        `;
    }).join("");

    container.innerHTML = `
        <div class="panel glass">
            <h3>Experiment overview</h3>

            <div class="grid-three">
                ${resultCard(
                    "Target column",
                    result.target_column || "—"
                )}

                ${resultCard(
                    "Test samples",
                    formatNumber(result.test_samples ?? "—", 0)
                )}

                ${resultCard(
                    "Evaluation method",
                    result.evaluation_method
                        ? humanize(result.evaluation_method)
                        : "Same test dataset"
                )}
            </div>

            <p class="notice">
                Both models are evaluated using the same untouched test dataset.
                A negative impact value means performance decreased after
                training with manipulated data.
            </p>
        </div>

        ${modelCards}
    `;
}

async function loadReports() {
    const container = document.getElementById("savedReports");
    if (!container) return;

    container.innerHTML =
        `<p class="empty">Loading reports from backend...</p>`;

    try {
        const result = await apiRequest("/model-impact/reports");

        const reports = Array.isArray(result)
            ? result
            : result.reports || result.items || [];

        if (!reports.length) {
            container.innerHTML =
                `<p class="empty">No saved model impact reports were returned by the backend.</p>`;
            return;
        }

        container.innerHTML = reports.map((report, index) => `
            <div class="report-row">
                <div>
                    <strong>Model impact report ${index + 1}</strong>
                    <p>${escapeHTML(formatDate(
                        report.created_at ||
                        report.timestamp ||
                        report.generated_at
                    ))}</p>
                    <p>${escapeHTML(
                        report.dataset_id ||
                        report.target_column ||
                        "Saved experiment"
                    )}</p>
                </div>

                <span class="tag">Saved</span>
            </div>
        `).join("");

    } catch (error) {
        container.innerHTML = showNotice(error.message, "error");
    }
}

/* -------------------- PROVENANCE -------------------- */

function renderProvenance() {
    if (!requireDataset()) return;

    viewContent.innerHTML = `
        ${sectionHeading(
            "Dataset history and integrity",
            "Inspect dataset fingerprints, version history, recorded provenance events, and the lineage graph."
        )}

        <div class="panel glass">
            <h3>Selected dataset</h3>

            <p class="notice">
                Dataset ID: ${escapeHTML(currentDatasetId)}
            </p>

            <div class="actions">
                <button class="btn btn-primary" id="loadProvenanceButton"
                    onclick="loadProvenance()">
                    Load provenance information
                </button>
            </div>

            <div id="provenanceStatus"></div>
        </div>

        <div id="provenanceResults"></div>
    `;
}

async function loadProvenance() {
    const button = document.getElementById("loadProvenanceButton");

    setLoading(button, true, "Retrieving history...");

    const id = encodeURIComponent(currentDatasetId);

    try {
        const [
            provenanceResult,
            versionsResult,
            graphResult
        ] = await Promise.all([
            apiRequest(`/api/datasets/${id}/provenance`),
            apiRequest(`/api/datasets/${id}/versions`),
            apiRequest(`/api/datasets/${id}/graph`)
        ]);

        document.getElementById("provenanceStatus").innerHTML =
            showNotice(
                "Provenance information retrieved from the backend.",
                "success"
            );

        displayProvenance(
            provenanceResult,
            versionsResult,
            graphResult
        );

    } catch (error) {
        setNotice("provenanceStatus", error.message, "error");
    } finally {
        setLoading(button, false);
    }
}

function displayProvenance(
    provenanceResult,
    versionsResult,
    graphResult
) {
    const container = document.getElementById("provenanceResults");

    const events = provenanceResult.provenance ||
        provenanceResult.events ||
        provenanceResult.items ||
        [];

    const versions = versionsResult.versions ||
        versionsResult.items ||
        [];

    const nodes = graphResult.nodes || [];
    const edges = graphResult.edges || [];

    const eventRows = events.map(event => `
        <tr>
            <td>${escapeHTML(humanize(
                event.event_type || event.type || "Event"
            ))}</td>
            <td>${escapeHTML(event.description || "—")}</td>
            <td>${escapeHTML(formatDate(
                event.timestamp || event.created_at
            ))}</td>
            <td>${escapeHTML(event.version_id ?? "—")}</td>
        </tr>
    `).join("");

    const versionRows = versions.map(version => `
        <tr>
            <td>${escapeHTML(
                version.version_number ?? version.version_id ?? "—"
            )}</td>
            <td>${escapeHTML(version.hash_algorithm || "SHA-256")}</td>
            <td style="word-break:break-all">
                ${escapeHTML(version.file_hash || version.hash || "—")}
            </td>
            <td>${escapeHTML(formatDate(version.created_at))}</td>
        </tr>
    `).join("");

    container.innerHTML = `
        <div class="panel glass">
            <h3>Provenance overview</h3>

            <div class="grid-three">
                ${resultCard("Recorded events", formatNumber(events.length, 0))}
                ${resultCard("Dataset versions", formatNumber(versions.length, 0))}
                ${resultCard("Graph connections", formatNumber(edges.length, 0))}
            </div>
        </div>

        <div class="panel glass">
            <h3>Recorded provenance events</h3>

            ${events.length ? `
                <div class="table-wrap">
                    <table class="data-table">
                        <thead>
                            <tr>
                                <th>Event</th>
                                <th>Description</th>
                                <th>Timestamp</th>
                                <th>Version ID</th>
                            </tr>
                        </thead>
                        <tbody>${eventRows}</tbody>
                    </table>
                </div>
            ` : `
                <p class="empty">No provenance events were returned.</p>
            `}
        </div>

        <div class="panel glass">
            <h3>Version history and fingerprints</h3>

            ${versions.length ? `
                <div class="table-wrap">
                    <table class="data-table">
                        <thead>
                            <tr>
                                <th>Version</th>
                                <th>Algorithm</th>
                                <th>File fingerprint</th>
                                <th>Created</th>
                            </tr>
                        </thead>
                        <tbody>${versionRows}</tbody>
                    </table>
                </div>
            ` : `
                <p class="empty">No dataset versions were returned.</p>
            `}
        </div>

        <div class="panel glass">
            <h3>Provenance graph</h3>

            <p class="notice">
                The graph currently contains ${nodes.length} event node(s)
                and ${edges.length} connection(s).
            </p>

            ${nodes.length ? `
                <div class="table-wrap">
                    <table class="data-table">
                        <thead>
                            <tr>
                                <th>Event ID</th>
                                <th>Event type</th>
                                <th>Timestamp</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${nodes.map(node => `
                                <tr>
                                    <td>${escapeHTML(node.id)}</td>
                                    <td>${escapeHTML(humanize(
                                        node.event_type || node.type
                                    ))}</td>
                                    <td>${escapeHTML(formatDate(node.timestamp))}</td>
                                </tr>
                            `).join("")}
                        </tbody>
                    </table>
                </div>
            ` : `
                <p class="empty">No graph nodes were returned.</p>
            `}

            ${edges.length
                ? `<p class="notice success">Recorded lineage connections: ${edges.length}</p>`
                : `<p class="notice">No lineage connections have been recorded yet. The graph currently shows only the events available in the backend.</p>`
            }
        </div>
    `;
}

/* -------------------- INITIALIZATION -------------------- */

document.addEventListener("DOMContentLoaded", () => {
    updateDashboardStats();
    checkBackendConnection();
    navigateTo("datasets");
});
