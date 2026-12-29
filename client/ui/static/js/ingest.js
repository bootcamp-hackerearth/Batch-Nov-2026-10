"use strict";

// The API address comes from the <meta name="api-base-url"> tag in base.html.
const API_BASE = document.querySelector('meta[name="api-base-url"]').content;

const LABELS = { pos: "point of sale", ecom: "e-commerce", loyalty: "loyalty" };

// Sample records. The ecom sample shares a verified email with a pos record, and the loyalty
// sample shares a mobile number with a pos record, so they merge when sent in that order.
const SAMPLES = {
  pos: (r) => [
    { id: `W6-${r}-P1`, mobile: `97${r}01`, email: `asha${r}@example.com`, name: "Asha Nair",
      store: "Kochi-01", postcode: `${r}1`, email_verified: true },
    { id: `W6-${r}-P2`, mobile: `97${r}02`, name: "Ravi Menon", store: "Calicut-01", postcode: `${r}2` },
    { id: `W6-${r}-P3`, mobile: "12345", name: "Bad Mobile", postcode: `${r}4` },   // invalid on purpose
    { id: `W6-${r}-P4`, mobile: `97${r}05`, name: "Priya Menon", store: "Kochi-02",
      postcode: `${r}5`, address_line: "5 Park Lane" },
  ],
  ecom: (r) => [
    { account_id: `W6-${r}-E1`, phone: `97${r}03`, email: `asha${r}@example.com`,
      name: "Asha K Nair", postcode: `${r}9`, email_verified: true },
    { account_id: `W6-${r}-E2`, phone: `97${r}06`, email: `priya${r}@example.com`,
      name: "Priya Menon", postcode: `${r}5`, address_line: "5 Park Lane", email_verified: true },
  ],
  loyalty: (r) => [
    { member_id: `W6-${r}-L1`, mobile: `97${r}02`, postcode: `${r}3` },
  ],
};

let runId = newRunId();
let pending = null;            // what the user is about to send
let lastFocused = null;        // where focus goes back to after the confirmation window

const statusArea = document.getElementById("status-area");
const modalElement = document.getElementById("confirmModal");
const modal = new bootstrap.Modal(modalElement);

function newRunId() {
  return String(Math.floor(100000 + Math.random() * 900000));
}

function sampleText(source) {
  return SAMPLES[source](runId).map((record) => JSON.stringify(record)).join("\n");
}

// Turns the text area content into records. Returns { records, error }.
function parseRecords(text) {
  const records = [];
  const lines = text.split("\n");
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i].trim();
    if (!line) continue;
    let value;
    try {
      value = JSON.parse(line);
    } catch (error) {
      return { records: [], error: `Line ${i + 1} is not valid JSON.` };
    }
    if (value === null || typeof value !== "object" || Array.isArray(value)) {
      return { records: [], error: `Line ${i + 1} must be a JSON object, like {"id": "..."}.` };
    }
    records.push(value);
  }
  if (records.length === 0) {
    return { records, error: "Enter at least one record." };
  }
  return { records, error: "" };
}

// Uses the browser's own validation message, so the user sees it next to the field.
function checkRecords(textarea) {
  const result = parseRecords(textarea.value);
  textarea.setCustomValidity(result.error);
  return result;
}

function fillSample(form) {
  const textarea = form.querySelector("textarea");
  textarea.value = sampleText(form.dataset.source);
  checkRecords(textarea);
}

function fillAll() {
  document.querySelectorAll(".ingest-form").forEach(fillSample);
}

function showStatus(kind, message, details) {
  const alert = document.createElement("div");
  alert.className = `alert alert-${kind} mb-2`;
  const title = document.createElement("p");
  title.className = "mb-0 fw-semibold";
  title.textContent = message;
  alert.appendChild(title);
  if (details.length > 0) {
    const list = document.createElement("ul");
    list.className = "mb-0 mt-2";
    for (const text of details) {
      const item = document.createElement("li");
      item.textContent = text;
      list.appendChild(item);
    }
    alert.appendChild(list);
  }
  statusArea.replaceChildren(alert);
}

function askToConfirm(source, records, form) {
  pending = { source, records, form };
  lastFocused = document.activeElement;
  document.getElementById("confirm-count").textContent = records.length;
  document.getElementById("confirm-source").textContent = LABELS[source];
  modal.show();
}

async function sendRecords(source, records, form) {
  const buttons = form.querySelectorAll("button");
  buttons.forEach((button) => { button.disabled = true; });
  showStatus("info", `Sending ${records.length} ${LABELS[source]} record(s)...`, []);

  try {
    const response = await fetch(`${API_BASE}/api/v1/ingest/${source}`, {
      method: "POST",
      headers: { "Content-Type": "application/x-ndjson" },
      body: records.map((record) => JSON.stringify(record)).join("\n"),
    });

    let data = null;
    try {
      data = await response.json();
    } catch (error) {
      data = null;                 // the API answered with something that is not JSON
    }

    if (!response.ok) {
      const reason = data && data.error ? [data.error] : [];
      showStatus("danger", `The API refused the request (HTTP ${response.status}).`, reason);
    } else if (!data || typeof data.loaded !== "number") {
      showStatus("danger", "The API sent an answer this page does not understand.", []);
    } else {
      const reasons = data.reasons.map((item) => `${item.source_id || "(a line)"}: ${item.reason}`);
      if (data.loaded > 0 && data.rejected === 0) {
        showStatus("success", `${data.loaded} ${LABELS[source]} record(s) loaded.`, []);
      } else if (data.loaded > 0) {
        showStatus("warning", `${data.loaded} loaded, ${data.rejected} rejected.`, reasons);
      } else {
        showStatus("warning", `Nothing was loaded: ${data.rejected} rejected.`, reasons);
      }
    }
  } catch (error) {
    showStatus("danger", "Could not reach the API.",
               [`Check that it is running at ${API_BASE}.`]);
  } finally {
    buttons.forEach((button) => { button.disabled = false; });
  }
}

document.querySelectorAll(".ingest-form").forEach((form) => {
  const textarea = form.querySelector("textarea");

  textarea.addEventListener("input", () => checkRecords(textarea));

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const { records } = checkRecords(textarea);
    if (!form.checkValidity()) {
      form.reportValidity();       // shows the browser's message next to the field
      return;
    }
    askToConfirm(form.dataset.source, records, form);
  });

  form.querySelector(".reset-btn").addEventListener("click", () => fillSample(form));
});

document.getElementById("confirm-send").addEventListener("click", () => {
  const request = pending;
  pending = null;
  modal.hide();
  if (request) {
    sendRecords(request.source, request.records, request.form);
  }
});

modalElement.addEventListener("hidden.bs.modal", () => {
  pending = null;
  if (lastFocused) lastFocused.focus();      // keyboard users land back where they were
});

document.getElementById("new-sample-btn").addEventListener("click", () => {
  runId = newRunId();
  fillAll();
  showStatus("info", "New sample ids created. The three samples are ready to send.", []);
});

fillAll();