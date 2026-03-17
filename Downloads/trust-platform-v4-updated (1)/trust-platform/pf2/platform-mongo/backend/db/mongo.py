"""
backend/db/mongo.py
Async MongoDB client via Motor.

Collections:
  users       — registered accounts
  otps        — temporary OTP codes (TTL auto-delete)
  workspaces  — user workspaces / product trackers
  results     — saved analysis results (persisted per workspace)
  ratings     — user accuracy ratings
"""
from motor.motor_asyncio import AsyncIOMotorClient
from backend.config.settings import settings
from loguru import logger
from datetime import datetime, timezone

_client = None
_db     = None


async def connect_db():
    global _client, _db
    logger.info(f"🔌 Connecting to MongoDB: {settings.MONGODB_URL}")
    _client = AsyncIOMotorClient(settings.MONGODB_URL, serverSelectionTimeoutMS=5000)
    _db     = _client[settings.MONGODB_DB]

    # ── Indexes ──────────────────────────────────────────────────
    await _db.users.create_index("email", unique=True)
    await _db.otps.create_index("email",  unique=True)
    # TTL index: MongoDB auto-deletes OTP docs when `expires_at` passes
    await _db.otps.create_index("expires_at", expireAfterSeconds=0)
    await _db.workspaces.create_index([("owner", 1), ("id", 1)])
    await _db.results.create_index([("owner", 1), ("workspace_id", 1)])
    await _db.results.create_index("owner")
    await _db.ratings.create_index("email")

    # Ping to verify connection
    await _client.admin.command("ping")
    logger.success(f"✅ MongoDB ready — db: [{settings.MONGODB_DB}]")


async def disconnect_db():
    if _client:
        _client.close()
        logger.info("MongoDB disconnected")


def get_db():
    return _db
