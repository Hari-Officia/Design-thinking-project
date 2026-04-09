"""
backend/services/analysis_service.py
Async analysis with batched processing for 500+ items.
Passes rating into fake detector for mismatch detection.
"""
import asyncio
from datetime import datetime
from uuid import uuid4
from backend.models.schemas import ReviewInput, FullAnalysisResponse, ModerationStatus, Explanation
from backend.services.model_registry import ModelRegistry
from ml.trust_score.engine import TrustScoreEngine
from ml.fake_review.model import reset_memory

_store: dict = {}
_BATCH = 8   # concurrent analyses per batch (CPU-safe)


def _explain(fake, abuse, trust):
    triggered = []
    if "rules[" in fake.model_used:
        m = fake.model_used
        start = m.index("[") + 1
        end   = m.index("]")
        raw   = m[start:end]
        triggered = [r for r in raw.split(",") if r and r != "none"]

    # Fake reason
    if triggered:
        signal_map = {
            "repeated_content":    "This text is nearly identical to other reviews — typical of bot farms.",
            "exclamation_burst":   "Excessive exclamation marks and ALL CAPS — hallmark of promotional bots.",
            "generic_praise":      "Only vague superlatives with no specific details — classic fake pattern.",
            "rating_mismatch":     "Rating contradicts the sentiment in the text — manipulation signal.",
            "urgency_cta":         "Contains call-to-action language ('buy now', 'check my profile') — spam.",
            "emoji_overload":      "Too many emojis in a short review — typical spam bot behaviour.",
            "impersonation_claim": "Claims 'verified buyer' or 'honest review' to seem credible — suspicious.",
            "short_padded":        "Very short, padded with caps or repeated words — low-effort fake.",
            "repetitive_words":    "Same words repeated excessively — automated content.",
        }
        reasons = [signal_map.get(s, s.replace("_", " ")) for s in triggered[:3]]
        fr = " | ".join(reasons)
    elif fake.fake_score > 0.65:
        fr = "BERT model flagged this as inauthentic. Language patterns do not match genuine user reviews."
    elif fake.fake_score > 0.4:
        fr = "Moderate inauthenticity signals from language model. Borderline — needs human review."
    else:
        fr = "Natural, specific language consistent with a genuine personal experience."

    # Abuse reason
    if abuse.abuse_score > 0.7:
        top = max(abuse.categories, key=abuse.categories.get)
        ar  = f"Strong {top.replace('_', ' ')} signals detected. Content violates community standards."
    elif abuse.abuse_score > 0.4:
        ar  = "Mild offensive language. Borderline policy violation — review manually."
    else:
        ar  = "No toxic or abusive language detected. Content is civil and appropriate."

    # Summary
    if trust.score >= 70:
        sm = f"✅ TRUSTWORTHY — Score {trust.score}/100. Passes all authenticity and civility checks."
        ov = "Safe to publish without human review."
    elif trust.score >= 40:
        sm = f"⚡ SUSPICIOUS — Score {trust.score}/100. Borderline content requiring human judgment."
        ov = "Flag for manual moderation before publishing."
    else:
        sm = f"❌ FLAGGED — Score {trust.score}/100. High probability of fake, bot, or abusive content."
        ov = "Reject or escalate to senior moderator immediately."

    return Explanation(summary=sm, fake_reason=fr, abuse_reason=ar, overall=ov)


class AnalysisService:

    @staticmethod
    async def analyze(data: ReviewInput, source: str = "manual") -> FullAnalysisResponse:
        rid   = str(uuid4())[:8]
        # Pass rating to fake detector for mismatch signal
        fake  = ModelRegistry.get("fake").predict(data.text, rating=getattr(data, "rating", 3.0))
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
            trust=trust, explanation=expl,
            status=ModerationStatus.PENDING,
        )
        _store[rid] = result
        return result

    @staticmethod
    async def analyze_batch(items: list, source: str = "scraper") -> list:
        """
        Process up to 500+ items efficiently using asyncio batching.
        Resets repetition memory at the start of each batch job.
        """
        reset_memory()   # fresh repetition detection per scrape job
        results = []

        for i in range(0, len(items), _BATCH):
            batch = items[i:i + _BATCH]
            tasks = []
            for item in batch:
                text   = (item.get("text") or "").strip()
                rating = float(item.get("rating") or 3.0)
                if not text or len(text) < 3: continue
                ri = ReviewInput(text=text[:5000], rating=min(max(rating, 1.0), 5.0))
                tasks.append(AnalysisService.analyze(ri, source=source))
            batch_results = await asyncio.gather(*tasks, return_exceptions=True)
            for r in batch_results:
                if isinstance(r, FullAnalysisResponse):
                    results.append(r)
            # Small yield to keep server responsive
            await asyncio.sleep(0)

        return results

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
        items = list(_store.values())
        t = len(items)
        if t == 0:
            return {k: 0 for k in ["total_analyzed", "pending", "approved", "rejected",
                                    "escalated", "avg_trust_score", "fake_detected",
                                    "abuse_detected", "ai_image_detected"]}
        return {
            "total_analyzed":    t,
            "pending":           sum(1 for r in items if r.status == "pending"),
            "approved":          sum(1 for r in items if r.status == "approved"),
            "rejected":          sum(1 for r in items if r.status == "rejected"),
            "escalated":         sum(1 for r in items if r.status == "escalated"),
            "avg_trust_score":   round(sum(r.trust.score for r in items) / t, 1),
            "fake_detected":     sum(1 for r in items if r.fake_review.is_fake),
            "abuse_detected":    sum(1 for r in items if r.abuse.is_abusive),
            "ai_image_detected": sum(1 for r in items if r.image and r.image.is_ai_generated),
        }
