"""backend/config/settings.py"""
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # ── MongoDB ──────────────────────────────────────
    MONGODB_URL: str = "mongodb://localhost:27017"
    MONGODB_DB:  str = "trust_integrity"

    # ── HuggingFace Models ───────────────────────────
    FAKE_REVIEW_MODEL: str = "mrm8488/bert-tiny-finetuned-fake-news-detection"
    ABUSE_MODEL:       str = "unitary/toxic-bert"
    AI_IMAGE_MODEL:    str = "umm-maybe/AI-image-detector"

    # ── JWT ──────────────────────────────────────────
    SECRET_KEY:          str = "trust-integrity-2026-secret-change-in-production"
    TOKEN_EXPIRE_HOURS:  int = 24

    # ── Email (Gmail SMTP) ───────────────────────────
    SMTP_HOST:     str  = "smtp.gmail.com"
    SMTP_PORT:     int  = 587
    SMTP_USER:     str  = ""
    SMTP_PASSWORD: str  = ""
    SMTP_FROM:     str  = ""
    EMAIL_ENABLED: bool = False

    # ── External API Keys (optional — enable real data) ──
    # YouTube Data API v3: console.cloud.google.com → YouTube Data API v3
    YOUTUBE_API_KEY: str = ""
    # Google Places API: same console → Places API
    GMAPS_API_KEY:   str = ""
    # SerpAPI for image reverse search: serpapi.com (100 free/month)
    SERPAPI_KEY:     str = ""

    # ── YouTube OAuth (for auto-moderation) ──────────
    # Get from console.cloud.google.com → OAuth 2.0 Client IDs
    YOUTUBE_CLIENT_ID:     str = ""
    YOUTUBE_CLIENT_SECRET: str = ""
    YOUTUBE_REDIRECT_URI:  str = "http://localhost:8000/api/youtube/oauth/callback"

    class Config:
        env_file = ".env"

settings = Settings()

class Settings(BaseSettings):
    pass  # already defined above
