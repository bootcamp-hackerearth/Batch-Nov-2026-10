"use strict";

// The API address comes from the <meta name="api-base-url"> tag in base.html.
const API_BASE = document.querySelector('meta[name="api-base-url"]').content;

const form = document.getElementById("segment-form");
const statusArea = document.getElementById("status-area");
const modal = new bootstrap.Modal(document.getElementById("segmentModal"));
const createButton = form.querySelector('button[type="submit"]');

let pending = null;            // { name, owner, rule } waiting for confirmation

// Turns the form into the API's rule format. Each filled field is one condition (AND only).
function buildRule(data) {
  const conditions = [];
  if (data.minSpend !== "") {
    conditions.push({ field: "total_spend_12m", op: ">=", value: Number(data.minSpend) });
  }
  if (data.category !== "") {
    conditions.push({ field: "favourite_category", op: "=", value: data.category });
  }
  if (data.emailConsent) {
    conditions.push({ field: "consent.marketing_email", op: "=", value: true });
  }
  return { all: conditions };
}

// Words for the confirmation window, one line per condition.
function describe(condition) {
  if (condition.field === "total_spend_12m") {
    return `spent at least ${Number(condition.value).toLocaleString("en-IN")} in the last 12 months`;
  }
  if (condition.field === "favourite_category") {
    return `favourite category is ${condition.value}`;
  }
  if (condition.field === "consent.marketing_email") {
    return "agreed to marketing email";
  }
  return condition.field;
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

function readForm() {
  const fields = new FormData(form);
  return {
    name: fields.get("name").trim(),
    owner: fields.get("owner").trim(),
    minSpend: fields.get("min_spend").trim(),
    category: fields.get("category").trim(),
    emailConsent: fields.get("email_consent") === "on",
  };
}

function openConfirmation(data) {
  const rule = buildRule(data);
  pending = { name: data.name, owner: data.owner, rule };

  document.getElementById("confirm-name").textContent = data.name;
  document.getElementById("confirm-owner").textContent = data.owner;

  const list = document.getElementById("confirm-rules");
  list.replaceChildren(...rule.all.map((condition) => {
    const item = document.createElement("li");
    item.textContent = describe(condition);
    return item;
  }));

  modal.show();
}

async function readJson(response) {
  try {
    return await response.json();
  } catch (error) {
    return null;                 // the API answered with something that is not JSON
  }
}

async function createSegment({ name, owner, rule }) {
  createButton.disabled = true;
  showStatus("info", "Creating the segment\u2026", []);

  try {
    const response = await fetch(`${API_BASE}/api/v1/segments`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, owner, rule_json: rule }),
    });
    const data = await readJson(response);

    if (response.status === 201 && data) {
      const samples = (data.samples || []).map((sample) => `Sample member: ${sample}`);
      if (data.member_count === 0) {
        showStatus("warning", `"${name}" was saved, but no customer matches it yet.`,
                   ["Try fewer conditions, or load more records."]);
      } else {
        showStatus("success",
                   `"${name}" was created with ${data.member_count} member${data.member_count === 1 ? "" : "s"}.`,
                   samples);
      }
    } else if (response.status === 422) {
      showStatus("danger", "The API did not accept this segment.", data && data.error ? [data.error] : []);
    } else {
      showStatus("danger", `The API could not create the segment (HTTP ${response.status}).`,
                 data && data.error ? [data.error] : []);
    }
  } catch (error) {
    showStatus("danger", "Could not reach the API.", [`Check that it is running at ${API_BASE}.`]);
  } finally {
    createButton.disabled = false;
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  if (!form.checkValidity()) {
    form.reportValidity();        // the browser shows the message next to the field
    return;
  }
  const data = readForm();
  if (buildRule(data).all.length === 0) {
    showStatus("warning", "Add at least one condition.",
               ["Fill in a spend amount, a category, or tick the marketing email box."]);
    document.getElementById("min-spend").focus();
    return;
  }
  openConfirmation(data);
});

document.getElementById("confirm-create").addEventListener("click", () => {
  const request = pending;
  pending = null;
  modal.hide();
  if (request) createSegment(request);
});

document.getElementById("reset-btn").addEventListener("click", () => {
  form.reset();
  statusArea.replaceChildren();
  document.getElementById("segment-name").focus();
});