"""
backend/services/auth_service.py
Auth with MongoDB + real Gmail OTP emails.
"""
import random, string
from datetime import datetime, timedelta
from typing import Optional
from passlib.context import CryptContext
from jose import JWTError, jwt
from loguru import logger

from backend.db.mongo import get_db
from backend.config.settings import settings
from backend.services.email_service import send_otp_email

pwd_ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")

# ── JWT ────────────────────────────────────────────────────────────
def _make_token(email: str) -> str:
    from datetime import datetime, timedelta
    exp = datetime.utcnow() + timedelta(hours=settings.TOKEN_EXPIRE_HOURS)
    return jwt.encode({"sub": email, "exp": exp}, settings.SECRET_KEY, algorithm="HS256")

def _decode_token(token: str) -> Optional[str]:
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"]).get("sub")
    except JWTError:
        return None

def _gen_otp() -> str:
    return "".join(random.choices(string.digits, k=6))

# ── Register ───────────────────────────────────────────────────────
async def register(email: str, password: str, name: str) -> dict:
    db = get_db()
    if await db.users.find_one({"email": email}):
        return {"success": False, "error": "Email already registered"}
    await db.users.insert_one({
        "email": email, "name": name,
        "password": pwd_ctx.hash(password),
        "created_at": datetime.utcnow(),
    })
    logger.info(f"Registered: {email}")
    return {"success": True, "message": "Account created! Please login."}

# ── Login ──────────────────────────────────────────────────────────
async def login(email: str, password: str) -> dict:
    db   = get_db()
    user = await db.users.find_one({"email": email})
    if not user or not pwd_ctx.verify(password, user["password"]):
        return {"success": False, "error": "Invalid email or password"}
    return {
        "success": True,
        "token":   _make_token(email),
        "name":    user["name"],
        "email":   email,
    }

# ── Send OTP ───────────────────────────────────────────────────────
async def send_otp(email: str) -> dict:
    db = get_db()
    # Check user exists before sending OTP
    if not await db.users.find_one({"email": email}):
        return {"success": False, "error": "No account found with this email"}

    code       = _gen_otp()
    expires_at = datetime.utcnow() + timedelta(minutes=10)

    await db.otps.update_one(
        {"email": email},
        {"$set": {"otp": code, "expires_at": expires_at}},
        upsert=True,
    )

    # Send real email if configured, else return preview
    if settings.EMAIL_ENABLED and settings.SMTP_USER:
        sent = await send_otp_email(email, code)
        if sent:
            logger.info(f"OTP email sent to {email}")
            return {"success": True, "message": f"OTP sent to {email}"}
        else:
            logger.warning(f"Email failed for {email}, returning preview OTP")

    # Fallback: return OTP in response (dev mode)
    logger.info(f"[DEV MODE] OTP for {email}: {code}")
    return {
        "success":     True,
        "message":     f"OTP sent to {email}",
        "otp_preview": code,   # remove in production
    }

# ── Verify OTP ─────────────────────────────────────────────────────
async def verify_otp(email: str, otp: str) -> dict:
    db  = get_db()
    rec = await db.otps.find_one({"email": email})
    if not rec:
        return {"success": False, "error": "No OTP found. Please request again."}
    if datetime.utcnow() > rec["expires_at"]:
        return {"success": False, "error": "OTP has expired. Please request a new one."}
    if rec["otp"] != otp:
        return {"success": False, "error": "Wrong OTP. Please try again."}
    await db.otps.delete_one({"email": email})
    return {"success": True}

# ── Reset Password ─────────────────────────────────────────────────
async def reset_password(email: str, new_password: str) -> dict:
    db = get_db()
    if not await db.users.find_one({"email": email}):
        return {"success": False, "error": "Email not found"}
    await db.users.update_one(
        {"email": email},
        {"$set": {"password": pwd_ctx.hash(new_password)}},
    )
    return {"success": True, "message": "Password reset! Please login."}

# ── Get User from Token ────────────────────────────────────────────
async def get_user(token: str) -> Optional[dict]:
    email = _decode_token(token)
    if not email: return None
    db   = get_db()
    user = await db.users.find_one({"email": email}, {"password": 0, "_id": 0})
    return user

# ── Save Rating ────────────────────────────────────────────────────
async def save_rating(email: str, rating: int, comment: str = "") -> dict:
    await get_db().ratings.insert_one({
        "email": email, "rating": rating,
        "comment": comment, "created_at": datetime.utcnow(),
    })
    return {"success": True}
