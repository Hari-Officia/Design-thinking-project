from datetime import datetime
from uuid import uuid4
from backend.models.schemas import ReviewInput, FullAnalysisResponse, ModerationStatus, Explanation
from backend.services.model_registry import ModelRegistry
from ml.trust_score.engine import TrustScoreEngine

_store: dict = {}

def _explain(fake, abuse, trust):
    if fake.fake_score > 0.7:
        fr = "Highly exaggerated language, excessive punctuation and promotional tone — classic fake review markers."
    elif fake.fake_score > 0.4:
        fr = "Moderate inauthenticity signals. Generic praise without specific details is suspicious."
    else:
        fr = "Language is natural and specific — hallmarks of a genuine user experience."

    if abuse.abuse_score > 0.7:
        top = max(abuse.categories, key=abuse.categories.get)
        ar = f"Strong {top.replace('_',' ')} content detected. Violates community standards."
    elif abuse.abuse_score > 0.4:
        ar = "Mild offensive language detected. Borderline policy violation."
    else:
        ar = "No toxic or abusive language found. Content is civil."

    if trust.score >= 70:
        sm = f"✅ TRUSTWORTHY — Score {trust.score}/100. Authentic, civil content that passes all checks."
        ov = "Safe to publish without human review."
    elif trust.score >= 40:
        sm = f"⚡ SUSPICIOUS — Score {trust.score}/100. Borderline content requiring human judgment."
        ov = "Flag for manual moderation before publishing."
    else:
        sm = f"❌ FLAGGED — Score {trust.score}/100. High probability of fake or abusive content."
        ov = "Reject or escalate to senior moderator."

    return Explanation(summary=sm, fake_reason=fr, abuse_reason=ar, overall=ov)

class AnalysisService:
    @staticmethod
    async def analyze(data: ReviewInput, source: str = "manual") -> FullAnalysisResponse:
        rid   = str(uuid4())[:8]
        fake  = ModelRegistry.get("fake").predict(data.text)
        abuse = ModelRegistry.get("abuse").predict(data.text)
        img   = None
        if getattr(data, "image_url", None):
            img = await ModelRegistry.get("image").predict_url(data.image_url)
        trust = TrustScoreEngine.compute(fake, abuse, img)
        expl  = _explain(fake, abuse, trust)
        result = FullAnalysisResponse(
            review_id=rid, analyzed_at=datetime.utcnow(),
            source=source, text=data.text,
            fake_review=fake, abuse=abuse, image=img,
            trust=trust, explanation=expl, status=ModerationStatus.PENDING,
        )
        _store[rid] = result
        return result

    @staticmethod
    def get_all(): return list(_store.values())

    @staticmethod
    def update_status(rid, status):
        if rid in _store:
            _store[rid].status = status
            return _store[rid]
        return None

    @staticmethod
    def get_stats():
        items = list(_store.values()); t = len(items)
        if t == 0:
            return {k:0 for k in ["total_analyzed","pending","approved","rejected",
                                   "escalated","avg_trust_score","fake_detected","abuse_detected","ai_image_detected"]}
        return {
            "total_analyzed": t,
            "pending":   sum(1 for r in items if r.status=="pending"),
            "approved":  sum(1 for r in items if r.status=="approved"),
            "rejected":  sum(1 for r in items if r.status=="rejected"),
            "escalated": sum(1 for r in items if r.status=="escalated"),
            "avg_trust_score": round(sum(r.trust.score for r in items)/t, 1),
            "fake_detected":   sum(1 for r in items if r.fake_review.is_fake),
            "abuse_detected":  sum(1 for r in items if r.abuse.is_abusive),
            "ai_image_detected": sum(1 for r in items if r.image and r.image.is_ai_generated),
        }
