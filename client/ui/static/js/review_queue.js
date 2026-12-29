"use strict";

// The API address comes from the <meta name="api-base-url"> tag in base.html.
const API_BASE = document.querySelector('meta[name="api-base-url"]').content;

const tableBody = document.getElementById("queue-body");
const statusArea = document.getElementById("status-area");
const summary = document.getElementById("queue-summary");
const refreshButton = document.getElementById("refresh-btn");

let items = [];                       // the list last loaded from the API

function textOrDash(value) {
  return value ? value : "\u2014";   // an em dash when a value is missing
}

// "2026-12-27T10:30:00" -> "2026-12-27 10:30". The API sends India time without a time zone,
// so the text is shown as it is instead of letting the browser shift it.
function formatQueued(text) {
  return typeof text === "string" ? text.replace("T", " ").slice(0, 16) : "";
}

function lineElement() {
  const line = document.createElement("span");
  line.className = "pair-line";
  return line;
}

function cellWithTwoLines(values) {
  const cell = document.createElement("td");
  for (const value of values) {
    const line = lineElement();
    line.textContent = textOrDash(value);
    cell.appendChild(line);
  }
  return cell;
}

function recordsCell(pair) {
  const cell = document.createElement("td");
  for (const record of pair) {
    const line = lineElement();
    const badge = document.createElement("span");
    badge.className = "badge text-bg-secondary me-1";
    badge.textContent = record.source_system;
    line.append(badge, record.source_id);
    cell.appendChild(line);
  }
  return cell;
}

function buildRow(item) {
  const row = document.createElement("tr");
  row.dataset.itemId = item.item_id;

  const score = document.createElement("td");
  score.className = "num fw-semibold";
  score.textContent = Number(item.score).toFixed(2);

  const queued = document.createElement("td");
  queued.textContent = formatQueued(item.created_at);

  row.append(
    score,
    recordsCell(item.pair),
    cellWithTwoLines(item.fields.name),
    cellWithTwoLines(item.fields.postcode),
    cellWithTwoLines(item.fields.address_line),
    queued
  );
  return row;
}

function messageRow(text) {
  const row = document.createElement("tr");
  const cell = document.createElement("td");
  cell.colSpan = 6;
  cell.className = "muted-text";
  cell.textContent = text;
  row.appendChild(cell);
  return row;
}

function renderRows(list) {
  if (list.length === 0) {
    tableBody.replaceChildren(messageRow("Nothing is waiting for review."));
    summary.textContent = "0 items waiting for review.";
    return;
  }
  tableBody.replaceChildren(...list.map(buildRow));
  summary.textContent = `${list.length} item${list.length === 1 ? "" : "s"} waiting for review.`;
}

function showError(message, details) {
  const alert = document.createElement("div");
  alert.className = "alert alert-danger mb-2";

  const title = document.createElement("p");
  title.className = "mb-0 fw-semibold";
  title.textContent = message;
  alert.appendChild(title);

  for (const detail of details) {
    const line = document.createElement("p");
    line.className = "mb-0 small";
    line.textContent = detail;
    alert.appendChild(line);
  }

  const retry = document.createElement("button");
  retry.type = "button";
  retry.className = "btn btn-sm btn-outline-secondary mt-2";
  retry.textContent = "Try again";
  retry.addEventListener("click", loadQueue);
  alert.appendChild(retry);

  statusArea.replaceChildren(alert);
  tableBody.replaceChildren(messageRow("The review queue could not be loaded."));
  summary.textContent = "";
}

async function loadQueue() {
  refreshButton.disabled = true;
  statusArea.replaceChildren();
  tableBody.replaceChildren(messageRow("Loading the review queue\u2026"));
  summary.textContent = "";

  try {
    const response = await fetch(`${API_BASE}/api/v1/review-queue`);

    let data = null;
    try {
      data = await response.json();
    } catch (error) {
      data = null;                 // the API answered with something that is not JSON
    }

    if (!response.ok) {
      const reason = data && data.error ? [data.error] : [];
      showError(`The API refused the request (HTTP ${response.status}).`, reason);
    } else if (!Array.isArray(data)) {
      showError("The API sent an answer this page does not understand.", []);
    } else {
      items = data;
      renderRows(items);
    }
  } catch (error) {
    showError("Could not reach the API.", [`Check that it is running at ${API_BASE}.`]);
  } finally {
    refreshButton.disabled = false;
  }
}

refreshButton.addEventListener("click", loadQueue);
loadQueue();