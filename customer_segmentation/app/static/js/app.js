const API_BASE = "/api/v1";
const sourceConfig = {
  pos: { id: "id", phone: "mobile" },
  ecommerce: { id: "account_id", phone: "phone" },
  loyalty: { id: "member_id", phone: "mobile" },
};
const examples = {
  pos: [{ id: "P1001", name: "Priya Sharma", mobile: "98765 43210", email: "priya@example.com", postcode: "641001", spend: 5200, visits: 6, category: "Apparel", age: 29 }],
  ecommerce: [{ account_id: "E1001", name: "Priya Sharma", phone: "+919876543210", email: "priya@example.com", email_verified: true, postcode: "641001", spend: 7000, visits: 4, category: "Apparel", age: 29 }],
  loyalty: [{ member_id: "M1001", name: "Priya Sharma", mobile: "9876543210", postcode: "641001", spend: 1800, visits: 3, category: "Apparel", age: 29 }],
};
const segmentFields = [
  ["total_spend_12m", "12-month spend"],
  ["visits_12m", "Visits in 12 months"],
  ["favourite_category", "Favourite category"],
  ["age_band", "Age band"],
  ["consent.marketing_email", "Email marketing consent"],
  ["consent.marketing_sms", "SMS marketing consent"],
  ["consent.marketing_whatsapp", "WhatsApp marketing consent"],
  ["consent.analytics", "Analytics consent"],
];
const consentFields = new Set(segmentFields.filter(([field]) => field.startsWith("consent.")).map(([field]) => field));
const numericFields = new Set(["total_spend_12m", "visits_12m"]);
const textFields = new Set(["favourite_category", "age_band"]);
let profiles = [];
let reviewItems = [];
let segments = [];
let confirmationAction = null;
let confirmationTrigger = null;
let reviewTimer;
let profileTimer;

const byId = (id) => document.getElementById(id);
const make = (tagName, className = "", text = "") => {
  const element = document.createElement(tagName);
  if (className) element.className = className;
  if (text !== "") element.textContent = String(text);
  return element;
};
const formatNumber = (value) => new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 }).format(Number(value) || 0);

async function apiFetch(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: { "Content-Type": "application/json", ...options.headers },
  });
  let payload = {};
  try {
    payload = await response.json();
  } catch (error) {
    if (response.ok) throw new Error("The API returned an unreadable response.");
  }
  if (!response.ok) throw new Error(payload.error || `Request failed (${response.status}).`);
  return payload;
}

function showStatus(type, message, reasons = []) {
  const area = byId("status-area");
  area.replaceChildren();
  const alert = make("div", `alert alert-${type} status-message mb-3`);
  alert.append(document.createTextNode(message));
  if (reasons.length) {
    const list = make("ul", "mb-0 mt-2");
    reasons.forEach((reason) => list.append(make("li", "", reason)));
    alert.append(list);
  }
  area.append(alert);
}

function clearStatus() {
  byId("status-area").replaceChildren();
}

function setFieldError(field, errorId, message) {
  const error = byId(errorId);
  field.setCustomValidity(message);
  field.classList.toggle("is-invalid", Boolean(message));
  if (error) error.textContent = message;
}

function clearFieldError(field, errorId) {
  setFieldError(field, errorId, "");
}

function validateForm(form) {
  let valid = true;
  form.querySelectorAll("input, select, textarea").forEach((field) => {
    if (!field.checkValidity()) {
      field.classList.add("is-invalid");
      const feedback = field.parentElement.querySelector(".invalid-feedback");
      if (feedback && !feedback.textContent) feedback.textContent = field.validationMessage;
      valid = false;
    } else {
      field.classList.remove("is-invalid");
    }
  });
  if (!valid) form.querySelector(":invalid")?.focus();
  return valid;
}

function openConfirmation({ title, body, confirmLabel = "Confirm", danger = false, trigger, action }) {
  byId("confirmation-title").textContent = title;
  byId("confirmation-body").replaceChildren(make("p", "mb-0", body));
  const confirmButton = byId("confirmation-accept");
  confirmButton.textContent = confirmLabel;
  confirmButton.className = `btn ${danger ? "btn-danger" : "btn-primary"}`;
  confirmationAction = action;
  confirmationTrigger = trigger;
  bootstrap.Modal.getOrCreateInstance(byId("confirmation-modal")).show();
}

function runConfirmation() {
  const button = byId("confirmation-accept");
  button.disabled = true;
  if (confirmationAction) {
    Promise.resolve(confirmationAction()).finally(() => {
      button.disabled = false;
      bootstrap.Modal.getOrCreateInstance(byId("confirmation-modal")).hide();
    });
  } else {
    button.disabled = false;
    bootstrap.Modal.getOrCreateInstance(byId("confirmation-modal")).hide();
  }
}

function updateApiStatus(online, message) {
  const status = byId("api-status");
  status.textContent = message;
  status.classList.toggle("text-success", online);
  status.classList.toggle("text-danger", !online);
}

function createEmptyRow(columnCount) {
  const row = make("tr");
  const cell = make("td", "text-center text-muted", "Nothing to show yet");
  cell.colSpan = columnCount;
  row.append(cell);
  return row;
}

function createPersonCell(name, secondary) {
  const cell = make("div");
  const strong = make("strong", "", name || "Unknown customer");
  cell.append(strong);
  if (secondary) cell.append(make("div", "small text-muted", secondary));
  return cell;
}

function renderReviews(query = "") {
  const normalizedQuery = query.trim().toLowerCase();
  const rows = byId("review-rows");
  rows.replaceChildren();
  const filtered = reviewItems.filter((item) => {
    const searchable = [
      item.a?.name, item.b?.name, item.a?.source_system, item.a?.source_id,
      item.b?.source_system, item.b?.source_id,
    ].join(" ").toLowerCase();
    return searchable.includes(normalizedQuery);
  });
  byId("review-total").textContent = `${filtered.length} ${filtered.length === 1 ? "match" : "matches"}`;
  if (!filtered.length) {
    rows.append(createEmptyRow(4));
    return;
  }
  filtered.forEach((item) => {
    const row = make("tr");
    const match = make("td");
    const names = make("div", "mb-1");
    names.append(document.createTextNode(item.a?.name || item.a?.source_id || "Record A"));
    names.append(document.createTextNode(" ↔ "));
    names.append(document.createTextNode(item.b?.name || item.b?.source_id || "Record B"));
    match.append(names);
    match.append(make("small", "text-muted", `${item.a?.source_system || "Source"} · ${item.a?.source_id || "—"}; ${item.b?.source_system || "Source"} · ${item.b?.source_id || "—"}`));
    const confidence = make("td");
    confidence.append(make("span", "badge text-bg-warning", `Open · ${Math.round((Number(item.score) || 0) * 100)}% match`));
    const submitted = make("td", "", item.created_at ? new Date(item.created_at).toLocaleDateString() : "—");
    const actions = make("td", "text-end");
    const group = make("div", "d-flex flex-wrap justify-content-end gap-2");
    const accept = make("button", "btn btn-sm btn-primary", "Accept");
    accept.type = "button";
    accept.dataset.reviewId = item.id;
    accept.dataset.decision = "accept";
    accept.setAttribute("aria-label", `Accept potential match ${item.id}`);
    const reject = make("button", "btn btn-sm btn-outline-secondary", "Reject");
    reject.type = "button";
    reject.dataset.reviewId = item.id;
    reject.dataset.decision = "reject";
    reject.setAttribute("aria-label", `Reject potential match ${item.id}`);
    group.append(accept, reject);
    actions.append(group);
    row.append(match, confidence, submitted, actions);
    rows.append(row);
  });
}

async function loadReviews() {
  try {
    const payload = await apiFetch("/review-queue");
    reviewItems = Array.isArray(payload.items) ? payload.items : [];
    renderReviews(byId("review-search").value);
    return payload;
  } catch (error) {
    byId("review-rows").replaceChildren(createEmptyRow(4));
    byId("review-total").textContent = "Unavailable";
    throw error;
  }
}

function renderProfiles(query = "") {
  const normalizedQuery = query.trim().toLowerCase();
  const rows = byId("profile-rows");
  rows.replaceChildren();
  const filtered = profiles.filter((profile) => `${profile.name || ""} ${profile.email || ""} ${profile.golden_id || ""}`.toLowerCase().includes(normalizedQuery));
  byId("profile-total").textContent = `${filtered.length} ${filtered.length === 1 ? "profile" : "profiles"}`;
  if (!filtered.length) {
    rows.append(createEmptyRow(6));
    return;
  }
  filtered.forEach((profile) => {
    const row = make("tr");
    const customer = make("td");
    customer.append(createPersonCell(profile.name, profile.email || profile.mobile || ""));
    const id = make("td", "", profile.golden_id);
    const spend = make("td", "number-cell", formatNumber(profile.total_spend_12m));
    const visits = make("td", "number-cell", formatNumber(profile.visits_12m));
    const age = make("td", "", profile.age_band || "Not known");
    const sourceAction = make("td", "text-end");
    const button = make("button", "btn btn-sm btn-outline-secondary", "Manage sources");
    button.type = "button";
    button.dataset.goldenId = profile.golden_id;
    button.setAttribute("aria-label", `Manage linked sources for ${profile.golden_id}`);
    sourceAction.append(button);
    row.append(customer, id, spend, visits, age, sourceAction);
    rows.append(row);
  });
}

async function loadProfiles() {
  try {
    const payload = await apiFetch("/golden");
    profiles = Array.isArray(payload.items) ? payload.items : [];
    renderProfiles(byId("profile-search").value);
    return payload;
  } catch (error) {
    byId("profile-rows").replaceChildren(createEmptyRow(6));
    byId("profile-total").textContent = "Unavailable";
    throw error;
  }
}

function addRule() {
  const index = byId("rule-list").children.length + 1;
  const row = make("div", "rule-row row g-3 mb-3");
  const fieldCol = make("div", "col-12 col-md-4");
  const fieldLabel = make("label", "form-label", "Customer field");
  const field = make("select", "form-select");
  field.id = `rule-field-${index}`;
  field.dataset.ruleField = "true";
  fieldLabel.htmlFor = field.id;
  segmentFields.forEach(([value, label]) => {
    const option = make("option", "", label);
    option.value = value;
    field.append(option);
  });
  fieldCol.append(fieldLabel, field);

  const opCol = make("div", "col-12 col-md-3");
  const opLabel = make("label", "form-label", "Condition");
  const operator = make("select", "form-select");
  operator.id = `rule-op-${index}`;
  operator.dataset.ruleOperator = "true";
  opLabel.htmlFor = operator.id;
  opCol.append(opLabel, operator);

  const valueCol = make("div", "col-10 col-md-4");
  const valueLabel = make("label", "form-label", "Value");
  const valueContainer = make("div");
  valueLabel.htmlFor = `rule-value-${index}`;
  valueContainer.dataset.valueContainer = "true";
  valueCol.append(valueLabel, valueContainer);

  const removeCol = make("div", "col-2 col-md-1 d-flex align-items-end");
  const remove = make("button", "btn btn-outline-secondary w-100", "Remove");
  remove.type = "button";
  remove.dataset.removeRule = "true";
  remove.setAttribute("aria-label", `Remove audience rule ${index}`);
  removeCol.append(remove);
  row.append(fieldCol, opCol, valueCol, removeCol);
  byId("rule-list").append(row);
  updateRuleControls(row);
}

function updateRuleControls(row) {
  const field = row.querySelector("[data-rule-field]").value;
  const operator = row.querySelector("[data-rule-operator]");
  const valueContainer = row.querySelector("[data-value-container]");
  const valueLabel = row.querySelector("label[for^='rule-value-']");
  const previous = operator.value;
  const allowedOps = textFields.has(field) || consentFields.has(field) ? ["=", "!="] : ["=", "!=", ">", ">=", "<", "<="];
  operator.replaceChildren();
  allowedOps.forEach((op) => {
    const option = make("option", "", op);
    option.value = op;
    operator.append(option);
  });
  operator.value = allowedOps.includes(previous) ? previous : "=";

  const valueId = valueLabel.htmlFor;
  valueContainer.replaceChildren();
  let value;
  if (consentFields.has(field)) {
    value = make("select", "form-select");
    [["true", "True"], ["false", "False"]].forEach(([choice, label]) => {
      const option = make("option", "", label);
      option.value = choice;
      value.append(option);
    });
  } else {
    value = make("input", "form-control");
    value.type = numericFields.has(field) ? "number" : "text";
    if (numericFields.has(field)) {
      value.required = true;
      value.min = "0";
      value.step = field === "visits_12m" ? "1" : "any";
    } else {
      value.required = true;
      value.placeholder = field === "age_band" ? "e.g. 25-34" : "e.g. Apparel";
      if (field === "age_band") value.pattern = "(<18|18-24|25-34|35-44|45-54|55\\+)";
    }
  }
  value.id = valueId;
  value.dataset.ruleValue = "true";
  const feedback = make("div", "invalid-feedback");
  feedback.id = `${valueId}-error`;
  value.setAttribute("aria-describedby", feedback.id);
  valueContainer.append(value, feedback);
}

function collectRules() {
  return [...byId("rule-list").querySelectorAll(".rule-row")].map((row, index) => {
    const field = row.querySelector("[data-rule-field]").value;
    const valueField = row.querySelector("[data-rule-value]");
    let value = valueField.value.trim();
    if (numericFields.has(field)) {
      if (value === "" || !Number.isFinite(Number(value)) || Number(value) < 0 ||
          (field === "visits_12m" && !Number.isInteger(Number(value)))) {
        throw new Error(`Rule ${index + 1} needs a valid non-negative ${field === "visits_12m" ? "whole number" : "number"}.`);
      }
      value = Number(value);
    } else if (consentFields.has(field)) {
      value = value === "true";
    } else if (!value) {
      throw new Error(`Rule ${index + 1} needs a value.`);
    }
    return { field, op: row.querySelector("[data-rule-operator]").value, value };
  });
}

function renderSegments() {
  const list = byId("segment-list");
  list.replaceChildren();
  if (!segments.length) {
    const col = make("div", "col-12");
    col.append(make("p", "text-muted", "Nothing to show yet"));
    list.append(col);
    return;
  }
  segments.forEach((segment) => {
    const col = make("div", "col-12");
    const card = make("article", "card h-100");
    const body = make("div", "card-body");
    const title = make("h3", "h5 card-title", segment.name);
    const meta = make("p", "small text-muted", `Owner: ${segment.owner || "analyst"} · Updated ${segment.last_refreshed ? new Date(segment.last_refreshed).toLocaleString() : "not refreshed"}`);
    const memberBadge = make("span", "badge text-bg-secondary mb-3", `${formatNumber(segment.member_count)} members`);
    const ruleList = make("ul", "small");
    (Array.isArray(segment.rules) ? segment.rules : []).forEach((rule) => {
      const item = make("li", "", `${rule.field} ${rule.op} ${rule.value}`);
      ruleList.append(item);
    });
    const exportForm = make("div", "row g-3 align-items-end");
    const channelCol = make("div", "col-12 col-md-4");
    const channelLabel = make("label", "form-label", "Export channel");
    const channel = make("select", "form-select");
    channel.id = `segment-channel-${segment.segment_id}`;
    channel.dataset.channel = "true";
    channelLabel.htmlFor = channel.id;
    [["email", "Email"], ["sms", "SMS"], ["whatsapp", "WhatsApp"]].forEach(([value, label]) => {
      const option = make("option", "", label);
      option.value = value;
      channel.append(option);
    });
    channelCol.append(channelLabel, channel);
    const actionCol = make("div", "col-12 col-md-8 d-flex flex-wrap gap-2");
    const exportButton = make("button", "btn btn-primary", "Export consented members");
    exportButton.type = "button";
    exportButton.dataset.exportSegment = segment.segment_id;
    const refreshButton = make("button", "btn btn-outline-secondary", "Refresh count");
    refreshButton.type = "button";
    refreshButton.dataset.refreshSegment = segment.segment_id;
    actionCol.append(exportButton, refreshButton);
    exportForm.append(channelCol, actionCol);
    body.append(title, meta, memberBadge, ruleList, exportForm);
    card.append(body);
    col.append(card);
    list.append(col);
  });
}

async function loadSegments() {
  try {
    const payload = await apiFetch("/segments");
    segments = Array.isArray(payload.items) ? payload.items : [];
    renderSegments();
    return payload;
  } catch (error) {
    byId("segment-list").replaceChildren(make("div", "col-12 text-danger", error.message));
    throw error;
  }
}

async function loadDashboard() {
  try {
    const [profilePayload, reviewPayload, segmentPayload] = await Promise.all([
      apiFetch("/golden"),
      apiFetch("/review-queue"),
      apiFetch("/segments"),
    ]);
    byId("profile-count").textContent = profilePayload.count ?? profilePayload.items?.length ?? 0;
    byId("review-count").textContent = reviewPayload.count ?? reviewPayload.items?.length ?? 0;
    byId("segment-count").textContent = segmentPayload.count ?? segmentPayload.items?.length ?? 0;
    updateApiStatus(true, "Connected");
  } catch (error) {
    byId("profile-count").textContent = "—";
    byId("review-count").textContent = "—";
    byId("segment-count").textContent = "—";
    updateApiStatus(false, "Unavailable");
    throw error;
  }
}

async function refreshWorkspace() {
  clearStatus();
  showStatus("info", "Refreshing customer workspace…");
  const results = await Promise.allSettled([loadDashboard(), loadReviews(), loadProfiles(), loadSegments()]);
  if (results.some((result) => result.status === "rejected")) {
    const failure = results.find((result) => result.status === "rejected");
    showStatus("danger", `Could not refresh all workspace data: ${failure.reason.message}`);
    return;
  }
  clearStatus();
}

function updateSourceGuide(loadExample = false) {
  const source = byId("ingest-source").value;
  byId("source-id-hint").textContent = sourceConfig[source].id;
  if (loadExample) byId("ingest-records").value = JSON.stringify(examples[source], null, 2);
}

function validateRecords(source, records) {
  if (!Array.isArray(records) || records.length === 0) throw new Error("Enter a JSON array with at least one record.");
  const idField = sourceConfig[source].id;
  records.forEach((record, index) => {
    if (!record || typeof record !== "object" || Array.isArray(record)) {
      throw new Error(`Record ${index + 1} must be a JSON object.`);
    }
    if (record[idField] === undefined || String(record[idField]).trim() === "") {
      throw new Error(`Record ${index + 1} needs a non-empty "${idField}" field.`);
    }
    for (const field of ["spend", "visits"]) {
      if (record[field] !== undefined && record[field] !== "" &&
          (!Number.isFinite(Number(record[field])) || Number(record[field]) < 0)) {
        throw new Error(`Record ${index + 1}: ${field} must be a non-negative number.`);
      }
    }
    if (record.age !== undefined && record.age !== "" &&
        (!Number.isInteger(Number(record.age)) || Number(record.age) < 0)) {
      throw new Error(`Record ${index + 1}: age must be a non-negative whole number.`);
    }
  });
}

function debounce(callback, delay = 300) {
  let timer;
  return (...args) => {
    window.clearTimeout(timer);
    timer = window.setTimeout(() => callback(...args), delay);
  };
}

async function requestDecision(item, decision, trigger) {
  const accepted = decision === "accept";
  const pair = `${item.a?.name || item.a?.source_id || "Record A"} and ${item.b?.name || item.b?.source_id || "Record B"}`;
  openConfirmation({
    title: accepted ? "Combine these customer records?" : "Keep these records separate?",
    body: accepted
      ? `This will accept the suggested match and combine the two source records for ${pair}.`
      : `This will reject the suggested match for ${pair}; their profiles will remain separate.`,
    confirmLabel: accepted ? "Accept match" : "Reject match",
    trigger,
    action: async () => {
      showStatus("info", `Saving review decision for ${pair}…`);
      try {
        await apiFetch(`/review-queue/${encodeURIComponent(item.id)}/decision`, {
          method: "POST",
          body: JSON.stringify({ decision }),
        });
        await Promise.all([loadReviews(), loadProfiles(), loadDashboard()]);
        showStatus("success", `Review ${item.id} was ${accepted ? "accepted" : "rejected"}.`);
      } catch (error) {
        showStatus("danger", `Could not update review ${item.id}: ${error.message}`);
      }
    },
  });
}

async function requestUnmerge(goldenId, trigger) {
  showStatus("info", `Loading linked source records for ${goldenId}…`);
  try {
    const profile = await apiFetch(`/golden/${encodeURIComponent(goldenId)}`);
    const sources = Array.isArray(profile.sources) ? profile.sources : [];
    if (!sources.length) {
      showStatus("warning", `Profile ${goldenId} has no linked source records to separate.`);
      return;
    }
    const selection = make("select", "form-select mt-2");
    selection.id = "unmerge-source-choice";
    selection.setAttribute("aria-label", "Source record to separate");
    sources.forEach((source, index) => {
      const option = make("option", "", `${source.source_system} · ${source.source_id} (${source.match_rule}, ${Math.round((Number(source.score) || 0) * 100)}%)`);
      option.value = String(index);
      selection.append(option);
    });
    const body = make("div");
    body.append(make("p", "", `Separate one source record from profile ${goldenId}? This updates the identity links and may create a separate profile.`));
    body.append(make("p", "small text-muted mb-0", `${sources.length} linked source record${sources.length === 1 ? "" : "s"} available.`));
    body.append(selection);
    openConfirmation({
      title: "Separate this source record?",
      body: "",
      confirmLabel: "Separate record",
      danger: true,
      trigger,
      action: async () => {
        const source = sources[Number(selection.value)];
        if (!source) return;
        showStatus("info", `Separating ${source.source_system} record ${source.source_id}…`);
        try {
          await apiFetch(`/golden/${encodeURIComponent(goldenId)}/unmerge`, {
            method: "POST",
            body: JSON.stringify({ source_system: source.source_system, source_id: source.source_id }),
          });
          await Promise.all([loadProfiles(), loadDashboard()]);
          showStatus("success", `Source record ${source.source_id} was separated from ${goldenId}.`);
        } catch (error) {
          showStatus("danger", `Could not separate source record: ${error.message}`);
        }
      },
    });
    byId("confirmation-body").replaceChildren(body);
  } catch (error) {
    showStatus("danger", `Could not load linked source records: ${error.message}`);
  }
}

function requestIngest(records) {
  const source = byId("ingest-source").value;
  openConfirmation({
    title: "Send these records?",
    body: `Ingest ${records.length} ${source} record${records.length === 1 ? "" : "s"} and run identity matching. Invalid records may be skipped and reported.`,
    confirmLabel: "Ingest records",
    trigger: byId("ingest-form").querySelector('[type="submit"]'),
    action: async () => {
      showStatus("info", `Ingesting ${records.length} ${source} record${records.length === 1 ? "" : "s"}…`);
      try {
        const payload = await apiFetch(`/ingest/${source}`, {
          method: "POST",
          body: JSON.stringify({ records }),
        });
        await Promise.all([loadDashboard(), loadReviews(), loadProfiles()]);
        if (payload.skipped > 0) {
          const reasons = (payload.errors || []).map((item) => `Record ${Number(item.index) + 1}: ${item.error}`);
          showStatus("warning", `Partially completed: loaded ${payload.loaded}; skipped ${payload.skipped}.`, reasons);
        } else {
          showStatus("success", `Ingested ${payload.loaded} ${source} record${payload.loaded === 1 ? "" : "s"}; created ${payload.match?.created ?? 0}, merged ${payload.match?.merged ?? 0}, and queued ${payload.match?.queued_for_review ?? 0} for review.`);
        }
      } catch (error) {
        showStatus("danger", `Ingestion failed: ${error.message}`);
      }
    },
  });
}

function requestSegmentCreate(name, owner, rules, trigger) {
  openConfirmation({
    title: "Create this segment?",
    body: `Create “${name}” for ${owner} with ${rules.length} rule${rules.length === 1 ? "" : "s"}. All rules must match.`,
    confirmLabel: "Create segment",
    trigger,
    action: async () => {
      showStatus("info", `Creating segment “${name}”…`);
      try {
        const created = await apiFetch("/segments", {
          method: "POST",
          body: JSON.stringify({ name, owner, rules }),
        });
        await Promise.all([loadSegments(), loadDashboard()]);
        showStatus("success", `Segment “${created.name}” created with ${created.member_count} eligible member${created.member_count === 1 ? "" : "s"}.`);
        byId("segment-form").reset();
        byId("segment-owner").value = "analyst";
        byId("rule-list").replaceChildren();
        addRule();
      } catch (error) {
        showStatus("danger", `Could not create segment: ${error.message}`);
      }
    },
  });
}

function requestSegmentExport(segment, channel, trigger) {
  openConfirmation({
    title: "Export these segment members?",
    body: `Check up to ${formatNumber(segment.member_count)} matching members for ${channel} consent and age eligibility. The export contains only eligible profile IDs and the selected channel.`,
    confirmLabel: "Export members",
    trigger,
    action: async () => {
      showStatus("info", `Preparing ${channel} export for “${segment.name}”…`);
      try {
        const result = await apiFetch(`/segments/${encodeURIComponent(segment.segment_id)}/export`, {
          method: "POST",
          body: JSON.stringify({ channel }),
        });
        showStatus("success", `Export ready: ${result.count} consented ${channel} member${result.count === 1 ? "" : "s"}.`);
      } catch (error) {
        showStatus("danger", `Export failed: ${error.message}`);
      }
    },
  });
}

async function refreshSegment(segmentId, trigger) {
  const segment = segments.find((item) => String(item.segment_id) === String(segmentId));
  openConfirmation({
    title: "Refresh this segment?",
    body: `Recalculate the eligible member count for segment ${segmentId}, currently ${formatNumber(segment?.member_count)}.`,
    confirmLabel: "Refresh count",
    trigger,
    action: async () => {
      showStatus("info", `Refreshing segment ${segmentId}…`);
      try {
        await apiFetch(`/segments/${encodeURIComponent(segmentId)}/refresh`, { method: "POST", body: "{}" });
        await Promise.all([loadSegments(), loadDashboard()]);
        showStatus("success", `Segment ${segmentId} member count refreshed.`);
      } catch (error) {
        showStatus("danger", `Could not refresh segment: ${error.message}`);
      }
    },
  });
}

function updateNavigation() {
  const current = window.location.hash || "#home";
  document.querySelectorAll(".navbar-nav .nav-link").forEach((link) => {
    if (link.getAttribute("href") === current) {
      link.setAttribute("aria-current", "page");
    } else {
      link.removeAttribute("aria-current");
    }
  });
}

function initTheme() {
  const dark = localStorage.getItem("ret-cp04-theme") === "dark";
  document.body.dataset.theme = dark ? "dark" : "light";
  const toggle = byId("theme-toggle");
  toggle.setAttribute("aria-pressed", String(dark));
  toggle.textContent = dark ? "Enable light theme" : "Enable dark theme";
  toggle.addEventListener("click", () => {
    const enableDark = document.body.dataset.theme !== "dark";
    document.body.dataset.theme = enableDark ? "dark" : "light";
    localStorage.setItem("ret-cp04-theme", enableDark ? "dark" : "light");
    toggle.setAttribute("aria-pressed", String(enableDark));
    toggle.textContent = enableDark ? "Enable light theme" : "Enable dark theme";
  });
}

document.addEventListener("DOMContentLoaded", () => {
  updateSourceGuide(true);
  addRule();
  initTheme();
  updateNavigation();
  refreshWorkspace();

  window.addEventListener("hashchange", updateNavigation);
  byId("confirmation-accept").addEventListener("click", runConfirmation);
  byId("confirmation-modal").addEventListener("hidden.bs.modal", () => {
    if (confirmationTrigger?.isConnected) confirmationTrigger.focus();
    confirmationAction = null;
    confirmationTrigger = null;
  });

  byId("ingest-source").addEventListener("change", () => {
    updateSourceGuide();
    clearFieldError(byId("ingest-source"), "ingest-source-error");
  });
  byId("load-example").addEventListener("click", () => {
    updateSourceGuide(true);
    clearFieldError(byId("ingest-records"), "ingest-records-error");
  });
  byId("ingest-source").addEventListener("change", () => clearFieldError(byId("ingest-source"), "ingest-source-error"));
  byId("ingest-records").addEventListener("input", () => clearFieldError(byId("ingest-records"), "ingest-records-error"));
  document.querySelectorAll("form").forEach((form) => {
    form.addEventListener("input", (event) => {
      const field = event.target;
      if (!field.matches("input, select, textarea")) return;
      field.setCustomValidity("");
      field.classList.remove("is-invalid");
      const feedback = field.parentElement.querySelector(".invalid-feedback");
      if (feedback) feedback.textContent = "";
    });
  });
  byId("ingest-form").addEventListener("submit", (event) => {
    event.preventDefault();
    const sourceField = byId("ingest-source");
    const recordsField = byId("ingest-records");
    let records;
    let parseError = "";
    try {
      records = JSON.parse(recordsField.value);
      validateRecords(sourceField.value, records);
    } catch (error) {
      parseError = error.message;
    }
    setFieldError(recordsField, "ingest-records-error", parseError);
    setFieldError(sourceField, "ingest-source-error", "");
    if (!validateForm(event.currentTarget)) return;
    requestIngest(records);
  });

  byId("review-search").addEventListener("input", () => {
    window.clearTimeout(reviewTimer);
    reviewTimer = window.setTimeout(() => renderReviews(byId("review-search").value), 300);
  });
  byId("profile-search").addEventListener("input", () => {
    window.clearTimeout(profileTimer);
    profileTimer = window.setTimeout(() => renderProfiles(byId("profile-search").value), 300);
  });
  byId("refresh-reviews").addEventListener("click", async (event) => {
    showStatus("info", "Refreshing review queue…");
    try {
      await loadReviews();
      showStatus("success", "Review queue refreshed.");
    } catch (error) {
      showStatus("danger", `Could not refresh review queue: ${error.message}`);
      event.currentTarget.focus();
    }
  });
  byId("refresh-profiles").addEventListener("click", async (event) => {
    showStatus("info", "Refreshing golden profiles…");
    try {
      await loadProfiles();
      showStatus("success", "Golden profiles refreshed.");
    } catch (error) {
      showStatus("danger", `Could not refresh golden profiles: ${error.message}`);
      event.currentTarget.focus();
    }
  });
  byId("review-rows").addEventListener("click", (event) => {
    const trigger = event.target.closest("[data-review-id]");
    if (!trigger) return;
    const item = reviewItems.find((candidate) => String(candidate.id) === trigger.dataset.reviewId);
    if (item) requestDecision(item, trigger.dataset.decision, trigger);
  });
  byId("profile-rows").addEventListener("click", (event) => {
    const trigger = event.target.closest("[data-golden-id]");
    if (trigger) requestUnmerge(trigger.dataset.goldenId, trigger);
  });

  byId("add-rule").addEventListener("click", addRule);
  byId("rule-list").addEventListener("change", (event) => {
    if (event.target.matches("[data-rule-field]")) updateRuleControls(event.target.closest(".rule-row"));
  });
  byId("rule-list").addEventListener("click", (event) => {
    const remove = event.target.closest("[data-remove-rule]");
    if (!remove) return;
    const rows = byId("rule-list").querySelectorAll(".rule-row");
    if (rows.length === 1) {
      showStatus("warning", "A segment needs at least one audience rule.");
      return;
    }
    remove.closest(".rule-row").remove();
  });
  byId("segment-form").addEventListener("submit", (event) => {
    event.preventDefault();
    if (!validateForm(event.currentTarget)) return;
    try {
      requestSegmentCreate(
        byId("segment-name").value.trim(),
        byId("segment-owner").value.trim() || "analyst",
        collectRules(),
        event.currentTarget.querySelector('[type="submit"]'),
      );
    } catch (error) {
      showStatus("danger", `Could not create segment: ${error.message}`);
    }
  });
  byId("segment-list").addEventListener("click", (event) => {
    const exportButton = event.target.closest("[data-export-segment]");
    const refreshButton = event.target.closest("[data-refresh-segment]");
    if (exportButton) {
      const segment = segments.find((item) => String(item.segment_id) === exportButton.dataset.exportSegment);
      const channel = exportButton.closest(".card-body").querySelector("[data-channel]").value;
      if (segment) requestSegmentExport(segment, channel, exportButton);
    } else if (refreshButton) {
      refreshSegment(refreshButton.dataset.refreshSegment, refreshButton);
    }
  });
});
