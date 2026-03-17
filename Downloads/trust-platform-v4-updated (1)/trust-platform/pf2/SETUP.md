# 🛡️ Trust Integrity Platform — Setup Guide

## Step 1: Install Dependencies
```powershell
pip install -r requirements.txt
```

## Step 2: Configure .env
```powershell
copy .env.example .env
```
Open `.env` in VS Code and fill in:

### MongoDB Atlas URL
```
MONGODB_URL=mongodb+srv://USERNAME:PASSWORD@cluster0.XXXXX.mongodb.net/?retryWrites=true&w=majority
MONGODB_DB=trust_integrity
```

### Gmail OTP (for real email OTPs)
1. Go to myaccount.google.com
2. Security → 2-Step Verification → enable it
3. Security → App Passwords → create one for "Mail"
4. Copy the 16-char code (e.g. "abcd efgh ijkl mnop")
```
SMTP_USER=yourname@gmail.com
SMTP_PASSWORD=abcd efgh ijkl mnop
SMTP_FROM=yourname@gmail.com
EMAIL_ENABLED=true
```
> If you skip Gmail setup, OTP still works — it shows in the API response (dev mode)

## Step 3: Start Backend
```powershell
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```
✅ You should see:
```
MongoDB connected → database: [trust_integrity]
✅ Fake review model ready
✅ Abuse model ready
✅ Image model ready
```

## Step 4: Start Frontend (new terminal)
```powershell
cd frontend
npm install
npm start
```
Open: http://localhost:3000

## Troubleshooting
| Error | Fix |
|-------|-----|
| Failed to fetch | Backend not running — start uvicorn |
| MongoDB connection timeout | Check MONGODB_URL in .env |
| OTP not arriving | Check Gmail App Password, or use dev mode (otp_preview in response) |
| Models loading slow | Normal on first run — downloads ~800MB |
