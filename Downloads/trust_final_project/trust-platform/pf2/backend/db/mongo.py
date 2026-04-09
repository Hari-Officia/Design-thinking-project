"""
backend/db/mongo.py
MongoDB async client via Motor.
Indexes created on startup for fast queries.
"""
from motor.motor_asyncio import AsyncIOMotorClient
from backend.config.settings import settings
from loguru import logger

_client = None
_db     = None


async def connect_db():
    global _client, _db
    logger.info(f"Connecting MongoDB: {settings.MONGODB_URL[:40]}...")
    _client = AsyncIOMotorClient(
        settings.MONGODB_URL,
        serverSelectionTimeoutMS=8000,
        connectTimeoutMS=8000,
        tlsAllowInvalidCertificates=True
    )
    _db = _client[settings.MONGODB_DB]

    # Indexes
    await _db.users.create_index("email", unique=True)
    await _db.otps.create_index("email",  unique=True)
    await _db.otps.create_index("expires_at", expireAfterSeconds=0)  # TTL auto-delete
    await _db.workspaces.create_index([("owner", 1), ("id", 1)])
    await _db.results.create_index([("owner", 1), ("workspace_id", 1)])
    await _db.results.create_index("owner")
    await _db.ratings.create_index("email")

    await _client.admin.command("ping")
    logger.success(f"MongoDB connected → database: [{settings.MONGODB_DB}]")


async def disconnect_db():
    global _client
    if _client:
        _client.close()
        logger.info("MongoDB disconnected")


def get_db():
    if _db is None:
        raise RuntimeError("Database not connected. Did you start uvicorn correctly?")
    return _db
