"use strict";

// The API address comes from the <meta name="api-base-url"> tag in base.html.
const API_BASE = document.querySelector('meta[name="api-base-url"]').content;

const PAGE_SIZE = 20;
const COLUMNS = 6;

const tableBody = document.getElementById("golden-body");
const statusArea = document.getElementById("status-area");
const summary = document.getElementById("golden-summary");
const refreshButton = document.getElementById("refresh-btn");
const previousButton = document.getElementById("previous-btn");
const nextButton = document.getElementById("next-btn");
const pageLabel = document.getElementById("page-label");

const modalElement = document.getElementById("unmergeModal");
const modal = new bootstrap.Modal(modalElement);
const form = document.getElementById("unmerge-form");
const reasonInput = document.getElementById("reason");

let profiles = [];             // the page last loaded from the API
let total = 0;                 // how many profiles match in all
let offset = 0;                // where the current page starts
let pending = null;            // { profile, record } waiting for confirmation
let lastFocused = null;        // where focus returns after the window closes

function textOrDash(value) {
  return value ? value : "\u2014";   // an em dash when a value is missing
}

function shortId(id) {
  return String(id).slice(0, 8);
}

function formatMoney(value) {
  return Number(value).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

// ---------- the table ----------

function labelledCell(label) {
  const cell = document.createElement("td");
  cell.dataset.label = label;          // shown in front of the value on phones
  return cell;
}

function valueWrapper(...nodes) {
  const wrapper = document.createElement("div");
  wrapper.className = "cell-value";
  wrapper.append(...nodes);
  return wrapper;
}

function textCell(label, text, className) {
  const cell = labelledCell(label);
  if (className) cell.className = className;
  cell.appendChild(valueWrapper(text));
  return cell;
}

function nameCell(profile) {
  const cell = labelledCell("Customer");
  const name = document.createElement("span");
  name.className = "pair-line fw-semibold";
  name.textContent = textOrDash(profile.name);
  const id = document.createElement("span");
  id.className = "pair-line small muted-text";
  id.textContent = `Profile ${shortId(profile.golden_id)}`;
  cell.appendChild(valueWrapper(name, id));
  return cell;
}

function recordsCell(profile) {
  const cell = labelledCell("Records");
  const list = document.createElement("ul");
  list.className = "record-list cell-value";

  for (const record of profile.records) {
    const item = document.createElement("li");
    item.className = "record-item";

    const info = document.createElement("span");
    const badge = document.createElement("span");
    badge.className = "badge text-bg-secondary me-1";
    badge.textContent = record.source_system;
    const how = document.createElement("span");
    how.className = "small muted-text ms-1";
    how.textContent = `${record.match_rule}, ${Number(record.score).toFixed(2)}`;
    info.append(badge, record.source_id, how);

    const button = document.createElement("button");
    button.type = "button";
    button.className = "btn btn-outline-danger btn-sm";
    button.textContent = "Unmerge";
    button.dataset.system = record.source_system;
    button.dataset.sourceId = record.source_id;
    button.setAttribute("aria-label",
                        `Unmerge ${record.source_id} from ${textOrDash(profile.name)}`);

    item.append(info, button);
    list.appendChild(item);
  }
  cell.appendChild(list);
  return cell;
}

// The rows turn into cards on phones, so the table roles are written out explicitly.
function markAsTableRow(row) {
  row.setAttribute("role", "row");
  row.querySelectorAll("td").forEach((cell) => cell.setAttribute("role", "cell"));
}

function buildRow(profile) {
  const row = document.createElement("tr");
  row.dataset.goldenId = profile.golden_id;

  const visits = textCell("Visits", String(profile.visits_12m), "num col-visits");
  const favourite = textCell("Favourite category", textOrDash(profile.favourite_category),
                             "col-favourite");

  row.append(
    nameCell(profile),
    recordsCell(profile),
    textCell("Spend (12 months)", formatMoney(profile.total_spend_12m), "num"),
    visits,
    favourite,
    textCell("Last seen", textOrDash(profile.last_seen))
  );
  markAsTableRow(row);
  return row;
}

function messageRow(text) {
  const row = document.createElement("tr");
  const cell = document.createElement("td");
  cell.colSpan = COLUMNS;
  cell.className = "muted-text";
  cell.textContent = text;
  row.appendChild(cell);
  markAsTableRow(row);
  return row;
}

function updatePaging() {
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  pageLabel.textContent = `Page ${Math.floor(offset / PAGE_SIZE) + 1} of ${pages}`;
  previousButton.disabled = offset === 0;
  nextButton.disabled = offset + PAGE_SIZE >= total;
}

function renderRows() {
  if (profiles.length === 0) {
    tableBody.replaceChildren(
      messageRow("No profile has two or more records yet. Load records on the Ingest page first."));
    summary.textContent = "0 profiles with two or more records.";
  } else {
    tableBody.replaceChildren(...profiles.map(buildRow));
    summary.textContent =
      `${total} profile${total === 1 ? "" : "s"} with two or more records.`;
  }
  updatePaging();
}

// ---------- status messages ----------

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

function showLoadError(message, details) {
  showStatus("danger", message, details);
  const retry = document.createElement("button");
  retry.type = "button";
  retry.className = "btn btn-sm btn-outline-secondary mt-2";
  retry.textContent = "Try again";
  retry.addEventListener("click", () => loadProfiles());
  statusArea.firstElementChild.appendChild(retry);
  tableBody.replaceChildren(messageRow("The golden profiles could not be loaded."));
  summary.textContent = "";
}

async function readJson(response) {
  try {
    return await response.json();
  } catch (error) {
    return null;                 // the API answered with something that is not JSON
  }
}

// ---------- loading the profiles ----------

async function loadProfiles({ keepStatus = false } = {}) {
  refreshButton.disabled = true;
  previousButton.disabled = true;
  nextButton.disabled = true;
  if (!keepStatus) statusArea.replaceChildren();
  tableBody.replaceChildren(messageRow("Loading the golden profiles\u2026"));
  summary.textContent = "";

  try {
    const url = `${API_BASE}/api/v1/golden?min_records=2&limit=${PAGE_SIZE}&offset=${offset}`;
    const response = await fetch(url);
    const data = await readJson(response);

    if (!response.ok) {
      const reason = data && data.error ? [data.error] : [];
      showLoadError(`The API refused the request (HTTP ${response.status}).`, reason);
    } else if (!data || !Array.isArray(data.items) || typeof data.total !== "number") {
      showLoadError("The API sent an answer this page does not understand.", []);
    } else if (data.items.length === 0 && offset > 0) {
      offset = Math.max(0, offset - PAGE_SIZE);      // the last page emptied: go back one page
      await loadProfiles({ keepStatus: true });
      return;
    } else {
      profiles = data.items;
      total = data.total;
      renderRows();
    }
  } catch (error) {
    showLoadError("Could not reach the API.", [`Check that it is running at ${API_BASE}.`]);
  } finally {
    refreshButton.disabled = false;
    updatePaging();
  }
}

// ---------- the unmerge ----------

function openConfirmation(profile, record, button) {
  pending = { profile, record };
  lastFocused = button;

  const target = document.getElementById("unmerge-target");
  const badge = document.createElement("span");
  badge.className = "badge text-bg-secondary me-1";
  badge.textContent = record.source_system;
  const name = document.createElement("span");
  name.textContent = ` \u2013 from the profile of ${textOrDash(profile.name)}`;
  target.replaceChildren(badge, record.source_id, name);

  reasonInput.value = "";
  modal.show();
}

function setBusy(busy) {
  tableBody.querySelectorAll("button").forEach((button) => { button.disabled = busy; });
  refreshButton.disabled = busy;
  previousButton.disabled = busy;
  nextButton.disabled = busy;
  if (!busy) updatePaging();
}

async function sendUnmerge({ profile, record }, reason) {
  setBusy(true);
  showStatus("info", "Splitting the record off\u2026", []);

  const body = { source_system: record.source_system, source_id: record.source_id };
  if (reason) body.reason = reason;

  try {
    const response = await fetch(
      `${API_BASE}/api/v1/golden/${encodeURIComponent(profile.golden_id)}/unmerge`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      }
    );
    const data = await readJson(response);

    if (response.ok && data && data.new_golden_id) {
      showStatus("success",
                 `${record.source_id} was split off. It now has its own profile (${shortId(data.new_golden_id)}).`,
                 ["Both profiles were recalculated.",
                  "The new profile starts with no consent. The original profile keeps its consent history."]);
      await loadProfiles({ keepStatus: true });
    } else if (response.status === 404) {
      showStatus("warning", "This profile or record is no longer there.", ["The list was refreshed."]);
      await loadProfiles({ keepStatus: true });
    } else if (response.status === 422) {
      showStatus("warning", "This record cannot be unmerged.",
                 [(data && data.error) ? data.error : "It is the only record in its profile.",
                  "The list was refreshed."]);
      await loadProfiles({ keepStatus: true });
    } else {
      showStatus("danger", `The API could not unmerge the record (HTTP ${response.status}).`,
                 data && data.error ? [data.error] : []);
    }
  } catch (error) {
    showStatus("danger", "Could not reach the API.", [`Check that it is running at ${API_BASE}.`]);
  } finally {
    setBusy(false);
  }
}

// One handler for every Unmerge button: rows are rebuilt on each load, so the handler sits on the table.
tableBody.addEventListener("click", (event) => {
  const button = event.target.closest("button[data-source-id]");
  if (!button) return;
  const row = button.closest("tr");
  const profile = profiles.find((candidate) => candidate.golden_id === row.dataset.goldenId);
  if (!profile) return;
  const record = profile.records.find((candidate) =>
    candidate.source_system === button.dataset.system && candidate.source_id === button.dataset.sourceId);
  if (record) openConfirmation(profile, record, button);
});

form.addEventListener("submit", (event) => {
  event.preventDefault();
  if (!form.checkValidity()) {
    form.reportValidity();          // shows the browser's message next to the field
    return;
  }
  const request = pending;
  if (!request) return;
  const reason = reasonInput.value.trim();
  modal.hide();
  sendUnmerge(request, reason);
});

modalElement.addEventListener("hidden.bs.modal", () => {
  pending = null;
  // Keyboard users land back on the button they used. After an unmerge that row may be gone
  // or rebuilt, so focus goes to the Refresh button instead.
  if (lastFocused && lastFocused.isConnected) {
    lastFocused.focus();
  } else {
    refreshButton.focus();
  }
});

refreshButton.addEventListener("click", () => loadProfiles());
previousButton.addEventListener("click", () => {
  offset = Math.max(0, offset - PAGE_SIZE);
  loadProfiles();
});
nextButton.addEventListener("click", () => {
  offset += PAGE_SIZE;
  loadProfiles();
});

loadProfiles();