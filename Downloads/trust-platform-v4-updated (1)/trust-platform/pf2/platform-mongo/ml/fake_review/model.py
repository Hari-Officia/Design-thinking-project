"""
ml/fake_review/model.py
HuggingFace: mrm8488/bert-tiny-finetuned-fake-news-detection (~60MB)
Trained on: LIAR dataset
"""
import torch
from transformers import pipeline
from backend.models.schemas import FakeReviewResult
from loguru import logger

DEVICE = 0 if torch.cuda.is_available() else -1

class FakeReviewDetector:
    def __init__(self, model_id: str):
        self.model_id = model_id
        self.pipe = None

    def load(self):
        logger.info(f"⬇  Downloading: {self.model_id}")
        self.pipe = pipeline(
            "text-classification",
            model=self.model_id,
            device=DEVICE,
            truncation=True,
            max_length=512,
        )
        logger.success(f"✅ Fake review model ready")
        return self

    def predict(self, text: str) -> FakeReviewResult:
        res = self.pipe(text)[0]
        label = res["label"].upper()
        conf  = res["score"]
        fake_score = conf if label == "FAKE" else 1.0 - conf
        real_score = 1.0 - fake_score
        return FakeReviewResult(
            is_fake=fake_score > 0.5,
            fake_score=round(fake_score, 4),
            real_score=round(real_score, 4),
            label=label,
            model_used=self.model_id,
        )
