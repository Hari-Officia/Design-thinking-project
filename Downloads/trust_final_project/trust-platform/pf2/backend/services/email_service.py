"""
backend/services/email_service.py
Real OTP email via Gmail SMTP (aiosmtplib).

Setup:
  1. Enable 2-Step Verification on your Google account
  2. myaccount.google.com → Security → App Passwords → Create
  3. Copy the 16-char code into .env as SMTP_PASSWORD
"""
import aiosmtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from loguru import logger
from backend.config.settings import settings


def _html(otp: str) -> str:
    return f"""<!DOCTYPE html><html><head><meta charset="UTF-8"/>
<style>
body{{font-family:'Segoe UI',Arial,sans-serif;background:#03050d;margin:0;padding:0}}
.wrap{{max-width:480px;margin:40px auto;background:#08111f;border:1px solid #1e3a5f;border-radius:16px;overflow:hidden}}
.hdr{{background:linear-gradient(135deg,#0a2a50,#061525);padding:32px;text-align:center;border-bottom:1px solid #1e3a5f}}
.ttl{{color:#e8f4ff;font-size:22px;font-weight:800;margin:8px 0 0}}
.sub{{color:#2a5a8e;font-size:11px;letter-spacing:3px}}
.bdy{{padding:32px;text-align:center}}
.msg{{color:#7a9abe;font-size:14px;margin-bottom:24px;line-height:1.6}}
.box{{background:#0a1525;border:2px solid #1e3a5f;border-radius:12px;padding:20px;display:inline-block;margin-bottom:20px}}
.otp{{font-family:'Courier New',monospace;font-size:40px;font-weight:900;color:#4a9eff;letter-spacing:12px;text-shadow:0 0 20px #4a9eff66}}
.exp{{color:#2a5a8e;font-size:12px;margin-bottom:6px}}
.wrn{{color:#ff4d6d;font-size:11px}}
.ftr{{padding:18px;text-align:center;border-top:1px solid #0d1e35;color:#1e3050;font-size:11px}}
</style></head><body>
<div class="wrap">
  <div class="hdr"><span style="font-size:46px">🛡️</span><div class="ttl">Trust Integrity</div><div class="sub">REVIEW INTEGRITY PLATFORM</div></div>
  <div class="bdy">
    <p class="msg">You requested a password reset.<br/>Use the OTP below to verify your identity.</p>
    <div class="box"><div class="otp">{otp}</div></div>
    <p class="exp">⏱ Expires in <strong style="color:#f5a623">10 minutes</strong></p>
    <p class="wrn">⚠ Never share this OTP with anyone.</p>
  </div>
  <div class="ftr">If you didn't request this, ignore this email.<br/>Trust Integrity Platform · Powered by AI</div>
</div></body></html>"""


async def send_otp_email(to_email: str, otp: str) -> bool:
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = f"🛡️ Your OTP is {otp} — Trust Integrity"
        msg["From"]    = settings.SMTP_FROM or settings.SMTP_USER
        msg["To"]      = to_email
        msg.attach(MIMEText(f"Your OTP: {otp}\nExpires in 10 minutes. Do not share.", "plain"))
        msg.attach(MIMEText(_html(otp), "html"))
        await aiosmtplib.send(
            msg,
            hostname=settings.SMTP_HOST,
            port=settings.SMTP_PORT,
            username=settings.SMTP_USER,
            password=settings.SMTP_PASSWORD,
            start_tls=True,
        )
        logger.success(f"OTP email sent → {to_email}")
        return True
    except Exception as e:
        logger.error(f"Email failed → {to_email}: {e}")
        return False
