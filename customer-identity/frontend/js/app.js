const API_BASE_URL = "http://127.0.0.1:5000/api/v1";

async function checkApi() {
  const badge = document.getElementById("apiStatus");

  try {
    const response = await fetch(API_BASE_URL + "/health");
    if (!response.ok) {
      throw new Error("HTTP " + response.status);
    }
    const data = await response.json();
    badge.textContent = data.status === "ok" ? "Connected" : "Unexpected reply";
    badge.className = data.status === "ok" ? "badge text-bg-success" : "badge text-bg-warning";
  } catch (error) {
    badge.textContent = "Not connected";
    badge.className = "badge text-bg-danger";
    console.error("API check failed:", error);
  }
}

checkApi();