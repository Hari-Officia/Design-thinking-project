"""ml/trust_score/engine.py"""
from backend.models.schemas import TrustScore, TrustLevel, FakeReviewResult, AbuseResult, AIImageResult
from typing import Optional

class TrustScoreEngine:
    W = {"fake": 0.40, "abuse": 0.35, "image": 0.25}

    @staticmethod
    def compute(fake: FakeReviewResult, abuse: AbuseResult,
                image: Optional[AIImageResult] = None) -> TrustScore:
        w = TrustScoreEngine.W
        img_risk = image.ai_score if image else 0.0
        risk  = w["fake"] * fake.fake_score + w["abuse"] * abuse.abuse_score + w["image"] * img_risk
        score = round((1.0 - risk) * 100, 1)
        level = TrustLevel.HIGH if score >= 70 else TrustLevel.MEDIUM if score >= 40 else TrustLevel.LOW
        rec   = {"high": "✅ APPROVE", "medium": "⚡ MANUAL REVIEW", "low": "❌ REJECT"}[level]
        return TrustScore(score=score, level=level,
                          fake_risk=round(fake.fake_score*100,1),
                          abuse_risk=round(abuse.abuse_score*100,1),
                          image_risk=round(img_risk*100,1), recommendation=rec)
