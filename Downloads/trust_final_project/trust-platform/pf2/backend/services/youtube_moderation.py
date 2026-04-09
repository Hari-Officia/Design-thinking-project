"""
backend/services/youtube_moderation.py

YouTube OAuth2 auto-moderation.
Allows channel owners to:
  1. Connect their YouTube account (one-time OAuth login)
  2. System auto-hides/marks-spam abusive/fake comments

OAuth flow:
  GET  /api/youtube/oauth/start        → redirects to Google consent screen
  GET  /api/youtube/oauth/callback     → exchanges code for tokens, saves to DB
  POST /api/youtube/moderate/{video_id} → analyze + auto-moderate comments
  GET  /api/youtube/status             → check if connected
  POST /api/youtube/disconnect         → remove stored tokens
"""
import httpx, asyncio
from loguru    import logger
from datetime  import datetime, timedelta
from typing    import Optional

from backend.db.mongo      import get_db
from backend.config.settings import settings

# ── Google OAuth URLs ─────────────────────────────────────────────────────────
GOOGLE_AUTH_URL  = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_REVOKE    = "https://oauth2.googleapis.com/revoke"

# ── YouTube API URLs ──────────────────────────────────────────────────────────
YT_COMMENTS_URL  = "https://www.googleapis.com/youtube/v3/commentThreads"
YT_COMMENT_URL   = "https://www.googleapis.com/youtube/v3/comments"
YT_MODERATE_URL  = "https://www.googleapis.com/youtube/v3/comments/setModerationStatus"

# Scopes needed
SCOPES = [
    "https://www.googleapis.com/auth/youtube.force-ssl",  # moderate comments
    "https://www.googleapis.com/auth/userinfo.email",     # get user email
]


# ─────────────────────────────────────────────────────────────────────────────
# OAUTH FLOW
# ─────────────────────────────────────────────────────────────────────────────

def get_oauth_url(state: str = "") -> str:
    """
    Build Google OAuth consent URL.
    User is redirected here to grant YouTube moderation access.
    """
    import urllib.parse
    params = {
        "client_id":     settings.YOUTUBE_CLIENT_ID,
        "redirect_uri":  settings.YOUTUBE_REDIRECT_URI,
        "response_type": "code",
        "scope":         " ".join(SCOPES),
        "access_type":   "offline",   # get refresh_token
        "prompt":        "consent",   # always show consent (ensures refresh_token)
        "state":         state,
    }
    return f"{GOOGLE_AUTH_URL}?{urllib.parse.urlencode(params)}"


async def exchange_code_for_tokens(code: str) -> dict:
    """Exchange OAuth code for access + refresh tokens."""
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.post(GOOGLE_TOKEN_URL, data={
            "code":          code,
            "client_id":     settings.YOUTUBE_CLIENT_ID,
            "client_secret": settings.YOUTUBE_CLIENT_SECRET,
            "redirect_uri":  settings.YOUTUBE_REDIRECT_URI,
            "grant_type":    "authorization_code",
        })
        return r.json()


async def refresh_access_token(refresh_token: str) -> Optional[str]:
    """Use refresh token to get a new access token."""
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.post(GOOGLE_TOKEN_URL, data={
                "refresh_token": refresh_token,
                "client_id":     settings.YOUTUBE_CLIENT_ID,
                "client_secret": settings.YOUTUBE_CLIENT_SECRET,
                "grant_type":    "refresh_token",
            })
            data = r.json()
            return data.get("access_token")
    except Exception as e:
        logger.error(f"Token refresh failed: {e}")
        return None


async def get_google_user_email(access_token: str) -> Optional[str]:
    """Get the email of the authenticated Google user."""
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.get(
                "https://www.googleapis.com/oauth2/v2/userinfo",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            return r.json().get("email")
    except Exception:
        return None


# ─────────────────────────────────────────────────────────────────────────────
# TOKEN STORAGE (MongoDB)
# ─────────────────────────────────────────────────────────────────────────────

async def save_youtube_tokens(user_email: str, tokens: dict):
    """Store YouTube OAuth tokens for a user."""
    db = get_db()
    await db.youtube_tokens.update_one(
        {"user_email": user_email},
        {"$set": {
            "user_email":    user_email,
            "access_token":  tokens.get("access_token"),
            "refresh_token": tokens.get("refresh_token"),
            "expires_in":    tokens.get("expires_in", 3600),
            "saved_at":      datetime.utcnow(),
            "connected":     True,
        }},
        upsert=True,
    )
    logger.success(f"YouTube tokens saved for {user_email}")


async def get_youtube_tokens(user_email: str) -> Optional[dict]:
    """Get stored tokens for a user."""
    db = get_db()
    return await db.youtube_tokens.find_one({"user_email": user_email})


async def get_valid_access_token(user_email: str) -> Optional[str]:
    """
    Get a valid access token — refreshes automatically if expired.
    """
    tokens = await get_youtube_tokens(user_email)
    if not tokens:
        return None

    # Check if token is still valid (saved within last 50 minutes)
    saved_at   = tokens.get("saved_at", datetime.utcnow())
    expires_in = tokens.get("expires_in", 3600)
    age        = (datetime.utcnow() - saved_at).total_seconds()

    if age < (expires_in - 300):   # 5 min buffer
        return tokens.get("access_token")

    # Refresh
    refresh_token = tokens.get("refresh_token")
    if not refresh_token:
        return None

    new_token = await refresh_access_token(refresh_token)
    if new_token:
        db = get_db()
        await db.youtube_tokens.update_one(
            {"user_email": user_email},
            {"$set": {"access_token": new_token, "saved_at": datetime.utcnow()}},
        )
    return new_token


async def disconnect_youtube(user_email: str):
    """Remove stored tokens (disconnect YouTube account)."""
    db = get_db()
    tokens = await get_youtube_tokens(user_email)
    if tokens and tokens.get("access_token"):
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                await client.post(GOOGLE_REVOKE,
                    params={"token": tokens["access_token"]})
        except Exception:
            pass
    await db.youtube_tokens.delete_one({"user_email": user_email})
    logger.info(f"YouTube disconnected for {user_email}")


# ─────────────────────────────────────────────────────────────────────────────
# FETCH COMMENTS
# ─────────────────────────────────────────────────────────────────────────────

async def fetch_comments(video_id: str, access_token: str,
                          max_results: int = 200) -> list[dict]:
    """Fetch comments from a YouTube video using OAuth token."""
    comments   = []
    next_page  = None
    api_key    = settings.YOUTUBE_API_KEY  # fallback for reading

    async with httpx.AsyncClient(timeout=20) as client:
        while len(comments) < max_results:
            params = {
                "part":       "snippet",
                "videoId":    video_id,
                "maxResults": min(100, max_results - len(comments)),
                "order":      "relevance",
            }
            if next_page:
                params["pageToken"] = next_page

            # Use OAuth token for moderation-capable requests
            headers = {"Authorization": f"Bearer {access_token}"}
            r    = await client.get(YT_COMMENTS_URL, params=params,
                                    headers=headers)
            data = r.json()

            if "error" in data:
                logger.warning(f"YouTube API error: {data['error'].get('message')}")
                break

            for item in data.get("items", []):
                s = item["snippet"]["topLevelComment"]["snippet"]
                comments.append({
                    "comment_id": item["snippet"]["topLevelComment"]["id"],
                    "author":     s.get("authorDisplayName", "?"),
                    "text":       s.get("textDisplay", "").strip(),
                    "likes":      s.get("likeCount", 0),
                    "date":       s.get("publishedAt", ""),
                    "moderation": s.get("moderationStatus", "published"),
                })

            next_page = data.get("nextPageToken")
            if not next_page:
                break

    return comments


# ─────────────────────────────────────────────────────────────────────────────
# AUTO-MODERATION
# ─────────────────────────────────────────────────────────────────────────────

async def moderate_comment(comment_id: str, action: str,
                            access_token: str) -> bool:
    """
    Moderate a single comment via YouTube API.
    action: "heldForReview" | "rejected" (spam/removed) | "published"
    """
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.post(
                YT_MODERATE_URL,
                params={
                    "id":               comment_id,
                    "moderationStatus": action,
                    "banAuthor":        "false",
                },
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if r.status_code in (200, 204):
                return True
            logger.warning(f"Moderation failed {comment_id}: {r.text[:200]}")
            return False
    except Exception as e:
        logger.error(f"Moderation error: {e}")
        return False


async def auto_moderate_video(video_id: str, user_email: str,
                               toxicity_threshold: float = 0.75,
                               fake_threshold:     float = 0.70,
                               dry_run: bool = False) -> dict:
    """
    Full pipeline:
      1. Get valid OAuth token
      2. Fetch all comments
      3. Run AI analysis on each
      4. Auto-moderate flagged comments

    dry_run=True → analyze but don't actually moderate (preview mode)
    """
    from backend.services.analysis_service import AnalysisService
    from backend.models.schemas import ReviewInput

    # Get token
    access_token = await get_valid_access_token(user_email)
    if not access_token:
        return {
            "success": False,
            "error":   "YouTube not connected. Please connect your account first.",
        }

    # Fetch comments
    logger.info(f"Fetching comments for video {video_id}...")
    comments = await fetch_comments(video_id, access_token)
    logger.info(f"Fetched {len(comments)} comments")

    results = {
        "video_id":      video_id,
        "total":         len(comments),
        "analyzed":      0,
        "flagged":       0,
        "moderated":     0,
        "dry_run":       dry_run,
        "actions":       [],
        "errors":        [],
    }

    if not comments:
        results["error"] = "No comments found or video has comments disabled"
        return results

    # Analyze each comment
    raw_items = [{"text": c["text"], "source": "YouTube",
                  "author": c["author"], "rating": 3.0}
                 for c in comments if c["text"]]

    analyses = await AnalysisService.analyze_batch(
        raw_items, source="YouTube"
    )

    for comment, analysis in zip(comments, analyses):
        results["analyzed"] += 1
        text        = comment["text"]
        comment_id  = comment["comment_id"]

        is_abusive  = analysis.abuse.is_abusive
        is_fake     = analysis.fake_review.is_fake
        abuse_score = analysis.abuse.toxicity_score
        fake_conf   = analysis.fake_review.confidence

        action      = None
        reason      = []

        # Determine action
        if is_abusive and abuse_score >= toxicity_threshold:
            action = "rejected"   # mark as spam / remove
            reason.append(f"abusive (toxicity={abuse_score:.2f})")

        elif is_fake and fake_conf >= fake_threshold:
            action = "heldForReview"   # hold for manual review
            reason.append(f"fake/spam (confidence={fake_conf:.2f})")

        if action:
            results["flagged"] += 1
            action_record = {
                "comment_id": comment_id,
                "author":     comment["author"],
                "text":       text[:120],
                "action":     action,
                "reason":     ", ".join(reason),
                "trust_score": analysis.trust.score,
                "moderated":  False,
            }

            if not dry_run:
                success = await moderate_comment(comment_id, action, access_token)
                action_record["moderated"] = success
                if success:
                    results["moderated"] += 1
                    logger.info(f"Moderated [{action}]: {text[:60]}...")
                else:
                    results["errors"].append(f"Failed to moderate: {comment_id}")
            else:
                action_record["moderated"] = "dry_run"

            results["actions"].append(action_record)

        # Rate limit: 1 moderation per 100ms to avoid quota issues
        if action and not dry_run:
            await asyncio.sleep(0.1)

    logger.success(
        f"Video {video_id}: {results['analyzed']} analyzed, "
        f"{results['flagged']} flagged, {results['moderated']} moderated"
    )
    return results
