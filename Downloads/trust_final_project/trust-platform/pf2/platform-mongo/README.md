# 🛡️ Multimodal Trust & Review Integrity Platform
### Complete Full-Stack Project — Backend + ML + Frontend

---

## 🤗 HuggingFace Models Used (Auto-downloaded, No Training Needed)

| Module | Model | Trained On | Size |
|--------|-------|-----------|------|
| 📝 Fake Review | `mrm8488/bert-tiny-finetuned-fake-news-detection` | LIAR dataset | ~60MB |
| 🚫 Abuse Detection | `unitary/toxic-bert` | Jigsaw 160k comments | ~420MB |
| 🖼️ AI Image | `umm-maybe/AI-image-detector` | CIFAKE 120k images | ~330MB |

---

## 🚀 Quick Start

```bash
# 1. Install Python dependencies
pip install -r requirements.txt

# 2. Test all models (auto-downloads from HuggingFace ~800MB)
python test_models.py

# 3. Start Backend API
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000

# 4. Start Frontend (new terminal)
cd frontend
npm install
npm start
# → opens http://localhost:3000
```

---

## 🐳 Docker (One Command)

```bash
docker-compose up --build
# API  → http://localhost:8000
# UI   → http://localhost:3000
# Docs → http://localhost:8000/docs
```

---

## 📁 Project Structure

```
trust-platform-complete/
├── backend/                      # FastAPI REST API
│   ├── main.py                   # App entry + lifespan model loader
│   ├── config/settings.py        # HF model IDs & app config
│   ├── models/schemas.py         # Pydantic request/response schemas
│   └── services/
│       ├── model_registry.py     # Loads all 3 HF models at startup
│       ├── analysis_service.py   # Orchestrates all modules
│       └── moderation_service.py # Moderation queue logic
├── ml/                           # All ML modules
│   ├── fake_review/model.py      # bert-tiny-fake-news inference
│   ├── abuse_detection/model.py  # toxic-bert inference
│   ├── ai_image/model.py         # AI-image-detector inference
│   ├── trust_score/engine.py     # Composite 0–100 trust score
│   ├── behavior_analytics/       # Anomaly detection
│   ├── explainability/           # SHAP, LIME, Grad-CAM
│   └── training/                 # Training scripts (if fine-tuning)
├── frontend/                     # React Dashboard
│   ├── src/
│   │   ├── App.jsx               # Root app + routing
│   │   ├── components/
│   │   │   ├── Analyzer.jsx      # Main analysis UI
│   │   │   ├── Dashboard.jsx     # Admin moderation dashboard
│   │   │   ├── ModelInfo.jsx     # HF model info panel
│   │   │   └── TrustScore.jsx    # Trust score ring widget
│   │   └── hooks/useAnalysis.js  # API call hook
│   ├── package.json
│   └── public/index.html
├── test_models.py                # Quick HF model sanity check
├── requirements.txt
├── docker-compose.yml
├── Dockerfile
└── .env.example
```

---

## 📡 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/analyze` | Full multimodal analysis |
| POST | `/api/analyze/text/fake` | Fake review only |
| POST | `/api/analyze/text/abuse` | Abuse detection only |
| POST | `/api/analyze/image` | AI image upload |
| GET  | `/api/moderation/queue` | Moderation queue |
| POST | `/api/moderation/action` | Approve/Reject/Escalate |
| GET  | `/api/stats` | Dashboard statistics |
| GET  | `/health` | Health check |
| GET  | `/docs` | Swagger UI |

---

## 🔄 Swap to Better Models (Optional)

Edit `.env`:
```env
FAKE_REVIEW_MODEL=jy46604790/Fake-News-Bert-Detect
ABUSE_MODEL=GroNLP/hateBERT
AI_IMAGE_MODEL=Organika/sdxl-detector
```
