/**
 * content.js
 * Runs automatically on Zomato / Swiggy / Google Maps
 * Extracts reviews → sends to Trust Integrity API → highlights flagged ones
 */

const PLATFORM = detectPlatform();
let   analyzed = false;
let   observer = null;

function detectPlatform() {
  const url = window.location.href;
  if (url.includes("zomato.com"))  return "Zomato";
  if (url.includes("swiggy.com"))  return "Swiggy";
  if (url.includes("google.com/maps") || url.includes("maps.google.com")) return "Google Maps";
  return null;
}

// ── Selectors — multiple fallbacks per platform ───────────────────────────
const SELECTORS = {
  Zomato: {
    cards: [
      '[class*="sc-"][class*="review"]',
      '[class*="reviewCard"]',
      'section[class*="review"]',
      '[class*="ReviewCard"]',
      '[class*="review-card"]',
      'div[class*="YOWF"]',
    ],
    text: [
      '[class*="reviewText"]', '[class*="review-text"]',
      '[class*="reviewBody"]', '[class*="ReviewText"]',
      'p[class*="sc-"]', 'p',
    ],
    author: [
      '[class*="reviewer"]', '[class*="userName"]',
      '[class*="ReviewerName"]', 'a[href*="users"]',
    ],
  },
  Swiggy: {
    cards: [
      '[class*="styles_reviewCard"]',
      '[class*="ReviewCard"]',
      '[class*="review-card"]',
      '[data-testid*="review"]',
      '[class*="ReviewContainer"]',
    ],
    text: [
      '[class*="reviewText"]', '[class*="ReviewText"]',
      '[class*="comment"]', '[class*="reviewComment"]', 'p',
    ],
    author: [
      '[class*="reviewerName"]', '[class*="userName"]',
      '[class*="ReviewerName"]',
    ],
  },
  "Google Maps": {
    cards: [
      'div[data-review-id]',
      '[class*="jftiEf"]',
      'div.jJc9Ad',
      '[jscontroller="fIQYlf"]',
      '[class*="WMbnJf"]',
    ],
    text: [
      '[class*="wiI7pd"]',
      'span[class*="wiI7pd"]',
      '.MyEned span',
      '[data-expandable-section]',
      'span[jscontroller]',
    ],
    author: [
      '.d4r55', '[class*="d4r55"]',
      'button[data-href*="contrib"]',
    ],
  },
};

function querySelector(el, selectors) {
  for (const sel of selectors) {
    try {
      const found = el.querySelector(sel);
      if (found) return found;
    } catch(e) {}
  }
  return null;
}

function querySelectorAll(selectors) {
  for (const sel of selectors) {
    try {
      const found = document.querySelectorAll(sel);
      if (found && found.length > 0) return found;
    } catch(e) {}
  }
  return [];
}

// ── Extract all visible reviews from the page ─────────────────────────────
function extractReviews() {
  if (!PLATFORM) return [];
  const sel   = SELECTORS[PLATFORM];
  const cards = querySelectorAll(sel.cards);
  const reviews = [];

  cards.forEach((card, idx) => {
    const textEl   = querySelector(card, sel.text);
    const authorEl = querySelector(card, sel.author);

    const text = textEl?.innerText?.trim();
    if (!text || text.length < 8) return;

    const id = `ti-${PLATFORM.replace(" ","-")}-${idx}`;
    card.setAttribute("data-ti-id", id);

    reviews.push({
      id,
      text,
      author: authorEl?.innerText?.trim() || "User",
      rating: 3,
    });
  });

  return reviews;
}

// ── Highlight a single review card ────────────────────────────────────────
function highlightCard(card, result) {
  card.querySelector(".ti-badge")?.remove();

  const badge = document.createElement("div");
  badge.className = "ti-badge";

  if (result.is_abusive) {
    badge.classList.add("ti-abusive");
    badge.innerHTML = `
      <div class="ti-badge-left">
        <span class="ti-icon">🚫</span>
        <div>
          <div class="ti-title">Abusive Review Detected</div>
          <div class="ti-sub">Toxicity score: ${Math.round((result.abuse_score||0) * 100)}%</div>
        </div>
      </div>
      <a class="ti-report-btn" href="${getReportLink()}" target="_blank">Report →</a>
    `;
    card.style.outline = "2px solid #ef4444";
    card.style.outlineOffset = "2px";
    card.style.borderRadius = "8px";

  } else if (result.is_fake) {
    badge.classList.add("ti-fake");
    badge.innerHTML = `
      <div class="ti-badge-left">
        <span class="ti-icon">🤖</span>
        <div>
          <div class="ti-title">Suspicious / Fake Review</div>
          <div class="ti-sub">Confidence: ${Math.round((result.fake_conf||0) * 100)}%</div>
        </div>
      </div>
      <a class="ti-report-btn" href="${getReportLink()}" target="_blank">Report →</a>
    `;
    card.style.outline = "2px solid #f97316";
    card.style.outlineOffset = "2px";
    card.style.borderRadius = "8px";

  } else {
    badge.classList.add("ti-clean");
    badge.innerHTML = `
      <div class="ti-badge-left">
        <span class="ti-icon">✅</span>
        <div>
          <div class="ti-title">Looks Genuine</div>
          <div class="ti-sub">Trust score: ${result.trust_score || 70}%</div>
        </div>
      </div>
    `;
  }

  card.style.position = "relative";
  card.insertBefore(badge, card.firstChild);
}

function getReportLink() {
  const url = window.location.href;
  if (url.includes("zomato.com"))      return "https://www.zomato.com/contact";
  if (url.includes("swiggy.com"))      return "https://partner.swiggy.com";
  if (url.includes("google.com/maps")) return "https://support.google.com/maps/answer/7189446";
  return "#";
}

// ── Loading toast ─────────────────────────────────────────────────────────
function showToast(msg, color = "#3b82f6") {
  document.getElementById("ti-toast")?.remove();
  const toast = document.createElement("div");
  toast.id = "ti-toast";
  toast.innerHTML = `
    <div style="display:flex;align-items:center;gap:10px;">
      <div class="ti-spin"></div>
      <span>${msg}</span>
    </div>
  `;
  toast.style.cssText = `
    position:fixed;bottom:24px;right:24px;z-index:2147483647;
    background:${color};color:white;padding:12px 18px;
    border-radius:10px;font-size:13px;font-weight:600;
    font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;
    box-shadow:0 4px 20px rgba(0,0,0,0.25);
    display:flex;align-items:center;gap:8px;
    animation:ti-slide-in 0.3s ease;
  `;
  document.body.appendChild(toast);
}

function hideToast() {
  document.getElementById("ti-toast")?.remove();
}

// ── Summary banner at top of page ─────────────────────────────────────────
function showBanner(results) {
  document.getElementById("ti-banner")?.remove();

  const vals    = Object.values(results);
  const total   = vals.length;
  const fake    = vals.filter(r => r.is_fake).length;
  const abusive = vals.filter(r => r.is_abusive).length;
  const clean   = total - fake - abusive;

  const banner = document.createElement("div");
  banner.id = "ti-banner";
  banner.innerHTML = `
    <div id="ti-banner-inner">
      <span style="font-size:16px;">🛡️</span>
      <strong>Trust Integrity</strong>
      <span class="ti-pill ti-pill-total">📊 ${total} analyzed</span>
      <span class="ti-pill ti-pill-fake">🤖 ${fake} fake</span>
      <span class="ti-pill ti-pill-abuse">🚫 ${abusive} abusive</span>
      <span class="ti-pill ti-pill-clean">✅ ${clean} clean</span>
      <button id="ti-banner-close">✕</button>
    </div>
  `;
  document.body.insertBefore(banner, document.body.firstChild);
  document.getElementById("ti-banner-close")
    ?.addEventListener("click", () => banner.remove());
}

// ── Main runner ───────────────────────────────────────────────────────────
async function runAnalysis() {
  if (!PLATFORM || analyzed) return;

  await new Promise(r => setTimeout(r, 2500));

  const reviews = extractReviews();
  if (reviews.length === 0) {
    // Try again after more delay (page still loading)
    setTimeout(() => { analyzed = false; runAnalysis(); }, 3000);
    return;
  }

  analyzed = true;
  showToast(`🛡️ Analyzing ${reviews.length} reviews...`);

  chrome.runtime.sendMessage(
    { type: "ANALYZE_REVIEWS", reviews, platform: PLATFORM },
    (response) => {
      hideToast();

      if (chrome.runtime.lastError || !response?.success) {
        showToast("⚠️ Trust Integrity: API offline", "#6b7280");
        setTimeout(hideToast, 3000);
        return;
      }

      const results = response.results;

      reviews.forEach(review => {
        const result = results[review.id];
        if (!result) return;
        const card = document.querySelector(`[data-ti-id="${review.id}"]`);
        if (card) highlightCard(card, result);
      });

      showBanner(results);
    }
  );
}

// ── Listen for popup trigger ──────────────────────────────────────────────
chrome.runtime.onMessage.addListener((message) => {
  if (message.type === "REANALYZE") {
    analyzed = false;
    // Remove all existing badges first
    document.querySelectorAll(".ti-badge").forEach(el => el.remove());
    document.querySelectorAll("[data-ti-id]").forEach(el => {
      el.style.outline = "";
      el.removeAttribute("data-ti-id");
    });
    runAnalysis();
  }
});

// ── Auto-start ────────────────────────────────────────────────────────────
if (PLATFORM) {
  if (document.readyState === "complete") {
    runAnalysis();
  } else {
    window.addEventListener("load", runAnalysis);
  }

  // Watch for SPA navigation / lazy loaded reviews
  observer = new MutationObserver(() => {
    const sel = SELECTORS[PLATFORM]?.cards || [];
    for (const s of sel) {
      try {
        if (document.querySelectorAll(s).length > 0 && !analyzed) {
          runAnalysis();
          break;
        }
      } catch(e) {}
    }
  });
  observer.observe(document.body, { childList: true, subtree: true });
}
