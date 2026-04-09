# Trust Integrity Chrome Extension — Install Guide

## Step 1 — Open Chrome Extensions
1. Open Google Chrome
2. Type in address bar: `chrome://extensions`
3. Press Enter

## Step 2 — Enable Developer Mode
- Top right corner → toggle **"Developer mode"** ON

## Step 3 — Load the Extension
1. Click **"Load unpacked"** button
2. Browse to your project folder
3. Select the `chrome-extension` folder
4. Click **"Select Folder"**

## Step 4 — Done!
The extension is now installed. You'll see the 🛡️ icon in your Chrome toolbar.

---

## How to Use

### For Zomato / Swiggy / Google Maps:
1. Open any restaurant page
2. Extension automatically analyzes reviews
3. Flagged reviews get highlighted:
   - 🔴 **Red border** = Abusive review
   - 🟠 **Orange border** = Fake/suspicious review
   - ✅ **Green badge** = Looks genuine

### For YouTube auto-moderation:
1. Go to `http://localhost:3000`
2. Click **"Connect YouTube"**
3. Log in with your Google account
4. Paste any YouTube video link
5. Click **"Auto-Moderate"**
6. System automatically hides abusive/fake comments

---

## Notes
- Make sure your Trust Integrity platform is running (`docker compose up`)
- Extension connects to `http://localhost:8000` (your backend)
- First analysis may take a few seconds (AI models loading)
