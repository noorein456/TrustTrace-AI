
const API_BASE_URL = "http://127.0.0.1:8000";

const viewContent = document.getElementById("viewContent");
const navLinks = document.querySelectorAll(".nav-link");

const pageInfo = {
  datasets: {
    title: "Datasets",
    description: "Manage and inspect your machine learning datasets."
  },
  scan: {
    title: "Pipeline Scan",
    description: "Inspect training pipelines for suspicious data manipulation."
  },
  simulate: {
    title: "Simulation",
    description: "Explore the impact of manipulated training data."
  },
  compare: {
    title: "Model Impact",
    description: "Compare model performance on clean and manipulated data."
  },
  provenance: {
    title: "Data Provenance",
    description: "Trace dataset origins and transformations."
  }
};

let latestComparison = null;

let uploadedDatasets = {};

try {
  uploadedDatasets = JSON.parse(
    localStorage.getItem("trusttrace_datasets") || "{}"
  );
} catch {
  uploadedDatasets = {};
}


function setText(id, value) {
  const element = document.getElementById(id);
  if (element) element.textContent = value;
}

function showNotice(message, type = "info") {
  const notice = document.getElementById("notice");
  if (!notice) return;

  notice.textContent = message;
  notice.className = `notice ${type}`;
  notice.hidden = false;
}


function renderPlaceholder(title, description, member) {
  const details = {
    "Member 1": {
      icon: "📁",
      features: ["Dataset registration", "Dataset validation", "Dataset statistics"]
    },
    "Member 3": {
      icon: "🔍",
      features: ["Pipeline scanning", "Manipulation detection", "Security findings"]
    },
    "Team integration": {
      icon: "🧪",
      features: ["Manipulation scenarios", "Experiment configuration", "Impact analysis"]
    },
    "Member 2": {
      icon: "🔗",
      features: ["Dataset lineage", "Transformation history", "Provenance verification"]
    }
  };

  const item = details[member] || details["Team integration"];

  viewContent.innerHTML = `
    <div class="panel coming-soon-panel">
      <div class="coming-icon">${item.icon}</div>
      <div class="tag">MODULE INTEGRATION PENDING</div>
      <h2>${title}</h2>
      <p>${description}</p>

      <h3>Planned capabilities</h3>
      <div class="coming-features">
        ${item.features.map(feature =>
          `<div class="coming-feature">
            <span>✦</span> ${feature}
          </div>`
        ).join("")}
      </div>

      <div class="coming-footer">
        <span class="coming-dot"></span>
        Awaiting ${member} module integration
      </div>
    </div>
  `;
}



function renderDatasets() {
  viewContent.innerHTML = `
    <div class="section-head">
      <div>
        <div class="tag">Dataset management</div>
        <h2>Dataset Workspace</h2>
        <p>Upload the three datasets required for model impact evaluation.</p>
      </div>
    </div>

    <div class="grid-three">
      <div class="panel">
        <h3>Clean Training Data</h3>
        <p class="muted">Original, unmanipulated training records.</p>
        <input type="file" id="cleanFile" accept=".csv">
        <p id="cleanStatus" class="muted">No file uploaded</p>
      </div>

      <div class="panel">
        <h3>Manipulated Training Data</h3>
        <p class="muted">Training records containing manipulated values.</p>
        <input type="file" id="manipulatedFile" accept=".csv">
        <p id="manipulatedStatus" class="muted">No file uploaded</p>
      </div>

      <div class="panel">
        <h3>Untouched Test Data</h3>
        <p class="muted">Independent test records used for evaluation.</p>
        <input type="file" id="testFile" accept=".csv">
        <p id="testStatus" class="muted">No file uploaded</p>
      </div>
    </div>

    <div class="panel" style="margin-top:22px">
      <h3>Dataset upload status</h3>
      <p id="datasetSummary" class="muted"></p>
      <button class="btn primary" id="goToCompare">Continue to Model Comparison</button>
    </div>
  `;

  const uploadFields = [
    ["cleanFile", "clean_train_data", "cleanStatus"],
    ["manipulatedFile", "manipulated_train_data", "manipulatedStatus"],
    ["testFile", "test_data", "testStatus"]
  ];

  uploadFields.forEach(([inputId, datasetKey, statusId]) => {
    document.getElementById(inputId).addEventListener("change", async (event) => {
      const file = event.target.files[0];
      if (!file) return;

      try {
        const text = await file.text();
        const records = parseCSV(text);

        if (!records.length) {
          throw new Error("The CSV file contains no data records.");
        }

        uploadedDatasets[datasetKey] = records;
        localStorage.setItem(
          "trusttrace_datasets",
          JSON.stringify(uploadedDatasets)
        );

        setText(statusId, `✓ ${file.name} — ${records.length} records`);
        updateDatasetSummary();
      } catch (error) {
        setText(statusId, `Upload error: ${error.message}`);
      }
    });
  });

  document.getElementById("goToCompare").addEventListener("click", () => {
    navigateTo("compare");
  });

  updateDatasetSummary();
}

function parseCSV(csvText) {
  const rows = [];
  let row = [];
  let cell = "";
  let insideQuotes = false;

  for (let i = 0; i < csvText.length; i++) {
    const char = csvText[i];

    if (char === '"' && insideQuotes && csvText[i + 1] === '"') {
      cell += '"';
      i++;
    } else if (char === '"') {
      insideQuotes = !insideQuotes;
    } else if (char === "," && !insideQuotes) {
      row.push(cell.trim());
      cell = "";
    } else if ((char === "\n" || char === "\r") && !insideQuotes) {
      if (char === "\r" && csvText[i + 1] === "\n") i++;

      row.push(cell.trim());
      if (row.some(value => value !== "")) rows.push(row);

      row = [];
      cell = "";
    } else {
      cell += char;
    }
  }

  row.push(cell.trim());
  if (row.some(value => value !== "")) rows.push(row);

  if (rows.length < 2) {
    throw new Error("CSV needs a header row and at least one data row.");
  }

  const headers = rows[0].map(header => header.trim());

  if (headers.some(header => !header)) {
    throw new Error("Every CSV column must have a header.");
  }

  return rows.slice(1).map(values => {
    const record = {};

    headers.forEach((header, index) => {
      const value = (values[index] || "").trim();

      if (value === "") {
        record[header] = null;
      } else if (value.toLowerCase() === "true") {
        record[header] = true;
      } else if (value.toLowerCase() === "false") {
        record[header] = false;
      } else if (!Number.isNaN(Number(value))) {
        record[header] = Number(value);
      } else {
        record[header] = value;
      }
    });

    return record;
  });
}

function updateDatasetSummary() {
  const keys = [
    "clean_train_data",
    "manipulated_train_data",
    "test_data"
  ];

  const uploaded = keys.filter(key => uploadedDatasets[key]?.length);

  setText(
    "datasetSummary",
    `${uploaded.length} of 3 datasets uploaded. ` +
    keys.map(key => {
      const count = uploadedDatasets[key]?.length || 0;
      return `${key}: ${count} records`;
    }).join(" · ")
  );

  setText("datasetCount", uploaded.length);
}


function renderScan() {
  renderPlaceholder(
    "Pipeline security scan",
    "This section will display detected issues and analysis results.",
    "Member 3"
  );
}

function renderSimulate() {
  renderPlaceholder(
    "Data manipulation simulation",
    "This section will connect dataset manipulation experiments with model evaluation.",
    "Team integration"
  );
}

function renderProvenance() {
  renderPlaceholder(
    "Dataset provenance",
    "This section will display dataset lineage and transformation history.",
    "Member 2"
  );
}

function renderCompare() {
  viewContent.innerHTML = `
    <div class="section-head">
      <div>
        <div class="tag"> · Model Impact</div>
        <h2>Clean vs Manipulated Data</h2>
        <p>Evaluate both models against the same untouched test dataset.</p>
      </div>
    </div>

    <div class="panel">
      <h3>Experiment configuration</h3>

      <div class="field">
        <label for="targetColumn">Target column</label>
        <input id="targetColumn" value="label" placeholder="e.g. label">
      </div>

      <div class="grid-two">
        <div class="field">
          <label for="cleanData">Clean training data (JSON)</label>
          <textarea id="cleanData" rows="12" spellcheck="false"
            placeholder="Paste a JSON array"></textarea>
        </div>

        <div class="field">
          <label for="manipulatedData">Manipulated training data (JSON)</label>
          <textarea id="manipulatedData" rows="12" spellcheck="false"
            placeholder="Paste a JSON array"></textarea>
        </div>
      </div>

      <div class="field">
        <label for="testData">Untouched test data (JSON)</label>
        <textarea id="testData" rows="7" spellcheck="false"
          placeholder="Paste a JSON array"></textarea>
      </div>

      <div class="actions">
        <button class="btn secondary" id="sampleButton">Load Sample Data</button>
        <button class="btn primary" id="compareButton">Run Comparison</button>
      </div>

      <div id="notice" class="notice" hidden></div>
    </div>

    <div id="comparisonResults" class="panel" style="margin-top:22px">
      <h3>Comparison results</h3>
      <p class="muted">Run an experiment to see model performance metrics.</p>
    </div>

    <div class="panel" style="margin-top:22px">
      <div class="section-head">
        <div>
          <h3>Saved experiment reports</h3>
          <p>Previously saved model impact comparisons.</p>
        </div>
        <button class="btn secondary" id="refreshReports">Refresh</button>
      </div>
      <div id="reportHistory">
        <p class="muted">Loading reports...</p>
      </div>
    </div>
  `;

  document.getElementById("sampleButton").addEventListener("click", loadSampleData);
  document.getElementById("compareButton").addEventListener("click", runComparison);
  document.getElementById("refreshReports").addEventListener("click", loadReports);

if (uploadedDatasets.clean_train_data) {
  document.getElementById("cleanData").value =
    JSON.stringify(uploadedDatasets.clean_train_data, null, 2);
}

if (uploadedDatasets.manipulated_train_data) {
  document.getElementById("manipulatedData").value =
    JSON.stringify(uploadedDatasets.manipulated_train_data, null, 2);
}

if (uploadedDatasets.test_data) {
  document.getElementById("testData").value =
    JSON.stringify(uploadedDatasets.test_data, null, 2);
}

loadReports();
}

function loadSampleData() {
  const clean = [
    { feature1: 1, feature2: 2, label: 0 },
    { feature1: 2, feature2: 3, label: 0 },
    { feature1: 3, feature2: 2, label: 0 },
    { feature1: 2, feature2: 4, label: 0 },
    { feature1: 7, feature2: 8, label: 1 },
    { feature1: 8, feature2: 7, label: 1 },
    { feature1: 9, feature2: 8, label: 1 },
    { feature1: 8, feature2: 9, label: 1 }
  ];

  const manipulated = [
    { feature1: 1, feature2: 2, label: 0 },
    { feature1: 2, feature2: 3, label: 0 },
    { feature1: 3, feature2: 2, label: 1 },
    { feature1: 2, feature2: 4, label: 0 },
    { feature1: 7, feature2: 8, label: 1 },
    { feature1: 8, feature2: 7, label: 0 },
    { feature1: 9, feature2: 8, label: 1 },
    { feature1: 8, feature2: 9, label: 1 }
  ];

  const test = [
    { feature1: 1, feature2: 3, label: 0 },
    { feature1: 3, feature2: 3, label: 0 },
    { feature1: 7, feature2: 7, label: 1 },
    { feature1: 9, feature2: 9, label: 1 }
  ];

  document.getElementById("cleanData").value = JSON.stringify(clean, null, 2);
  document.getElementById("manipulatedData").value = JSON.stringify(manipulated, null, 2);
  document.getElementById("testData").value = JSON.stringify(test, null, 2);

  showNotice("Sample experiment data loaded.", "success");
}

async function runComparison() {
  const button = document.getElementById("compareButton");
  const results = document.getElementById("comparisonResults");

  let clean;
  let manipulated;
  let test;

  try {
    clean = JSON.parse(document.getElementById("cleanData").value);
    manipulated = JSON.parse(document.getElementById("manipulatedData").value);
    test = JSON.parse(document.getElementById("testData").value);

    if (!Array.isArray(clean) || !Array.isArray(manipulated) || !Array.isArray(test)) {
      throw new Error("All three datasets must be JSON arrays.");
    }

    if (!clean.length || !manipulated.length || !test.length) {
      throw new Error("All three datasets must contain at least one record.");
    }
  } catch (error) {
    showNotice(`Invalid input: ${error.message}`, "error");
    return;
  }

  const targetColumn = document.getElementById("targetColumn").value.trim();

  if (!targetColumn) {
    showNotice("Enter a target column name.", "error");
    return;
  }

  button.disabled = true;
  button.textContent = "Running experiment...";
  results.textContent = "Evaluating models. Please wait...";

  try {
    const response = await fetch(`${API_BASE_URL}/model-impact/compare`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        target_column: targetColumn,
        clean_train_data: clean,
        manipulated_train_data: manipulated,
        test_data: test
      })
    });

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.detail || data.message || JSON.stringify(data));
    }

    latestComparison = data;
    renderResults(data);
    showNotice("Model comparison completed successfully.", "success");
    loadReports();
  } catch (error) {
    results.textContent = `Comparison failed: ${error.message}`;
    showNotice(`Could not complete comparison: ${error.message}`, "error");
  } finally {
    button.disabled = false;
    button.textContent = "Run Comparison";
  }
}

function renderResults(data) {
  const container = document.getElementById("comparisonResults");
  container.replaceChildren();

  const heading = document.createElement("h3");
  heading.textContent = "Comparison results";
  container.appendChild(heading);

  const summary = document.createElement("p");
  summary.className = "muted";
  summary.textContent =
    `Target: ${data.target_column ?? "—"} · ` +
    `Evaluation: ${data.evaluation_method ?? "—"}`;
  container.appendChild(summary);

  const models = data.models;

  if (!models || typeof models !== "object") {
    appendSafeValue(container, data);
    return;
  }

  const entries = Array.isArray(models)
    ? models.map((model, index) => [model.model_name || `Model ${index + 1}`, model])
    : Object.entries(models);

  entries.forEach(([name, model]) => {
    const card = document.createElement("div");
    card.className = "result-card";

    const title = document.createElement("h4");
    title.textContent = name;
    card.appendChild(title);

    appendSafeValue(card, model);
    container.appendChild(card);
  });

  const otherData = { ...data };
  delete otherData.models;

  if (Object.keys(otherData).length) {
    const extra = document.createElement("details");
    const summary = document.createElement("summary");
    summary.textContent = "Additional experiment details";
    extra.appendChild(summary);
    appendSafeValue(extra, otherData);
    container.appendChild(extra);
  }
}

function appendSafeValue(parent, value, depth = 0) {
  if (depth > 5) return;

  if (value === null || typeof value !== "object") {
    const line = document.createElement("p");
    line.textContent = String(value);
    parent.appendChild(line);
    return;
  }

  const entries = Array.isArray(value)
    ? value.map((item, index) => [index, item])
    : Object.entries(value);

  const table = document.createElement("table");
  table.className = "data-table";

  entries.forEach(([key, item]) => {
    const row = document.createElement("tr");
    const heading = document.createElement("th");
    const cell = document.createElement("td");

    heading.textContent = String(key).replaceAll("_", " ");

    if (item !== null && typeof item === "object") {
      cell.textContent = JSON.stringify(item);
    } else {
      cell.textContent = item === null ? "—" : String(item);
    }

    row.append(heading, cell);
    table.appendChild(row);
  });

  parent.appendChild(table);
}

async function loadReports() {
  const history = document.getElementById("reportHistory");
  if (!history) return;

  try {
    const response = await fetch(`${API_BASE_URL}/model-impact/reports`);

    if (!response.ok) {
      throw new Error("Unable to retrieve reports.");
    }

    const data = await response.json();
    const reports = Array.isArray(data) ? data : data.reports || [];

    setText("reportCount", reports.length);

    history.replaceChildren();

    if (!reports.length) {
      const empty = document.createElement("p");
      empty.className = "muted";
      empty.textContent = "No saved reports yet. Run your first comparison.";
      history.appendChild(empty);
      return;
    }

    reports.forEach((report) => {
      const item = document.createElement("div");
      item.className = "report-row";

      const title = document.createElement("strong");
      title.textContent = `Report #${report.id ?? "—"}`;

      const details = document.createElement("p");
      details.className = "muted";
      details.textContent =
        `Target: ${report.target_column ?? "—"} · ` +
        `Created: ${report.created_at ?? "Date unavailable"}`;

      item.append(title, details);
      history.appendChild(item);
    });
  } catch (error) {
    history.textContent = `Report history unavailable: ${error.message}`;
  }
}

async function checkBackendConnection() {
  try {
    const response = await fetch(`${API_BASE_URL}/health`);

    if (!response.ok) throw new Error("API unavailable");

    const data = await response.json();

    setText("connectionStatus", "Backend connected");
    setText("apiStatus", "Online");

    const dot = document.querySelector(".status-dot");
    if (dot) dot.classList.add("online");
  } catch (error) {
    setText("connectionStatus", "Backend disconnected");
    setText("apiStatus", "Offline");

    const dot = document.querySelector(".status-dot");
    if (dot) dot.classList.remove("online");
  }
}

function navigateTo(view) {
  const info = pageInfo[view];
  if (!info) return;

  navLinks.forEach((link) => {
    link.classList.toggle("active", link.dataset.view === view);
  });

  setText("pageTitle", info.title);
  setText("pageDescription", info.description);

  switch (view) {
    case "datasets":
      renderDatasets();
      break;
    case "scan":
      renderScan();
      break;
    case "simulate":
      renderSimulate();
      break;
    case "compare":
      renderCompare();
      break;
    case "provenance":
      renderProvenance();
      break;
  }
}

navLinks.forEach((link) => {
  link.addEventListener("click", () => navigateTo(link.dataset.view));
});

checkBackendConnection();
navigateTo("datasets");
