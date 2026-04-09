/**
 * background.js — Service Worker
 * Calls backend API, stores results, manages auth token
 */

const API_BASE = "http://localhost:8000";

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message.type === "ANALYZE_REVIEWS") {
    analyzeReviews(message.reviews, message.platform)
      .then(results => sendResponse({ success: true, results }))
      .catch(err   => sendResponse({ success: false, error: err.message }));
    return true;
  }
  if (message.type === "GET_TOKEN") {
    chrome.storage.local.get("auth_token", d => sendResponse({ token: d.auth_token || null }));
    return true;
  }
  if (message.type === "SET_TOKEN") {
    chrome.storage.local.set({ auth_token: message.token }, () => sendResponse({ success: true }));
    return true;
  }
  if (message.type === "GET_STATS") {
    chrome.storage.local.get("flagged_reviews", d => sendResponse({ flagged: d.flagged_reviews || {} }));
    return true;
  }
  if (message.type === "CLEAR_STATS") {
    chrome.storage.local.remove("flagged_reviews", () => sendResponse({ success: true }));
    return true;
  }
});

async function analyzeReviews(reviews, platform) {
  const tokenData = await chrome.storage.local.get("auth_token");
  const token     = tokenData.auth_token;
  const results   = {};

  const BATCH_SIZE = 8;
  for (let i = 0; i < reviews.length; i += BATCH_SIZE) {
    const batch = reviews.slice(i, i + BATCH_SIZE);

    await Promise.all(batch.map(async (review) => {
      try {
        const headers = { "Content-Type": "application/json" };
        if (token) headers["Authorization"] = `Bearer ${token}`;

        const resp = await fetch(`${API_BASE}/api/analyze`, {
          method:  "POST",
          headers,
          body: JSON.stringify({
            text:   review.text,
            source: platform,
            author: review.author || "",
            rating: review.rating || 3,
          }),
        });

        if (resp.ok) {
          const data = await resp.json();
          results[review.id] = {
            is_fake:     data.fake_review?.is_fake     || false,
            is_abusive:  data.abuse?.is_abusive        || false,
            trust_score: data.trust?.score             || 50,
            fake_conf:   data.fake_review?.confidence  || 0,
            abuse_score: data.abuse?.toxicity_score    || 0,
          };
        }
      } catch(e) {
        console.warn("TI: API error", e.message);
      }
    }));

    if (i + BATCH_SIZE < reviews.length) {
      await new Promise(r => setTimeout(r, 200));
    }
  }

  // Persist results
  const existing = (await chrome.storage.local.get("flagged_reviews")).flagged_reviews || {};
  await chrome.storage.local.set({ flagged_reviews: { ...existing, ...results } });

  return results;
}

// Re-trigger on tab update
chrome.tabs.onUpdated.addListener((tabId, changeInfo, tab) => {
  if (changeInfo.status === "complete" && tab.url) {
    const platforms = ["zomato.com", "swiggy.com", "google.com/maps", "maps.google.com"];
    if (platforms.some(p => tab.url.includes(p))) {
      chrome.tabs.sendMessage(tabId, { type: "REANALYZE" }).catch(() => {});
    }
  }
});
