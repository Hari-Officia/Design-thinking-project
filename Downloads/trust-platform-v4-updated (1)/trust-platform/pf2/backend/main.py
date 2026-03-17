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

@app.post("/api/analyze/image", response_model=AIImageResult)
async def img_upload(file: UploadFile = File(...)):
    if file.content_type not in ["image/jpeg", "image/png", "image/webp"]:
        raise HTTPException(400, "JPEG / PNG / WEBP only")
    return ModelRegistry.get("image").predict_bytes(await file.read())


# ── Scraper (batched — supports 500+ items) ───────────────────────────────────
@app.post("/api/scrape", response_model=ScrapeResponse)
async def scrape(data: ScrapeRequest, u=Depends(opt_user)):
    scraped = await auto_scrape(data.url, data.max_items)
    if "error" in scraped:
        raise HTTPException(400, scraped["error"])

    raw_items = [i for i in scraped["items"] if (i.get("text") or "").strip()]
    logger.info(f"Scrape: {len(raw_items)} items from {scraped['platform']} — starting batch analysis")

    # ── Batch analyze all items ───────────────────────────────────────────────
    analyses = await AnalysisService.analyze_batch(raw_items, source=scraped["platform"])

    items   = []
    summary = {
        "total": 0, "fake": 0, "abusive": 0, "clean": 0,
        "copy_paste": 0,
        "avg_trust": 0.0, "platform": scraped["platform"],
        "bot_signals": {},   # aggregate signal counts
    }

    for raw, result in zip(raw_items, analyses):
        items.append(ScrapeItem(
            source=raw.get("source", ""),
            author=raw.get("author", ""),
            text=raw["text"],
            rating=raw.get("rating"),
            image_url=raw.get("image_url"),
            copy_paste=bool(raw.get("copy_paste", False)),
            dup_count=int(raw.get("dup_count", 1)),
            analysis=result,
        ))
        summary["total"]     += 1
        summary["avg_trust"] += result.trust.score
        if bool(raw.get("copy_paste", False)):  summary["copy_paste"] += 1
        if result.fake_review.is_fake:          summary["fake"]       += 1
        if result.abuse.is_abusive:             summary["abusive"]    += 1
        if not result.fake_review.is_fake and not result.abuse.is_abusive:
            summary["clean"] += 1

        # Tally bot signals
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
