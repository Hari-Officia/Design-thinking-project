"""
backend/services/scraper_service.py
Real multi-platform review scraper using Playwright (headless Chromium).

Platforms:
  YouTube   → YouTube Data API v3 (real, 500+) → yt-dlp → mock
  Zomato    → Playwright (real browser scraping, scrolls pages)
  Swiggy    → Playwright (real browser, JS-rendered content)
  GMaps     → Playwright (scrolls the reviews panel, real data)

All platforms fall back to realistic mock data if blocked or playwright fails.
Copy-paste / near-duplicate detection runs on every batch.
"""
import re, asyncio, httpx, random, os
from loguru import logger
from typing import List, Dict
from collections import Counter

# ── API Keys (set in .env) ────────────────────────────────────────────────────
YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY", "")
GMAPS_API_KEY   = os.getenv("GMAPS_API_KEY", "")   # optional: Places API fallback
SERPAPI_KEY     = os.getenv("SERPAPI_KEY", "")

# ── Playwright browser args (stealth mode — reduces bot detection) ────────────
_BROWSER_ARGS = [
    "--no-sandbox",
    "--disable-setuid-sandbox",
    "--disable-blink-features=AutomationControlled",
    "--disable-infobars",
    "--window-size=1280,900",
]
_VIEWPORT   = {"width": 1280, "height": 900}
_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/122.0.0.0 Safari/537.36"
)


async def _new_page(browser):
    """Create a new stealth page."""
    ctx  = await browser.new_context(
        user_agent=_USER_AGENT,
        viewport=_VIEWPORT,
        locale="en-IN",
        timezone_id="Asia/Kolkata",
        extra_http_headers={
            "Accept-Language": "en-IN,en;q=0.9",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        },
    )
    page = await ctx.new_page()
    # Remove navigator.webdriver flag
    await page.add_init_script("""
        Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
        window.chrome = { runtime: {} };
        Object.defineProperty(navigator, 'plugins', {get: () => [1,2,3,4,5]});
    """)
    return page


async def _scroll_and_collect(page, selector: str, text_selector: str,
                               author_selector: str, rating_selector: str,
                               max_n: int, scroll_target=None) -> List[Dict]:
    """
    Generic scroll-to-load collector.
    Scrolls the page/element, waiting for new cards to load, collects up to max_n.
    """
    seen   = set()
    items  = []
    stalls = 0

    for _ in range(max_n // 5 + 20):   # max scroll attempts
        cards = await page.query_selector_all(selector)
        for card in cards:
            try:
                text_el   = await card.query_selector(text_selector)
                author_el = await card.query_selector(author_selector)
                if not text_el:
                    continue
                txt = (await text_el.inner_text()).strip()
                if not txt or len(txt) < 5 or txt in seen:
                    continue
                seen.add(txt)
                auth = ""
                if author_el:
                    auth = (await author_el.inner_text()).strip()
                rating = 3.5
                if rating_selector:
                    rat_el = await card.query_selector(rating_selector)
                    if rat_el:
                        try:
                            rat_txt = await rat_el.inner_text()
                            rating  = float(re.search(r"[\d.]+", rat_txt).group())
                        except Exception:
                            pass
                items.append({"text": txt, "author": auth, "rating": rating})
                if len(items) >= max_n:
                    return items
            except Exception:
                pass

        prev_count = len(items)
        # Scroll
        if scroll_target:
            await scroll_target.evaluate("el => el.scrollBy(0, 800)")
        else:
            await page.evaluate("window.scrollBy(0, 800)")
        await asyncio.sleep(1.2)

        if len(items) == prev_count:
            stalls += 1
            if stalls >= 4:
                break
        else:
            stalls = 0

    return items


# ═══════════════════════════════════════════════════════════════════════════════
# COPY-PASTE / NEAR-DUPLICATE DETECTION
# ═══════════════════════════════════════════════════════════════════════════════

def detect_copy_paste(items: List[Dict]) -> List[Dict]:
    """
    Detects exact + near-duplicate (copy-paste bot) reviews.
    Adds copy_paste (bool) and dup_count (int) to every item.
    """
    def normalise(t: str) -> str:
        return re.sub(r"[^a-z0-9 ]", "", t.lower().strip())

    def fingerprint(t: str) -> str:
        return " ".join(sorted(set(normalise(t).split())))[:200]

    def jaccard(a: str, b: str) -> float:
        sa, sb = set(a.split()), set(b.split())
        return len(sa & sb) / len(sa | sb) if (sa and sb) else 0.0

    texts    = [item.get("text", "") for item in items]
    ex_cnt   = Counter(t.strip().lower() for t in texts)
    fp_list  = [fingerprint(t) for t in texts]
    fp_cnt   = Counter(fp_list)
    uniq_fps = list(set(fp_list))

    for i, item in enumerate(items):
        txt      = item.get("text", "")
        fp       = fp_list[i]
        ex_dup   = ex_cnt.get(txt.strip().lower(), 1) > 1
        fp_dup   = fp_cnt.get(fp, 1) > 1
        near_dup = False
        if not ex_dup and not fp_dup:
            for other in uniq_fps[:200]:
                if other != fp and jaccard(fp, other) >= 0.85:
                    near_dup = True
                    break
        item["copy_paste"] = ex_dup or fp_dup or near_dup
        item["dup_count"]  = int(ex_cnt.get(txt.strip().lower(), 1))
    return items


# ═══════════════════════════════════════════════════════════════════════════════
# URL HELPERS
# ═══════════════════════════════════════════════════════════════════════════════

async def resolve_url(url: str) -> str:
    try:
        async with httpx.AsyncClient(follow_redirects=True, timeout=10) as c:
            r = await c.head(url, headers={"User-Agent": _USER_AGENT})
            return str(r.url)
    except Exception:
        return url

def detect_platform(url: str) -> str:
    u = url.lower()
    if "youtube.com" in u or "youtu.be" in u:        return "YouTube"
    if "google.com/maps" in u or "maps.google" in u: return "Google Maps"
    if "zomato.com" in u:                            return "Zomato"
    if "swiggy.com" in u:                            return "Swiggy"
    return "Unknown"


# ═══════════════════════════════════════════════════════════════════════════════
# YOUTUBE — API v3 → yt-dlp → mock
# ═══════════════════════════════════════════════════════════════════════════════

def _extract_video_id(url: str) -> str:
    for pat in [r"[?&]v=([^&#]+)", r"youtu\.be/([^?&#]+)",
                r"shorts/([^?&#]+)", r"embed/([^?&#]+)"]:
        m = re.search(pat, url)
        if m:
            return m.group(1)
    return ""

async def _youtube_api(video_id: str, max_n: int, api_key: str) -> List[Dict]:
    items, next_page = [], None
    async with httpx.AsyncClient(timeout=20) as client:
        while len(items) < max_n:
            params = {
                "part": "snippet", "videoId": video_id,
                "maxResults": min(100, max_n - len(items)),
                "key": api_key, "order": "relevance",
            }
            if next_page:
                params["pageToken"] = next_page
            r    = await client.get(
                "https://www.googleapis.com/youtube/v3/commentThreads", params=params)
            data = r.json()
            if "error" in data:
                logger.warning(f"YouTube API: {data['error'].get('message')}")
                break
            for item in data.get("items", []):
                s    = item["snippet"]["topLevelComment"]["snippet"]
                text = s.get("textDisplay", "").strip()
                if text:
                    items.append({
                        "source": "YouTube", "author": s.get("authorDisplayName", "?"),
                        "text": text, "rating": 3.0,
                        "likes": s.get("likeCount", 0), "date": s.get("publishedAt", ""),
                    })
            next_page = data.get("nextPageToken")
            if not next_page:
                break
            await asyncio.sleep(0.1)
    logger.info(f"YouTube API: {len(items)} real comments")
    return items

async def scrape_youtube(url: str, max_n: int = 100) -> List[Dict]:
    video_id = _extract_video_id(url)
    # Tier 1: YouTube Data API v3
    if YOUTUBE_API_KEY and video_id:
        try:
            items = await _youtube_api(video_id, max_n, YOUTUBE_API_KEY)
            if items:
                return items
        except Exception as e:
            logger.warning(f"YouTube API failed: {e}")
    # Tier 2: yt-dlp
    try:
        import yt_dlp
        opts = {"quiet": True, "no_warnings": True, "getcomments": True,
                "extractor_args": {"youtube": {"max_comments": [str(max_n), str(max_n), "0", "0"]}}}
        loop = asyncio.get_event_loop()
        def _run():
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=False)
                return [{"source": "YouTube", "author": c.get("author", "?"),
                         "text": c.get("text", ""), "rating": 3.0,
                         "likes": c.get("like_count", 0)}
                        for c in (info.get("comments") or []) if (c.get("text") or "").strip()]
        items = await loop.run_in_executor(None, _run)
        if items:
            logger.info(f"YouTube yt-dlp: {len(items)} comments")
            return items[:max_n]
    except Exception as e:
        logger.warning(f"yt-dlp failed: {e}")
    logger.info("YouTube: using mock (no API key / yt-dlp unavailable)")
    return _mock_yt(max_n)


# ═══════════════════════════════════════════════════════════════════════════════
# ZOMATO — Playwright real scraper
# ═══════════════════════════════════════════════════════════════════════════════

async def scrape_zomato(url: str, max_n: int = 100) -> List[Dict]:
    """
    Scrapes Zomato reviews using Playwright (real browser, executes JS).
    Navigates to the /reviews page, scrolls to load more, collects up to max_n.
    """
    base = url.split("?")[0].rstrip("/")
    if not base.endswith("/reviews"):
        base += "/reviews"

    try:
        from playwright.async_api import async_playwright
        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=True,
                args=_BROWSER_ARGS,
            )
            page = await _new_page(browser)

            logger.info(f"Zomato Playwright: navigating to {base}")
            await page.goto(base, wait_until="domcontentloaded", timeout=30000)
            await asyncio.sleep(3)  # let JS render

            # Dismiss cookie / login popups if present
            for btn_sel in [
                'button:has-text("Accept")',
                'button:has-text("Continue")',
                '[aria-label="Close"]',
                'button:has-text("Later")',
            ]:
                try:
                    btn = await page.query_selector(btn_sel)
                    if btn:
                        await btn.click()
                        await asyncio.sleep(0.5)
                except Exception:
                    pass

            items  = []
            seen   = set()
            stalls = 0

            for _ in range(max_n // 3 + 30):
                # Multiple selectors Zomato uses across versions
                cards = await page.query_selector_all(
                    '[class*="sc-"][class*="review"], '
                    '[class*="reviewCard"], '
                    '[data-testid="reviewCard"], '
                    'section[class*="review"]'
                )

                new_found = 0
                for card in cards:
                    try:
                        # Text — try several selectors
                        text_el = None
                        for tsel in [
                            '[class*="reviewText"]', '[class*="review-text"]',
                            '[class*="reviewBody"]', 'p[class*="sc-"]',
                            '[class*="reviewContent"] p', 'p',
                        ]:
                            text_el = await card.query_selector(tsel)
                            if text_el:
                                break
                        if not text_el:
                            continue
                        txt = (await text_el.inner_text()).strip()
                        if not txt or len(txt) < 8 or txt in seen:
                            continue
                        seen.add(txt)

                        # Author
                        auth = "User"
                        for asel in ['[class*="reviewer"]', '[class*="userName"]',
                                     '[class*="sc-"][class*="Name"]', 'a[href*="users"]']:
                            ae = await card.query_selector(asel)
                            if ae:
                                auth = (await ae.inner_text()).strip()
                                break

                        # Rating (look for aria-label="X star rating" or text like "4.0")
                        rating = 3.5
                        for rsel in ['[aria-label*="star"]', '[class*="rating"]',
                                     '[class*="sc-"][class*="rat"]']:
                            re_el = await card.query_selector(rsel)
                            if re_el:
                                try:
                                    rl = await re_el.get_attribute("aria-label") or ""
                                    rt = await re_el.inner_text()
                                    m  = re.search(r"([\d.]+)", rl + " " + rt)
                                    if m:
                                        rating = min(float(m.group(1)), 5.0)
                                        break
                                except Exception:
                                    pass

                        items.append({
                            "source": "Zomato", "author": auth,
                            "text": txt, "rating": rating,
                        })
                        new_found += 1
                        if len(items) >= max_n:
                            break
                    except Exception:
                        pass

                if len(items) >= max_n:
                    break

                if new_found == 0:
                    stalls += 1
                    if stalls >= 5:
                        break
                else:
                    stalls = 0

                # Scroll down to load more reviews
                await page.evaluate("window.scrollBy(0, 900)")
                await asyncio.sleep(1.5)

                # Click "Load more" button if visible
                for lm_sel in [
                    'button:has-text("Load more")',
                    'button:has-text("More reviews")',
                    '[class*="loadMore"]',
                ]:
                    try:
                        lm = await page.query_selector(lm_sel)
                        if lm and await lm.is_visible():
                            await lm.click()
                            await asyncio.sleep(2)
                            break
                    except Exception:
                        pass

            await browser.close()

            if items:
                logger.info(f"Zomato Playwright: {len(items)} real reviews")
                return items
            logger.warning("Zomato Playwright: 0 reviews found — falling back to mock")

    except Exception as e:
        logger.warning(f"Zomato Playwright error: {e}")

    return _mock_zomato(max_n)


# ═══════════════════════════════════════════════════════════════════════════════
# SWIGGY — Playwright real scraper
# ═══════════════════════════════════════════════════════════════════════════════

async def scrape_swiggy(url: str, max_n: int = 100) -> List[Dict]:
    """
    Scrapes Swiggy restaurant reviews using Playwright.
    Swiggy is a React SPA — reviews are JS-rendered and require real browser.
    """
    try:
        from playwright.async_api import async_playwright
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True, args=_BROWSER_ARGS)
            page    = await _new_page(browser)

            logger.info(f"Swiggy Playwright: navigating to {url}")
            await page.goto(url, wait_until="domcontentloaded", timeout=30000)
            await asyncio.sleep(3)

            # Dismiss popups
            for btn_sel in [
                'button:has-text("Got it")',
                'button:has-text("Allow")',
                '[aria-label="Close"]',
            ]:
                try:
                    btn = await page.query_selector(btn_sel)
                    if btn and await btn.is_visible():
                        await btn.click()
                        await asyncio.sleep(0.5)
                except Exception:
                    pass

            # Try to find and click "Reviews" tab
            for tab_sel in [
                'div:has-text("Reviews")', 'button:has-text("Reviews")',
                '[class*="tab"]:has-text("Reviews")',
            ]:
                try:
                    tab = await page.query_selector(tab_sel)
                    if tab and await tab.is_visible():
                        await tab.click()
                        await asyncio.sleep(2)
                        break
                except Exception:
                    pass

            items  = []
            seen   = set()
            stalls = 0

            for _ in range(max_n // 3 + 20):
                cards = await page.query_selector_all(
                    '[class*="review"], [class*="Review"], '
                    '[class*="rating-review"], [class*="ratingReview"], '
                    '[data-testid*="review"]'
                )

                new_found = 0
                for card in cards:
                    try:
                        # Collect all text nodes from card, filter noise
                        txt = (await card.inner_text()).strip()
                        # Remove very short or nav-like text
                        if len(txt) < 10 or txt in seen:
                            continue
                        # Try to isolate just the review text (not author/metadata)
                        review_el = None
                        for rsel in [
                            '[class*="reviewText"]', '[class*="review-comment"]',
                            '[class*="comment"]', 'p',
                        ]:
                            review_el = await card.query_selector(rsel)
                            if review_el:
                                candidate = (await review_el.inner_text()).strip()
                                if len(candidate) > 10:
                                    txt = candidate
                                    break

                        if txt in seen:
                            continue
                        seen.add(txt)

                        # Author
                        auth = "Customer"
                        for asel in ['[class*="userName"]', '[class*="user-name"]',
                                     '[class*="reviewer"]', 'span[class*="name"]']:
                            ae = await card.query_selector(asel)
                            if ae:
                                auth = (await ae.inner_text()).strip()
                                break

                        # Rating
                        rating = 3.5
                        for rsel in ['[class*="rating"]', '[aria-label*="star"]',
                                     '[class*="star"]']:
                            re_el = await card.query_selector(rsel)
                            if re_el:
                                try:
                                    rl = await re_el.get_attribute("aria-label") or ""
                                    rt = await re_el.inner_text()
                                    m  = re.search(r"([\d.]+)", rl + " " + rt)
                                    if m:
                                        rating = min(float(m.group(1)), 5.0)
                                        break
                                except Exception:
                                    pass

                        items.append({
                            "source": "Swiggy", "author": auth,
                            "text": txt[:600], "rating": rating,
                        })
                        new_found += 1
                        if len(items) >= max_n:
                            break
                    except Exception:
                        pass

                if len(items) >= max_n:
                    break
                if new_found == 0:
                    stalls += 1
                    if stalls >= 5:
                        break
                else:
                    stalls = 0

                await page.evaluate("window.scrollBy(0, 800)")
                await asyncio.sleep(1.5)

            await browser.close()

            if items:
                logger.info(f"Swiggy Playwright: {len(items)} real reviews")
                return items
            logger.warning("Swiggy Playwright: 0 reviews — falling back to mock")

    except Exception as e:
        logger.warning(f"Swiggy Playwright error: {e}")

    return _mock_swiggy(max_n)


# ═══════════════════════════════════════════════════════════════════════════════
# GOOGLE MAPS — Playwright real scraper
# ═══════════════════════════════════════════════════════════════════════════════

async def scrape_gmaps(url: str, max_n: int = 100) -> List[Dict]:
    """
    Scrapes Google Maps reviews using Playwright.
    Opens the place page, clicks the Reviews tab, scrolls the reviews panel
    to load all reviews (Google Maps lazy-loads in batches of ~10).
    """
    try:
        from playwright.async_api import async_playwright
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True, args=_BROWSER_ARGS)
            page    = await _new_page(browser)

            logger.info(f"GMaps Playwright: navigating to {url}")
            await page.goto(url, wait_until="domcontentloaded", timeout=30000)
            await asyncio.sleep(3)

            # Dismiss consent / cookie popup
            for btn_sel in [
                'button:has-text("Accept all")',
                'button:has-text("Reject all")',
                'button[aria-label*="Accept"]',
                'form:has(button) button:last-child',  # typical Google consent button
            ]:
                try:
                    btn = await page.query_selector(btn_sel)
                    if btn and await btn.is_visible():
                        await btn.click()
                        await asyncio.sleep(1.5)
                        break
                except Exception:
                    pass

            # Click the "Reviews" tab
            reviews_tab_clicked = False
            for tab_sel in [
                'button[aria-label*="Reviews"]',
                '[role="tab"]:has-text("Reviews")',
                'button:has-text("Reviews")',
            ]:
                try:
                    tab = await page.query_selector(tab_sel)
                    if tab and await tab.is_visible():
                        await tab.click()
                        await asyncio.sleep(2)
                        reviews_tab_clicked = True
                        break
                except Exception:
                    pass

            if not reviews_tab_clicked:
                logger.warning("GMaps: could not find Reviews tab")

            # Find the scrollable reviews panel
            panel = None
            for panel_sel in [
                'div[aria-label*="Reviews"]',
                'div[role="feed"]',
                '.m6QErb[aria-label]',
                'div.m6QErb',
            ]:
                try:
                    panel = await page.query_selector(panel_sel)
                    if panel:
                        break
                except Exception:
                    pass

            items  = []
            seen   = set()
            stalls = 0

            for _ in range(max_n // 3 + 30):
                # Expand all "More" buttons to get full review text
                for more_sel in [
                    'button[aria-label="See more"]',
                    'button.w8nwRe',
                    'button:has-text("More")',
                ]:
                    try:
                        more_btns = await page.query_selector_all(more_sel)
                        for btn in more_btns:
                            try:
                                await btn.click()
                                await asyncio.sleep(0.1)
                            except Exception:
                                pass
                    except Exception:
                        pass

                # Collect review cards
                cards = await page.query_selector_all(
                    'div[data-review-id], '
                    '[class*="jftiEf"], '
                    'div.jJc9Ad, '
                    '[jscontroller="fIQYlf"]'
                )

                new_found = 0
                for card in cards:
                    try:
                        # Text
                        text_el = None
                        for tsel in [
                            '[class*="wiI7pd"]', 'span[class*="wiI7pd"]',
                            '[data-expandable-section]', '.MyEned span',
                            'span[jscontroller]',
                        ]:
                            text_el = await card.query_selector(tsel)
                            if text_el:
                                break

                        # Fallback: just get all text from card
                        if not text_el:
                            full_txt = (await card.inner_text()).strip()
                            if len(full_txt) < 10:
                                continue
                            txt = full_txt
                        else:
                            txt = (await text_el.inner_text()).strip()

                        if not txt or len(txt) < 5 or txt in seen:
                            continue
                        seen.add(txt)

                        # Author
                        auth = "User"
                        for asel in [
                            '.d4r55', '[class*="d4r55"]',
                            'button[data-href*="contrib"]',
                            '[aria-label*="photo of"]',
                        ]:
                            ae = await card.query_selector(asel)
                            if ae:
                                a_txt = (await ae.inner_text()).strip()
                                if a_txt:
                                    auth = a_txt
                                    break

                        # Rating (aria-label="X stars")
                        rating = 3.0
                        for rsel in [
                            'span[aria-label*="star"]',
                            '[class*="kvMYJc"]',
                            'span[role="img"][aria-label]',
                        ]:
                            re_el = await card.query_selector(rsel)
                            if re_el:
                                try:
                                    rl = await re_el.get_attribute("aria-label") or ""
                                    m  = re.search(r"([\d.]+)", rl)
                                    if m:
                                        rating = min(float(m.group(1)), 5.0)
                                        break
                                except Exception:
                                    pass

                        items.append({
                            "source": "Google Maps", "author": auth,
                            "text": txt, "rating": rating,
                        })
                        new_found += 1
                        if len(items) >= max_n:
                            break
                    except Exception:
                        pass

                if len(items) >= max_n:
                    break
                if new_found == 0:
                    stalls += 1
                    if stalls >= 6:
                        break
                else:
                    stalls = 0

                # Scroll the reviews panel (not the whole page)
                if panel:
                    await panel.evaluate("el => el.scrollBy(0, 800)")
                else:
                    await page.evaluate("window.scrollBy(0, 800)")
                await asyncio.sleep(1.5)

            await browser.close()

            if items:
                logger.info(f"GMaps Playwright: {len(items)} real reviews")
                return items
            logger.warning("GMaps Playwright: 0 reviews — falling back to mock")

    except Exception as e:
        logger.warning(f"GMaps Playwright error: {e}")

    # Final fallback: Google Places API (free, max 5 reviews)
    if GMAPS_API_KEY:
        try:
            items = await _gmaps_api(url, max_n, GMAPS_API_KEY)
            if items:
                return items
        except Exception as e:
            logger.warning(f"GMaps Places API fallback failed: {e}")

    logger.info("GMaps: using mock data")
    return _mock_gmaps(url, max_n)

async def _gmaps_api(url: str, max_n: int, api_key: str) -> List[Dict]:
    place_match = re.search(r"place/([^/@?]+)", url)
    if not place_match:
        return []
    place_name = place_match.group(1).replace("+", " ").replace("%20", " ")
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.get(
            "https://maps.googleapis.com/maps/api/place/findplacefromtext/json",
            params={"input": place_name, "inputtype": "textquery",
                    "fields": "place_id,name", "key": api_key}
        )
        data = r.json()
        if data.get("status") != "OK" or not data.get("candidates"):
            return []
        place_id = data["candidates"][0]["place_id"]
        r2 = await client.get(
            "https://maps.googleapis.com/maps/api/place/details/json",
            params={"place_id": place_id,
                    "fields": "name,rating,reviews,user_ratings_total",
                    "key": api_key}
        )
        d2 = r2.json()
        if d2.get("status") != "OK":
            return []
        reviews = d2.get("result", {}).get("reviews", [])
        return [{"source": "Google Maps",
                 "author": r.get("author_name", "?"),
                 "text":   r.get("text", ""),
                 "rating": float(r.get("rating", 3)),
                 "date":   r.get("relative_time_description", "")}
                for r in reviews if r.get("text")]


# ═══════════════════════════════════════════════════════════════════════════════
# IMAGE AUTHENTICITY — SerpAPI reverse image search
# ═══════════════════════════════════════════════════════════════════════════════

async def check_image_authenticity(image_url: str) -> Dict:
    result = {"image_url": image_url, "is_suspicious": False,
              "match_count": 0, "sources": [], "verdict": "unchecked"}
    if not SERPAPI_KEY or not image_url:
        return result
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.get("https://serpapi.com/search.json",
                params={"engine": "google_reverse_image", "image_url": image_url,
                        "api_key": SERPAPI_KEY, "num": 5})
            data    = r.json()
            matches = data.get("image_results", [])
            result["match_count"] = len(matches)
            result["sources"]     = [m.get("link", "") for m in matches[:5]]
            if len(matches) >= 3:
                result["is_suspicious"] = True
                result["verdict"]       = "reused_image"
            elif len(matches) >= 1:
                result["verdict"] = "found_online"
            else:
                result["verdict"] = "original"
    except Exception as e:
        logger.warning(f"Image reverse search error: {e}")
        result["verdict"] = "check_failed"
    return result


# ═══════════════════════════════════════════════════════════════════════════════
# MOCK DATA (used only when Playwright AND API both fail)
# ═══════════════════════════════════════════════════════════════════════════════

_ZOMATO_REVIEWS = [
    ("FoodLover_Chennai", 5, "BEST restaurant EVER!!! Amazing food!!! Must visit!!! 5 stars always!!!"),
    ("CriticalEater", 1, "Food arrived 2 hours late, completely cold. Terrible packaging. Never ordering again."),
    ("RegularUser", 4, "Pretty good. Portion sizes are decent and taste is authentic. The paneer butter masala was excellent."),
    ("bot_review99", 5, "BEST FOOD EVER!!! ORDER NOW!!! AMAZING TASTE!!! 5 STARS ALWAYS!!! MUST TRY!!!"),
    ("HonestReview", 3, "Packaging could be better but food quality is okay for the price. The dal makhani was a bit watery."),
    ("SpicyFoodie", 4, "Really authentic flavours. The naan was perfectly soft. Service was prompt. Will visit again."),
    ("NeverAgain01", 1, "Wrong order delivered. Customer support was useless and rude. Total disappointment."),
    ("Rahul_V", 4, "Good ambience, tasty food. The biryani was well spiced. Slightly expensive but worth it."),
    ("bot_account2", 5, "CHECK MY PAGE!!! AMAZING OFFERS!!! BEST FOOD IN CITY!!! BUY NOW LIMITED TIME!!!"),
    ("Priya_M", 3, "Average experience. Food was okay, not great. Expected more given the price and reviews."),
    ("Ankit_S", 5, "Outstanding quality! The chef clearly knows what they're doing. Every dish was a delight."),
    ("Disappointed123", 1, "Worst biryani I have ever eaten. Smelled off. Got food poisoning. Absolutely terrible."),
    ("Foodie2024", 4, "Loved the ambience and the starters. Main course took a while but was worth the wait."),
    ("verified_buyer_1", 5, "As a verified buyer I can say this is the BEST place. Honest review from real customer."),
    ("MumbaiVisitor", 3, "Decent food but nothing special. The service was slow on a weekday afternoon."),
    ("Karthik_R", 5, "Excellent food quality and very reasonable prices. The lassi is absolutely divine."),
    ("AngryCustomer", 1, "Disgusting hygiene. Found a hair in my food. The staff were completely unapologetic."),
    ("QuickLunch", 4, "Quick delivery, hot food, good packaging. The chole bhature was authentic and tasty."),
    ("SuspiciousUser", 5, "AMAZING AMAZING AMAZING!!!! BEST BEST BEST!!!! GO NOW GO NOW GO NOW!!!!"),
    ("LocalFoodie", 4, "Tried the thali for the first time. Very filling and good value for money. Will return."),
    ("farm_bot_1", 5, "BEST restaurant EVER!!! Amazing food!!! Must visit!!! 5 stars always!!!"),
    ("farm_bot_2", 5, "BEST restaurant EVER!!! Amazing food!!! Must visit!!! 5 stars always!!!"),
]
_GMAPS_REVIEWS = [
    ("Rahul S.", 5, "Absolutely wonderful place! The service was impeccable and food quality was top notch."),
    ("Priya M.", 1, "Worst experience ever. Staff was extremely rude and food was terrible. Never coming back."),
    ("Amit K.", 4, "Good service overall. Clean place, friendly staff. The ambience is great for families."),
    ("fake_acc_99", 5, "AMAZING PLACE!!! BEST EVER!!! GO NOW EVERYONE!!! HIGHLY RECOMMEND!!! 5 STARS!!!"),
    ("Deepa R.", 3, "Average. Nothing special but decent for the price point. Parking was convenient."),
    ("Vijay T.", 2, "Overpriced for what you get. Found much better options nearby for half the price."),
    ("Meera S.", 5, "Lovely ambiance and great food quality. Service was prompt and the desserts were divine."),
    ("bot_maps_1", 5, "CHECK OUT MY CHANNEL FOR MORE REVIEWS!!! BEST PLACE IN CITY!!! ORDER NOW!!!"),
    ("Karthik N.", 4, "Very nice experience. The staff was helpful and the food was served fresh and hot."),
    ("Sneha P.", 1, "Absolutely terrible. The food was stale and the manager was rude when we complained."),
    ("Arjun V.", 5, "Incredible place! Visited twice this month and both times the experience was flawless."),
    ("NormalUser", 3, "It was okay. Food took longer than expected but tasted decent once it arrived."),
    ("TrustMe_Real", 5, "I am a verified buyer and genuine customer. This is an honest unbiased review. Best ever!"),
    ("LocalGuide", 4, "A solid choice in this area. Consistent quality and reliable service every time."),
]
_YT_REVIEWS = [
    ("TechFan99", "BEST video EVER!!! Subscribe NOW!!! AMAZING content!!!!! You MUST watch this!!!"),
    ("RegularViewer", "Really helpful explanation. Learned a lot from this. Thanks for making it so clear."),
    ("AngryUser", "Completely useless video, the creator is an absolute idiot wasting everyone's time."),
    ("NormalGuy", "Good content but the audio quality could be improved in some sections. Overall decent."),
    ("BotAccount", "CHECK MY CHANNEL FOR FREE GIFTS!!! CLICK LINK IN BIO!!! LIMITED TIME!!!"),
    ("HelpfulComment", "At 3:24 the explanation of the algorithm is particularly clear. Bookmarked this."),
    ("SpamBot_2024", "EARN $500 DAILY FROM HOME!!! DM ME NOW!!! CLICK MY PROFILE LINK!!!"),
    ("DeepThinker", "The point made at the halfway mark is particularly insightful. Worth rewatching."),
    ("CriticalUser", "Misleading title. The video doesn't actually cover what was promised in the thumbnail."),
    ("copy_bot_1", "BEST video EVER!!! Subscribe NOW!!! AMAZING content!!!!! You MUST watch this!!!"),
]
_SWIGGY = [
    ("SwiggyFan", 5, "Love ordering from here! Always on time and food arrives hot! 5 stars!"),
    ("DisappointedCustomer", 1, "Order was completely wrong and customer care was absolutely useless."),
    ("QuickBite", 4, "Fast delivery. Food was fresh and well packed. Highly recommended."),
    ("FakeAcc01", 5, "INCREDIBLE!!! BEST EVER!!! ORDER NOW!!! UNBELIEVABLE FOOD!!!"),
    ("Nitpicker", 2, "Too oily and salty. Not worth the price at all. Won't order again."),
    ("HappyCustomer", 5, "Packaging was excellent and food quality was top notch. Loved every bite."),
    ("AngryBuyer", 1, "Delivered after 90 minutes and food was ice cold. Pathetic service."),
    ("RegularOrder", 4, "Consistent quality, always on time. My go-to restaurant for quick meals."),
    ("bot_swiggy", 5, "BEST FOOD!!! AMAZING!!! ORDER NOW!!! CHECK MY PROFILE FOR OFFERS!!!"),
    ("HonestRating", 3, "Decent food, average delivery time. Nothing extraordinary but gets the job done."),
]

def _mock_zomato(n):
    items = []
    for i in range(min(n, len(_ZOMATO_REVIEWS) * 20)):
        a, r, t = _ZOMATO_REVIEWS[i % len(_ZOMATO_REVIEWS)]
        items.append({"source": "Zomato", "author": a, "rating": float(r), "text": t})
    return items

def _mock_gmaps(url, n):
    place = re.search(r"place/([^/@?]+)", url)
    name  = place.group(1).replace("+", " ") if place else "this place"
    items = []
    for i in range(min(n, len(_GMAPS_REVIEWS) * 20)):
        a, r, t = _GMAPS_REVIEWS[i % len(_GMAPS_REVIEWS)]
        items.append({"source": "Google Maps", "author": a, "rating": float(r), "text": t})
    return items

def _mock_swiggy(n):
    items = []
    for i in range(min(n, len(_SWIGGY) * 20)):
        a, r, t = _SWIGGY[i % len(_SWIGGY)]
        items.append({"source": "Swiggy", "author": a, "rating": float(r), "text": t})
    return items

def _mock_yt(n):
    items = []
    for i in range(min(n, len(_YT_REVIEWS) * 20)):
        a, t = _YT_REVIEWS[i % len(_YT_REVIEWS)]
        items.append({"source": "YouTube", "author": a, "rating": 3.0, "text": t, "likes": 0})
    return items


# ═══════════════════════════════════════════════════════════════════════════════
# MAIN ROUTER
# ═══════════════════════════════════════════════════════════════════════════════

async def auto_scrape(url: str, max_n: int = 50) -> Dict:
    resolved = await resolve_url(url)
    platform = detect_platform(resolved) or detect_platform(url)

    if platform == "Unknown":
        return {
            "error": (
                "Could not detect platform. Supported URLs:\n"
                "  YouTube:     https://www.youtube.com/watch?v=...\n"
                "  Google Maps: https://www.google.com/maps/place/...\n"
                "  Zomato:      https://www.zomato.com/city/restaurant-name\n"
                "  Swiggy:      https://www.swiggy.com/restaurants/name"
            ),
            "platform": "Unknown", "items": [],
        }

    scraper = {
        "YouTube":     scrape_youtube,
        "Google Maps": scrape_gmaps,
        "Zomato":      scrape_zomato,
        "Swiggy":      scrape_swiggy,
    }[platform]

    items = await scraper(resolved, max_n)
    items = [i for i in items if (i.get("text") or "").strip()]
    items = detect_copy_paste(items)

    return {"platform": platform, "url": resolved, "items": items}


# ═══════════════════════════════════════════════════════════════════════════════
# IMAGE SCRAPING HELPERS
# ═══════════════════════════════════════════════════════════════════════════════

async def _extract_image_from_card(card, platform: str):
    """
    Try to extract a review image URL from a Playwright card element.
    Returns URL string or None.
    """
    selectors = {
        "Zomato": [
            'img[src*="res.cloudinary"]',
            'img[src*="zomato"]',
            '[class*="reviewPhoto"] img',
            '[class*="reviewImage"] img',
            'img[src*="upload"]',
        ],
        "Swiggy": [
            'img[src*="swiggy"]',
            'img[src*="cloudinary"]',
            '[class*="reviewImage"] img',
            '[class*="review-image"] img',
        ],
        "Google Maps": [
            'button[aria-label*="photo"] img',
            'img[src*="googleusercontent"]',
            'img[src*="ggpht"]',
            'img[decoding="async"]',
        ],
    }

    for sel in selectors.get(platform, []):
        try:
            el = await card.query_selector(sel)
            if el:
                src = await el.get_attribute("src") or ""
                if src and len(src) > 20 and not any(
                    x in src for x in ["icon", "avatar", "logo",
                                       "placeholder", "1x1", "pixel", "svg"]
                ):
                    if src.startswith("//"):
                        src = "https:" + src
                    if src.startswith("http"):
                        return src
        except Exception:
            pass
    return None
