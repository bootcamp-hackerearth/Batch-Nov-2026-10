(() => {
  "use strict";

  // The API address comes from the <meta name="api-base-url"> tag in base.html.
  const DASHBOARD_API = document.querySelector('meta[name="api-base-url"]').content;

  const statusBox = document.getElementById("dashboard-status");
  const refreshButton = document.getElementById("dashboard-refresh");
  const updatedLabel = document.getElementById("dashboard-updated");

  function setText(id, text) {
    document.getElementById(id).textContent = text;
  }

  function number(value) {
    return Number(value).toLocaleString("en-IN");
  }

  function showStatus(kind, message, details) {
    const alert = document.createElement("div");
    alert.className = `alert alert-${kind} mb-2`;
    const title = document.createElement("p");
    title.className = "mb-0 fw-semibold";
    title.textContent = message;
    alert.appendChild(title);
    for (const text of details) {
      const line = document.createElement("p");
      line.className = "mb-0 small";
      line.textContent = text;
      alert.appendChild(line);
    }
    statusBox.replaceChildren(alert);
  }

  function fillCards(stats) {
    const bySource = stats.records.by_source;
    setText("stat-records", number(stats.records.total));
    setText("stat-records-detail",
            `pos ${number(bySource.pos)} \u00b7 ecom ${number(bySource.ecom)} \u00b7 loyalty ${number(bySource.loyalty)}`);

    setText("stat-links", number(stats.links.total));
    setText("stat-profiles", number(stats.profiles.total));
    setText("stat-merged", number(stats.profiles.merged));
    setText("stat-consent", number(stats.consent.marketing_email_granted));
    setText("stat-segments", number(stats.segments.total));

    const open = stats.review.open;
    setText("stat-review", number(open));
    const badge = document.getElementById("stat-review-badge");
    badge.className = open > 0 ? "badge text-bg-warning" : "badge text-bg-success";
    badge.textContent = open > 0 ? "Needs a decision" : "All clear";

    updatedLabel.textContent = `Updated ${new Date().toLocaleTimeString("en-IN")}`;
  }

  async function loadDashboard() {
    refreshButton.disabled = true;
    statusBox.replaceChildren();
    try {
      const response = await fetch(`${DASHBOARD_API}/api/v1/stats`);
      let data = null;
      try {
        data = await response.json();
      } catch (error) {
        data = null;
      }

      if (!response.ok) {
        showStatus("danger", `The API refused the request (HTTP ${response.status}).`,
                   data && data.error ? [data.error] : []);
      } else if (!data || !data.records || !data.profiles || !data.review) {
        showStatus("danger", "The API sent an answer this page does not understand.", []);
      } else {
        fillCards(data);
      }
    } catch (error) {
      showStatus("danger", "Could not reach the API.",
                 [`Check that it is running at ${DASHBOARD_API}.`]);
    } finally {
      refreshButton.disabled = false;
    }
  }

  refreshButton.addEventListener("click", loadDashboard);
  loadDashboard();
})();