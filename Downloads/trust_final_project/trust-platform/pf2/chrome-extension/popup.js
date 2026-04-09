const API_BASE = "http://localhost:8000";

document.addEventListener("DOMContentLoaded", async () => {
  await checkAPI();
  await detectPlatform();
  await loadStats();
  await loadToken();
  setupButtons();
});

async function checkAPI() {
  const dot = document.getElementById("api-dot");
  const txt = document.getElementById("api-status");
  try {
    const r = await fetch(`${API_BASE}/health`, {
      signal: AbortSignal.timeout(3000)
    });
    if (r.ok) {
      dot.className      = "status-dot green";
      txt.textContent    = "Connected ✓";
      txt.style.color    = "#22c55e";
    } else throw new Error();
  } catch {
    dot.className   = "status-dot red";
    txt.textContent = "Offline — run docker compose up";
    txt.style.color = "#f87171";
    txt.style.fontSize = "10px";
  }
}

async function detectPlatform() {
  const badge = document.getElementById("platform-badge");
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab?.url) return;
  const url = tab.url;
  let platform = null;
  if (url.includes("zomato.com"))            platform = "🍕 Zomato";
  else if (url.includes("swiggy.com"))       platform = "🛵 Swiggy";
  else if (url.includes("google.com/maps") ||
           url.includes("maps.google.com"))  platform = "🗺️ Google Maps";

  if (platform) {
    badge.textContent = platform;
    badge.className   = "platform-badge active";
  } else {
    badge.textContent = "Open Zomato / Swiggy / Maps";
  }
}

async function loadStats() {
  const data = await chrome.storage.local.get("flagged_reviews");
  const all  = Object.values(data.flagged_reviews || {});
  document.getElementById("stat-fake").textContent  =
    all.filter(r => r.is_fake).length;
  document.getElementById("stat-abuse").textContent =
    all.filter(r => r.is_abusive).length;
  document.getElementById("stat-clean").textContent =
    all.filter(r => !r.is_fake && !r.is_abusive).length;
}

async function loadToken() {
  const data = await chrome.storage.local.get("auth_token");
  if (data.auth_token) {
    document.getElementById("token-input").placeholder = "Token saved ✓";
  }
}

function setupButtons() {
  // Analyze now
  document.getElementById("btn-analyze").addEventListener("click", async () => {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (tab?.id) {
      chrome.tabs.sendMessage(tab.id, { type: "REANALYZE" });
      window.close();
    }
  });

  // Clear
  document.getElementById("btn-clear").addEventListener("click", async () => {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (tab?.id) {
      chrome.scripting.executeScript({
        target: { tabId: tab.id },
        func: () => {
          document.querySelectorAll(".ti-badge").forEach(e => e.remove());
          document.querySelectorAll("[data-ti-id]").forEach(e => {
            e.style.outline = "";
            e.removeAttribute("data-ti-id");
          });
          document.getElementById("ti-banner")?.remove();
          document.getElementById("ti-toast")?.remove();
        },
      });
    }
    await chrome.storage.local.remove("flagged_reviews");
    await loadStats();
    window.close();
  });

  // YouTube
  document.getElementById("btn-yt-open").addEventListener("click", () => {
    chrome.tabs.create({ url: "http://localhost:3000" });
    window.close();
  });

  // Save token
  document.getElementById("token-save").addEventListener("click", async () => {
    const token = document.getElementById("token-input").value.trim();
    const msg   = document.getElementById("token-msg");
    if (!token) { showMsg(msg, "Please paste a token", true); return; }
    await chrome.storage.local.set({ auth_token: token });
    showMsg(msg, "✓ Token saved!");
    document.getElementById("token-input").value       = "";
    document.getElementById("token-input").placeholder = "Token saved ✓";
  });
}

function showMsg(el, text, isError = false) {
  el.textContent   = text;
  el.className     = `message${isError ? " error" : ""}`;
  el.style.display = "block";
  setTimeout(() => el.style.display = "none", 3000);
}
