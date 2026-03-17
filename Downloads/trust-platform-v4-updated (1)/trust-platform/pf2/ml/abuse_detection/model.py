"""
ml/abuse_detection/model.py
HuggingFace: unitary/toxic-bert (~420MB)
Trained on: Jigsaw Toxic Comment Dataset (160k)
Labels: toxic, severe_toxic, obscene, threat, insult, identity_hate
"""
import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification
from backend.models.schemas import AbuseResult
from loguru import logger

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
LABELS = ["toxic", "severe_toxic", "obscene", "threat", "insult", "identity_hate"]

class AbuseDetector:
    def __init__(self, model_id: str):
        self.model_id  = model_id
        self.model     = None
        self.tokenizer = None

    def load(self):
        logger.info(f"⬇  Downloading: {self.model_id}")
        self.tokenizer = AutoTokenizer.from_pretrained(self.model_id)
        self.model = AutoModelForSequenceClassification.from_pretrained(
            self.model_id).to(DEVICE).eval()
        logger.success(f"✅ Abuse model ready")
        return self

    def predict(self, text: str) -> AbuseResult:
        inputs = self.tokenizer(text, return_tensors="pt", truncation=True,
                                max_length=512, padding=True).to(DEVICE)
        with torch.no_grad():
            scores = torch.sigmoid(self.model(**inputs).logits)[0].cpu().tolist()

        categories  = {l: round(s, 4) for l, s in zip(LABELS, scores)}
        abuse_score = max(scores)
        severity    = ("severe" if abuse_score >= 0.7 else
                       "moderate" if abuse_score >= 0.4 else
                       "mild"   if abuse_score >= 0.15 else "none")

        return AbuseResult(
            is_abusive=abuse_score >= 0.4,
            abuse_score=round(abuse_score, 4),
            severity=severity,
            categories=categories,
            model_used=self.model_id,
        )
