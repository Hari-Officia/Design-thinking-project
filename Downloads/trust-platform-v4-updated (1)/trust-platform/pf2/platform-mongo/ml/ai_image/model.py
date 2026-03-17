"""
ml/ai_image/model.py
HuggingFace: umm-maybe/AI-image-detector (~330MB)
Trained on: CIFAKE dataset (60k real + 60k AI-generated images)
Architecture: ViT (Vision Transformer)
"""
import torch, io, httpx
from PIL import Image
from transformers import pipeline
from backend.models.schemas import AIImageResult
from loguru import logger

DEVICE = 0 if torch.cuda.is_available() else -1

class AIImageDetector:
    def __init__(self, model_id: str):
        self.model_id = model_id
        self.pipe = None

    def load(self):
        logger.info(f"⬇  Downloading: {self.model_id}")
        self.pipe = pipeline("image-classification", model=self.model_id, device=DEVICE)
        logger.success(f"✅ AI image model ready")
        return self

    def _score(self, image: Image.Image) -> AIImageResult:
        results = {r["label"]: r["score"] for r in self.pipe(image)}
        ai_score   = results.get("artificial", results.get("ai", 0.0))
        real_score = results.get("human", results.get("real", 1.0 - ai_score))
        return AIImageResult(
            is_ai_generated=ai_score > 0.5,
            ai_score=round(ai_score, 4),
            real_score=round(real_score, 4),
            label="AI Generated" if ai_score > 0.5 else "Real Photo",
            model_used=self.model_id,
        )

    def predict_bytes(self, image_bytes: bytes) -> AIImageResult:
        return self._score(Image.open(io.BytesIO(image_bytes)).convert("RGB"))

    async def predict_url(self, url: str) -> AIImageResult:
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.get(url); resp.raise_for_status()
            return self.predict_bytes(resp.content)
        except Exception as e:
            logger.error(f"Image fetch failed: {e}")
            return AIImageResult(is_ai_generated=False, ai_score=0.0,
                                 real_score=1.0, label="Fetch Error", model_used=self.model_id)
