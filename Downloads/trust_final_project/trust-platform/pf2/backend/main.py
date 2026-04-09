"""
backend/main.py — Trust Integrity Platform v3
Run: uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
Docs: http://localhost:8000/docs
"""
from fastapi import FastAPI, HTTPException, UploadFile, File, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from typing import Optional
from loguru import logger

from backend.models.schemas import *
from backend.db.mongo import connect_db, disconnect_db
from backend.services.model_registry import ModelRegistry
from backend.services.analysis_service import AnalysisService
import backend.services.auth_service      as auth
import backend.services.workspace_service as ws
from backend.services.scraper_service import auto_scrape


@asynccontextmanager
async def lifespan(app: FastAPI):
    await connect_db()
    ModelRegistry.load_all()
    yield
    await disconnect_db()

app = FastAPI(
    title="🛡️ Trust Integrity Platform v3",
    version="3.0.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"],
)


# ── Auth helpers ──────────────────────────────────────────────────────────────
async def cur_user(authorization: Optional[str] = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Not authenticated")
    u = await auth.get_user(authorization.split(" ")[1])
    if not u: raise HTTPException(401, "Invalid or expired token")
    return u

async def opt_user(authorization: Optional[str] = Header(None)):
    if not authorization or not authorization.startswith("Bearer "): return None
    return await auth.get_user(authorization.split(" ")[1])


# ── Health ────────────────────────────────────────────────────────────────────
@app.get("/health")
async def health():
    return {"status": "ok", "version": "3.0.0", "db": "MongoDB", "models": 3}


# ── Auth ──────────────────────────────────────────────────────────────────────
@app.post("/api/auth/register")
async def register(d: RegisterRequest):
    return await auth.register(d.email, d.password, d.name)

@app.post("/api/auth/login")
async def login(d: LoginRequest):
    r = await auth.login(d.email, d.password)
    if not r["success"]: raise HTTPException(401, r["error"])
    return r

@app.post("/api/auth/otp/send")
async def send_otp(d: OTPRequest):
    return await auth.send_otp(d.email)

@app.post("/api/auth/otp/verify")
async def verify_otp(d: OTPVerifyRequest):
    return await auth.verify_otp(d.email, d.otp)

@app.post("/api/auth/reset-password")
async def reset_pw(d: ResetPasswordRequest):
    return await auth.reset_password(d.email, d.new_password)

@app.get("/api/auth/me")
async def me(u=Depends(cur_user)):
    return {"name": u["name"], "email": u["email"]}


# ── Workspaces ────────────────────────────────────────────────────────────────
@app.get("/api/workspaces")
async def list_workspaces(u=Depends(cur_user)):
    return await ws.list_ws(u["email"])

@app.post("/api/workspaces")
async def create_workspace(d: WorkspaceCreate, u=Depends(cur_user)):
    return await ws.create(u["email"], d.name, d.description)

@app.delete("/api/workspaces/{ws_id}")
async def del_workspace(ws_id: str, u=Depends(cur_user)):
    return await ws.delete(u["email"], ws_id)

@app.get("/api/workspaces/{ws_id}/results")
async def ws_results(ws_id: str, u=Depends(cur_user)):
    return await ws.get_results(u["email"], ws_id)


# ── Analysis ──────────────────────────────────────────────────────────────────
@app.post("/api/analyze", response_model=FullAnalysisResponse)
async def analyze(data: ReviewInput,
                  workspace_id: Optional[str] = None,
                  u=Depends(opt_user)):
    result = await AnalysisService.analyze(data)
    if u and workspace_id:
        await ws.save_result(u["email"], workspace_id, result.model_dump(mode="json"))
    return result


# ── Image Analysis (3 checks: AI-generated + pHash duplicate + EXIF) ─────────
@app.post("/api/analyze/image")
async def img_upload(file: UploadFile = File(...)):
    """
    Upload an image file for full analysis:
      1. AI-generated detection (ViT model)
      2. Duplicate detection (perceptual hash)
      3. EXIF metadata check (edited/stock/AI signals)
    """
    import hashlib
    from ml.ai_image.model import full_image_analysis

    if file.content_type not in ["image/jpeg", "image/png",
                                  "image/webp", "image/jpg"]:
        raise HTTPException(400, "JPEG / PNG / WEBP only")

    data        = await file.read()
    image_id    = hashlib.md5(data).hexdigest()
    ai_detector = ModelRegistry.get("image")

    return full_image_analysis(
        image_bytes = data,
        image_id    = image_id,
        source      = file.filename or "upload",
        ai_detector = ai_detector,
    )


@app.post("/api/analyze/image-url")
async def img_from_url(payload: dict):
    """
    Analyse a review image from a URL.
    Used automatically for scraped review images.
    Body: { "url": "https://...", "source": "Zomato" }
    """
    import hashlib
    from ml.ai_image.model import full_image_analysis_url

    url    = payload.get("url", "")
    source = payload.get("source", "scraped")
    if not url:
        raise HTTPException(400, "url is required")

    image_id = hashlib.md5(url.encode()).hexdigest()
    return await full_image_analysis_url(
        url         = url,
        image_id    = image_id,
        source      = source,
        ai_detector = ModelRegistry.get("image"),
    )


# ── Scraper (batched — supports 500+ items) ───────────────────────────────────
@app.post("/api/scrape", response_model=ScrapeResponse)
async def scrape(data: ScrapeRequest, u=Depends(opt_user)):
    scraped = await auto_scrape(data.url, data.max_items)
    if "error" in scraped:
        raise HTTPException(400, scraped["error"])

    raw_items = [i for i in scraped["items"] if (i.get("text") or "").strip()]
    logger.info(f"Scrape: {len(raw_items)} items from {scraped['platform']} — starting batch analysis")

    analyses = await AnalysisService.analyze_batch(raw_items, source=scraped["platform"])

    items   = []
    summary = {
        "total": 0, "fake": 0, "abusive": 0, "clean": 0,
        "copy_paste": 0,
        "avg_trust": 0.0, "platform": scraped["platform"],
        "bot_signals": {},
    }

    for raw, result in zip(raw_items, analyses):
        items.append(ScrapeItem(
            source    = raw.get("source", ""),
            author    = raw.get("author", ""),
            text      = raw["text"],
            rating    = raw.get("rating"),
            image_url = raw.get("image_url"),
            copy_paste= bool(raw.get("copy_paste", False)),
            dup_count = int(raw.get("dup_count", 1)),
            analysis  = result,
        ))
        summary["total"]     += 1
        summary["avg_trust"] += result.trust.score
        if bool(raw.get("copy_paste", False)):  summary["copy_paste"] += 1
        if result.fake_review.is_fake:          summary["fake"]       += 1
        if result.abuse.is_abusive:             summary["abusive"]    += 1
        if not result.fake_review.is_fake and not result.abuse.is_abusive:
            summary["clean"] += 1

        mu = result.fake_review.model_used
        if "rules[" in mu:
            sigs = mu[mu.index("[")+1:mu.index("]")]
            for s in sigs.split(","):
                if s and s != "none":
                    summary["bot_signals"][s] = summary["bot_signals"].get(s, 0) + 1

        if u and data.workspace_id:
            await ws.save_result(u["email"], data.workspace_id,
                                 result.model_dump(mode="json"))

    if summary["total"]:
        summary["avg_trust"] = round(summary["avg_trust"] / summary["total"], 1)

    logger.info(
        f"Scrape complete: {summary['total']} analyzed — "
        f"fake={summary['fake']} abuse={summary['abusive']} clean={summary['clean']}"
    )
    return ScrapeResponse(
        platform=scraped["platform"], url=data.url,
        total=len(items), items=items, summary=summary,
    )


# ── Moderation ────────────────────────────────────────────────────────────────
@app.get("/api/moderation/queue")
async def queue(status: Optional[str] = None):
    items = AnalysisService.get_all()
    return [i for i in items if i.status == status] if status else items

@app.post("/api/moderation/action")
async def action(a: ModerationAction):
    r = AnalysisService.update_status(a.review_id, a.action)
    if not r: raise HTTPException(404, "Review not found")
    return {"success": True}


# ── Stats ─────────────────────────────────────────────────────────────────────
@app.get("/api/stats")
async def stats(u=Depends(cur_user)):
    s = AnalysisService.get_stats()
    s["saved_results"] = len(await ws.get_all_results(u["email"]))
    return s


# ── Rating ────────────────────────────────────────────────────────────────────
@app.post("/api/rating")
async def rate(d: RatingSubmit, u=Depends(cur_user)):
    return await auth.save_rating(u["email"], d.rating, d.comment)


# ═══════════════════════════════════════════════════════════════════════════════
# YOUTUBE OAUTH AUTO-MODERATION
# ═══════════════════════════════════════════════════════════════════════════════
from fastapi.responses import RedirectResponse
import backend.services.youtube_moderation as yt_mod

@app.get("/api/youtube/status")
async def youtube_status(u=Depends(cur_user)):
    """Check if user has connected their YouTube channel."""
    return await yt_mod.get_connection_status(u["email"])


@app.get("/api/youtube/connect")
async def youtube_connect(u=Depends(cur_user)):
    """
    Step 1: Get the Google OAuth URL.
    Frontend opens this URL in a popup/redirect.
    User logs in with Google → approves permissions.
    """
    try:
        url = yt_mod.get_oauth_url(u["email"])
        return {"oauth_url": url}
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/youtube/oauth/callback")
async def youtube_callback(code: str, state: str):
    """
    Step 2: Google redirects here after user approves.
    Exchanges code for tokens and saves them.
    Redirects user back to the dashboard.
    """
    try:
        await yt_mod.exchange_code_for_tokens(code, state)
        # Redirect to frontend dashboard with success message
        return RedirectResponse(
            url="http://localhost:3000?youtube=connected",
            status_code=302,
        )
    except Exception as e:
        return RedirectResponse(
            url=f"http://localhost:3000?youtube=error&msg={str(e)}",
            status_code=302,
        )


@app.post("/api/youtube/disconnect")
async def youtube_disconnect(u=Depends(cur_user)):
    """Disconnect YouTube account."""
    return await yt_mod.disconnect_youtube(u["email"])


@app.post("/api/youtube/moderate")
async def youtube_moderate(payload: dict, u=Depends(cur_user)):
    """
    Auto-moderate comments on a YouTube video.

    Body:
    {
      "video_url": "https://youtube.com/watch?v=...",
      "action": "mark_spam",   // "mark_spam" | "delete" | "report_only"
      "abuse_threshold": 0.7,
      "fake_threshold": 0.6
    }
    """
    import re
    video_url = payload.get("video_url", "")

    # Extract video ID from URL
    patterns = [
        r"[?&]v=([^&#]+)",
        r"youtu\.be/([^?&#]+)",
        r"shorts/([^?&#]+)",
    ]
    video_id = None
    for pat in patterns:
        m = re.search(pat, video_url)
        if m:
            video_id = m.group(1)
            break

    if not video_id:
        raise HTTPException(400, "Could not extract video ID from URL")

    return await yt_mod.auto_moderate_video(
        video_id        = video_id,
        user_email      = u["email"],
        action          = payload.get("action", "mark_spam"),
        abuse_threshold = float(payload.get("abuse_threshold", 0.7)),
        fake_threshold  = float(payload.get("fake_threshold", 0.6)),
    )


@app.get("/api/youtube/history")
async def youtube_history(u=Depends(cur_user)):
    """Get past moderation sessions for this user."""
    return await yt_mod.get_moderation_history(u["email"])


# ── Extension API — serves flagged reviews to Chrome extension ────────────────
@app.post("/api/extension/flagged")
async def extension_flagged(payload: dict, u=Depends(cur_user)):
    """
    Called by Chrome extension to get flagged reviews for a URL.
    Returns list of flagged reviews stored from previous scrape sessions.
    """
    url = payload.get("url", "")
    if not url:
        return {"flagged": []}

    # Look up recent scrape results for this URL from MongoDB
    db = get_db()
    from urllib.parse import urlparse
    parsed = urlparse(url)
    base_url = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"

    # Find the most recent scrape result matching this URL
    doc = await db["scrape_cache"].find_one(
        {"owner": u["email"], "url": {"$regex": base_url[:50]}},
        sort=[("timestamp", -1)],
    )

    if not doc:
        return {"flagged": [], "message": "No analysis found. Analyze first from the extension."}

    flagged = [
        {
            "text":        item.get("text", ""),
            "reason":      _build_flag_reason(item),
            "trust_score": item.get("analysis", {}).get("trust", {}).get("score"),
        }
        for item in doc.get("items", [])
        if _is_flagged(item)
    ]

    return {"flagged": flagged, "total": doc.get("total", 0)}


def _is_flagged(item: dict) -> bool:
    analysis = item.get("analysis") or {}
    return (
        (analysis.get("fake_review") or {}).get("is_fake", False) or
        (analysis.get("abuse") or {}).get("is_abusive", False) or
        item.get("copy_paste", False)
    )

def _build_flag_reason(item: dict) -> str:
    parts    = []
    analysis = item.get("analysis") or {}
    if (analysis.get("fake_review") or {}).get("is_fake"):
        parts.append("Fake/Spam")
    if (analysis.get("abuse") or {}).get("is_abusive"):
        parts.append("Abusive")
    if item.get("copy_paste"):
        parts.append("Copy-Paste Bot")
    return " + ".join(parts) or "Suspicious"


# ── YouTube OAuth + Auto-Moderation ──────────────────────────────────────────
from backend.services.youtube_moderation import (
    get_oauth_url, exchange_code_for_tokens, save_youtube_tokens,
    get_youtube_tokens, disconnect_youtube, auto_moderate_video,
    get_google_user_email,
)
from fastapi.responses import RedirectResponse, HTMLResponse


@app.get("/api/youtube/oauth/start")
async def yt_oauth_start(u=Depends(cur_user)):
    """Step 1 — Redirect user to Google consent screen."""
    if not settings.YOUTUBE_CLIENT_ID:
        raise HTTPException(400,
            "YouTube OAuth not configured. Add YOUTUBE_CLIENT_ID and "
            "YOUTUBE_CLIENT_SECRET to your .env file.")
    url = get_oauth_url(state=u["email"])
    return {"oauth_url": url}


@app.get("/api/youtube/oauth/callback")
async def yt_oauth_callback(code: str = "", state: str = "",
                             error: str = ""):
    """
    Step 2 — Google redirects here after user grants permission.
    Exchanges code for tokens and saves them.
    Returns a simple HTML page that closes itself.
    """
    if error:
        return HTMLResponse(f"""
        <html><body>
        <h3>❌ Authorization failed: {error}</h3>
        <p>You can close this window.</p>
        <script>window.close();</script>
        </body></html>
        """)

    if not code:
        raise HTTPException(400, "No code received from Google")

    # Exchange code for tokens
    tokens = await exchange_code_for_tokens(code)
    if "error" in tokens:
        return HTMLResponse(f"""
        <html><body>
        <h3>❌ Token exchange failed: {tokens.get('error_description','')}</h3>
        <script>window.close();</script>
        </body></html>
        """)

    # Get user email from Google
    user_email = state  # passed via state parameter
    if not user_email:
        user_email = await get_google_user_email(tokens.get("access_token",""))

    await save_youtube_tokens(user_email, tokens)

    return HTMLResponse("""
    <html>
    <head><style>
      body { font-family: Arial; display:flex; align-items:center;
             justify-content:center; height:100vh; margin:0;
             background:#f0fdf4; }
      .box { text-align:center; padding:40px; background:white;
             border-radius:12px; box-shadow:0 4px 20px rgba(0,0,0,0.1); }
      h2 { color:#16a34a; }
    </style></head>
    <body>
      <div class="box">
        <h2>✅ YouTube Connected!</h2>
        <p>Your channel is now connected.</p>
        <p>Auto-moderation is active.</p>
        <p>You can close this window.</p>
        <script>
          setTimeout(() => window.close(), 2000);
          window.opener && window.opener.postMessage('youtube_connected', '*');
        </script>
      </div>
    </body>
    </html>
    """)


@app.get("/api/youtube/status")
async def yt_status(u=Depends(cur_user)):
    """Check if user has YouTube connected."""
    tokens = await get_youtube_tokens(u["email"])
    return {
        "connected": bool(tokens and tokens.get("connected")),
        "email":     u["email"],
    }


@app.post("/api/youtube/disconnect")
async def yt_disconnect(u=Depends(cur_user)):
    """Disconnect YouTube account and revoke tokens."""
    await disconnect_youtube(u["email"])
    return {"success": True, "message": "YouTube account disconnected"}


@app.post("/api/youtube/moderate/{video_id}")
async def yt_moderate(video_id: str,
                       dry_run: bool = False,
                       toxicity_threshold: float = 0.75,
                       fake_threshold: float = 0.70,
                       u=Depends(cur_user)):
    """
    Auto-moderate comments on a YouTube video.
    - dry_run=true  → preview only, no actual moderation
    - dry_run=false → actually hide/mark spam flagged comments
    """
    result = await auto_moderate_video(
        video_id            = video_id,
        user_email          = u["email"],
        toxicity_threshold  = toxicity_threshold,
        fake_threshold      = fake_threshold,
        dry_run             = dry_run,
    )
    if not result.get("success", True) and "error" in result:
        raise HTTPException(400, result["error"])
    return result


@app.post("/api/youtube/moderate-url")
async def yt_moderate_url(payload: dict, u=Depends(cur_user)):
    """
    Convenience endpoint — accepts full YouTube URL instead of video ID.
    Body: { "url": "https://youtube.com/watch?v=...", "dry_run": false }
    """
    import re
    url     = payload.get("url", "")
    dry_run = payload.get("dry_run", False)

    # Extract video ID
    m = re.search(r"(?:v=|youtu\.be/|shorts/)([a-zA-Z0-9_-]{11})", url)
    if not m:
        raise HTTPException(400, "Could not extract video ID from URL")

    video_id = m.group(1)
    result   = await auto_moderate_video(
        video_id   = video_id,
        user_email = u["email"],
        dry_run    = dry_run,
    )
    if not result.get("success", True) and "error" in result:
        raise HTTPException(400, result["error"])
    return result
