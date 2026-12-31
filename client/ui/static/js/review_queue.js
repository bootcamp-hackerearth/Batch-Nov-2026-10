"use strict";

// The API address comes from the <meta name="api-base-url"> tag in base.html.
const API_BASE = document.querySelector('meta[name="api-base-url"]').content;

const tableBody = document.getElementById("queue-body");
const statusArea = document.getElementById("status-area");
const summary = document.getElementById("queue-summary");
const refreshButton = document.getElementById("refresh-btn");

const modalElement = document.getElementById("decisionModal");
const modal = new bootstrap.Modal(modalElement);
const form = document.getElementById("decision-form");
const reviewerInput = document.getElementById("reviewer");

const COLUMNS = 7;

// What the confirmation window says for each decision.
const COPY = {
  merge: {
    title: "Merge these two records?",
    confirm: "Yes, merge",
    text: "The two records will be joined into one customer profile. " +
          "It can be split again later with Unmerge.",
    done: "Merged",
    result: "They are now one customer profile.",
  },
  keep_separate: {
    title: "Keep these two records separate?",
    confirm: "Yes, keep separate",
    text: "The two records stay separate customers, and this pair will not be shown again.",
    done: "Kept separate",
    result: "The pair was removed from the queue.",
  },
};

let items = [];                // the list last loaded from the API
let pending = null;            // { item, decision } waiting for confirmation
let lastFocused = null;        // where focus returns after the window closes

function textOrDash(value) {
  return value ? value : "\u2014";   // an em dash when a value is missing
}

// "2026-12-27T10:30:00" -> "2026-12-27 10:30". The API sends India time without a time zone,
// so the text is shown as it is instead of letting the browser shift it.
function formatQueued(text) {
  return typeof text === "string" ? text.replace("T", " ").slice(0, 16) : "";
}

function pairIds(item) {
  return `${item.pair[0].source_id} and ${item.pair[1].source_id}`;
}

// ---------- the table ----------

function lineElement() {
  const line = document.createElement("span");
  line.className = "pair-line";
  return line;
}

// A cell with two lines of text (the first record, then the second).
function valueCell(label, values) {
  const cell = document.createElement("td");
  cell.dataset.label = label;                  // shown in front of the value on phones
  const wrapper = document.createElement("div");
  wrapper.className = "cell-value";
  for (const value of values) {
    const line = lineElement();
    line.textContent = textOrDash(value);
    wrapper.appendChild(line);
  }
  cell.appendChild(wrapper);
  return cell;
}

function recordsCell(pair) {
  const cell = document.createElement("td");
  cell.dataset.label = "Records";
  const wrapper = document.createElement("div");
  wrapper.className = "cell-value";
  for (const record of pair) {
    const line = lineElement();
    const badge = document.createElement("span");
    badge.className = "badge text-bg-secondary me-1";
    badge.textContent = record.source_system;
    line.append(badge, record.source_id);
    wrapper.appendChild(line);
  }
  cell.appendChild(wrapper);
  return cell;
}

function actionButton(decision, label, className, accessibleName) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = className;
  button.dataset.decision = decision;
  button.textContent = label;
  button.setAttribute("aria-label", accessibleName);   // says which pair the button is for
  return button;
}

function actionsCell(item) {
  const cell = document.createElement("td");
  cell.className = "actions-cell";
  const group = document.createElement("div");
  group.className = "d-flex flex-wrap gap-2";
  group.append(
    actionButton("merge", "Merge", "btn btn-primary btn-sm", `Merge ${pairIds(item)}`),
    actionButton("keep_separate", "Keep separate", "btn btn-outline-secondary btn-sm",
                 `Keep ${pairIds(item)} separate`)
  );
  cell.appendChild(group);
  return cell;
}

// The rows turn into cards on phones, so the table roles are written out explicitly.
function markAsTableRow(row) {
  row.setAttribute("role", "row");
  row.querySelectorAll("td").forEach((cell) => cell.setAttribute("role", "cell"));
}

function buildRow(item) {
  const row = document.createElement("tr");
  row.dataset.itemId = item.item_id;

  const score = document.createElement("td");
  score.className = "num fw-semibold";
  score.dataset.label = "Score";
  score.textContent = Number(item.score).toFixed(2);

  const queued = document.createElement("td");
  queued.className = "col-queued";
  queued.dataset.label = "Queued";
  queued.textContent = formatQueued(item.created_at);

  const postcode = valueCell("Postcode", item.fields.postcode);
  postcode.classList.add("col-postcode");

  row.append(
    score,
    recordsCell(item.pair),
    valueCell("Name", item.fields.name),
    postcode,
    valueCell("Address", item.fields.address_line),
    queued,
    actionsCell(item)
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

function renderRows(list) {
  if (list.length === 0) {
    tableBody.replaceChildren(messageRow("Nothing is waiting for review."));
    summary.textContent = "0 items waiting for review.";
    return;
  }
  tableBody.replaceChildren(...list.map(buildRow));
  summary.textContent = `${list.length} item${list.length === 1 ? "" : "s"} waiting for review.`;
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
  retry.addEventListener("click", () => loadQueue());
  statusArea.firstElementChild.appendChild(retry);
  tableBody.replaceChildren(messageRow("The review queue could not be loaded."));
  summary.textContent = "";
}

async function readJson(response) {
  try {
    return await response.json();
  } catch (error) {
    return null;                 // the API answered with something that is not JSON
  }
}

// ---------- loading the queue ----------

async function loadQueue({ keepStatus = false } = {}) {
  refreshButton.disabled = true;
  if (!keepStatus) statusArea.replaceChildren();
  tableBody.replaceChildren(messageRow("Loading the review queue\u2026"));
  summary.textContent = "";

  try {
    const response = await fetch(`${API_BASE}/api/v1/review-queue`);
    const data = await readJson(response);

    if (!response.ok) {
      const reason = data && data.error ? [data.error] : [];
      showLoadError(`The API refused the request (HTTP ${response.status}).`, reason);
    } else if (!Array.isArray(data)) {
      showLoadError("The API sent an answer this page does not understand.", []);
    } else {
      items = data;
      renderRows(items);
    }
  } catch (error) {
    showLoadError("Could not reach the API.", [`Check that it is running at ${API_BASE}.`]);
  } finally {
    refreshButton.disabled = false;
  }
}

// ---------- the decision ----------

function savedReviewer() {
  try {
    return sessionStorage.getItem("reviewer") || "";
  } catch (error) {
    return "";
  }
}

function saveReviewer(name) {
  try {
    sessionStorage.setItem("reviewer", name);
  } catch (error) {
    // storage is blocked: the name just is not remembered
  }
}

function checkReviewerName() {
  const tooShort = reviewerInput.value.trim().length < 2;
  reviewerInput.setCustomValidity(tooShort ? "Enter your name (at least 2 characters)." : "");
}

function openConfirmation(item, decision, button) {
  pending = { item, decision };
  lastFocused = button;
  const copy = COPY[decision];

  document.getElementById("decisionTitle").textContent = copy.title;
  document.getElementById("decision-text").textContent = copy.text;
  document.getElementById("decision-confirm").textContent = copy.confirm;
  document.getElementById("decision-score").textContent = Number(item.score).toFixed(2);

  const list = document.getElementById("decision-pair");
  list.replaceChildren(...item.pair.map((record, index) => {
    const entry = document.createElement("li");
    const badge = document.createElement("span");
    badge.className = "badge text-bg-secondary me-1";
    badge.textContent = record.source_system;
    entry.append(badge, `${record.source_id} \u2013 ${textOrDash(item.fields.name[index])}`);

    const details = document.createElement("div");
    details.className = "small muted-text";
    details.textContent = `Postcode ${textOrDash(item.fields.postcode[index])} \u00b7 ` +
                          `Address ${textOrDash(item.fields.address_line[index])}`;
    entry.appendChild(details);
    return entry;
  }));

  reviewerInput.value = savedReviewer();
  checkReviewerName();
  modal.show();
}

function setBusy(busy) {
  tableBody.querySelectorAll("button").forEach((button) => { button.disabled = busy; });
  refreshButton.disabled = busy;
}

async function sendDecision({ item, decision }, reviewer) {
  const copy = COPY[decision];
  setBusy(true);
  showStatus("info", "Saving your decision\u2026", []);

  try {
    const response = await fetch(
      `${API_BASE}/api/v1/review-queue/${encodeURIComponent(item.item_id)}/decision`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ decision, reviewer }),
      }
    );
    const data = await readJson(response);

    if (response.ok && data && (data.status === "merged" || data.status === "kept_separate")) {
      showStatus("success", `${copy.done}: ${pairIds(item)}.`, [copy.result]);
      await loadQueue({ keepStatus: true });
    } else if (response.status === 409) {
      showStatus("warning", "This pair was already decided by someone else.",
                 ["The list was refreshed."]);
      await loadQueue({ keepStatus: true });
    } else if (response.status === 404) {
      showStatus("warning", "This pair is no longer in the queue.", ["The list was refreshed."]);
      await loadQueue({ keepStatus: true });
    } else if (response.status === 422) {
      showStatus("danger", "The API did not accept the decision.", data && data.error ? [data.error] : []);
    } else {
      showStatus("danger", `The API could not save the decision (HTTP ${response.status}).`,
                 data && data.error ? [data.error] : []);
    }
  } catch (error) {
    showStatus("danger", "Could not reach the API.", [`Check that it is running at ${API_BASE}.`]);
  } finally {
    setBusy(false);
  }
}

// One handler for every row button: rows are rebuilt on each load, so the handler sits on the table.
tableBody.addEventListener("click", (event) => {
  const button = event.target.closest("button[data-decision]");
  if (!button) return;
  const row = button.closest("tr");
  const item = items.find((candidate) => candidate.item_id === row.dataset.itemId);
  if (item) openConfirmation(item, button.dataset.decision, button);
});

reviewerInput.addEventListener("input", checkReviewerName);

form.addEventListener("submit", (event) => {
  event.preventDefault();
  checkReviewerName();
  if (!form.checkValidity()) {
    form.reportValidity();          // shows the browser's message next to the field
    return;
  }
  const request = pending;
  if (!request) return;
  const reviewer = reviewerInput.value.trim();
  saveReviewer(reviewer);
  modal.hide();
  sendDecision(request, reviewer);
});

modalElement.addEventListener("shown.bs.modal", () => reviewerInput.focus());

modalElement.addEventListener("hidden.bs.modal", () => {
  pending = null;
  // Keyboard users land back on the button they used. After a decision that row is gone,
  // so focus goes to the Refresh button instead.
  if (lastFocused && lastFocused.isConnected) {
    lastFocused.focus();
  } else {
    refreshButton.focus();
  }
});

refreshButton.addEventListener("click", () => loadQueue());
loadQueue();