"use strict";
(() => {

// Read the API address inside this file's own scope, so it does not clash with segments.js.
const LIST_API_BASE = document.querySelector('meta[name="api-base-url"]').content;

const LIMIT = 50;
const COLUMNS = 5;

const tableBody = document.getElementById("segments-body");
const statusArea = document.getElementById("export-status");
const summary = document.getElementById("list-summary");
const refreshButton = document.getElementById("list-refresh-btn");

const modalElement = document.getElementById("exportModal");
const modal = new bootstrap.Modal(modalElement);
const exportForm = document.getElementById("export-form");

let segments = [];             // the list last loaded from the API
let pending = null;            // the segment waiting for an export decision
let lastFocused = null;        // where focus returns after the window closes

const CHANNEL_NAMES = { email: "email", sms: "SMS", whatsapp: "WhatsApp" };

function textOrDash(value) {
  return value ? value : "\u2014";
}

// "2026-12-27T03:00:00" -> "2026-12-27 03:00", shown as the API sends it (India time).
function formatTime(text) {
  return typeof text === "string" ? text.replace("T", " ").slice(0, 16) : "";
}

function labelledCell(label, text, className) {
  const cell = document.createElement("td");
  cell.dataset.label = label;
  if (className) cell.className = className;
  const wrapper = document.createElement("div");
  wrapper.className = "cell-value";
  wrapper.textContent = text;
  cell.appendChild(wrapper);
  return cell;
}

function exportCell(segment) {
  const cell = document.createElement("td");
  cell.dataset.label = "Export";
  cell.className = "actions-cell";
  const button = document.createElement("button");
  button.type = "button";
  button.className = "btn btn-primary btn-sm";
  button.dataset.segmentId = segment.segment_id;
  button.textContent = "Export\u2026";
  button.setAttribute("aria-label", `Export ${segment.name}`);
  cell.appendChild(button);
  return cell;
}

function buildRow(segment) {
  const row = document.createElement("tr");
  row.dataset.segmentId = segment.segment_id;
  row.append(
    labelledCell("Name", textOrDash(segment.name)),
    labelledCell("Owner", textOrDash(segment.owner)),
    labelledCell("Members", String(segment.member_count), "num"),
    labelledCell("Last refreshed", formatTime(segment.last_refreshed)),
    exportCell(segment)
  );
  row.setAttribute("role", "row");
  row.querySelectorAll("td").forEach((cell) => cell.setAttribute("role", "cell"));
  return row;
}

function messageRow(text) {
  const row = document.createElement("tr");
  row.setAttribute("role", "row");
  const cell = document.createElement("td");
  cell.setAttribute("role", "cell");
  cell.colSpan = COLUMNS;
  cell.className = "muted-text";
  cell.textContent = text;
  row.appendChild(cell);
  return row;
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

async function readJson(response) {
  try {
    return await response.json();
  } catch (error) {
    return null;
  }
}

async function loadSegments({ keepStatus = false } = {}) {
  refreshButton.disabled = true;
  if (!keepStatus) statusArea.replaceChildren();
  tableBody.replaceChildren(messageRow("Loading the segments\u2026"));
  summary.textContent = "";

  try {
    const response = await fetch(`${LIST_API_BASE}/api/v1/segments?limit=${LIMIT}`);
    const data = await readJson(response);

    if (!response.ok) {
      showStatus("danger", `The API refused the request (HTTP ${response.status}).`,
                 data && data.error ? [data.error] : []);
      tableBody.replaceChildren(messageRow("The segments could not be loaded."));
    } else if (!data || !Array.isArray(data.items)) {
      showStatus("danger", "The API sent an answer this page does not understand.", []);
      tableBody.replaceChildren(messageRow("The segments could not be loaded."));
    } else {
      segments = data.items;
      if (segments.length === 0) {
        tableBody.replaceChildren(messageRow("No segment has been saved yet. Create one above."));
        summary.textContent = "0 saved segments.";
      } else {
        tableBody.replaceChildren(...segments.map(buildRow));
        summary.textContent = `${data.total} saved segment${data.total === 1 ? "" : "s"}.`;
      }
    }
  } catch (error) {
    showStatus("danger", "Could not reach the API.", [`Check that it is running at ${LIST_API_BASE}.`]);
    tableBody.replaceChildren(messageRow("The segments could not be loaded."));
  } finally {
    refreshButton.disabled = false;
  }
}

function selectedChannel() {
  const checked = exportForm.querySelector('input[name="channel"]:checked');
  return checked ? checked.value : "email";
}

function openExport(segment, button) {
  pending = segment;
  lastFocused = button;
  document.getElementById("export-name").textContent = segment.name;
  exportForm.querySelector('input[name="channel"][value="email"]').checked = true;
  modal.show();
}

async function sendExport(segment, channel) {
  refreshButton.disabled = true;
  tableBody.querySelectorAll("button").forEach((button) => { button.disabled = true; });
  showStatus("info", `Exporting "${segment.name}" to ${CHANNEL_NAMES[channel]}\u2026`, []);

  try {
    const response = await fetch(
      `${LIST_API_BASE}/api/v1/segments/${encodeURIComponent(segment.segment_id)}/export`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ channel }),
      }
    );
    const data = await readJson(response);

    if (response.status === 202 && data) {
      showStatus("success",
                 `Exported ${data.count} customer${data.count === 1 ? "" : "s"} to ${CHANNEL_NAMES[channel]}.`,
                 [`Export id: ${data.export_id}`,
                  "Only customers who agreed to this channel were included."]);
    } else if (response.status === 404) {
      showStatus("warning", "This segment no longer exists.", ["The list was refreshed."]);
      await loadSegments({ keepStatus: true });
    } else if (response.status === 422) {
      showStatus("warning", "Nothing was exported.",
                 [data && data.error ? data.error : "No member agreed to this channel."]);
    } else {
      showStatus("danger", `The API could not export the segment (HTTP ${response.status}).`,
                 data && data.error ? [data.error] : []);
    }
  } catch (error) {
    showStatus("danger", "Could not reach the API.", [`Check that it is running at ${LIST_API_BASE}.`]);
  } finally {
    refreshButton.disabled = false;
    tableBody.querySelectorAll("button").forEach((button) => { button.disabled = false; });
  }
}

tableBody.addEventListener("click", (event) => {
  const button = event.target.closest("button[data-segment-id]");
  if (!button) return;
  const segment = segments.find((candidate) => candidate.segment_id === button.dataset.segmentId);
  if (segment) openExport(segment, button);
});

exportForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const request = pending;
  pending = null;
  modal.hide();
  if (request) sendExport(request, selectedChannel());
});

modalElement.addEventListener("hidden.bs.modal", () => {
  pending = null;
  if (lastFocused && lastFocused.isConnected) {
    lastFocused.focus();
  } else {
    refreshButton.focus();
  }
});

refreshButton.addEventListener("click", () => loadSegments());
loadSegments();

})();