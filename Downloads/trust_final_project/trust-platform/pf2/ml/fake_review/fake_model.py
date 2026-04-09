"""
ml/fake_review/model.py
═══════════════════════════════════════════════════════════════════
MULTI-MODEL FAKE REVIEW DETECTION ENSEMBLE

Models (tried in priority order, best available loaded automatically):
  1. madhurjindal/autonlp-Fake-News-Detection-Multilingual-3490228  (~250MB)
     → Trained on multilingual fake/real content, works well on reviews
  2. mrm8488/bert-tiny-finetuned-fake-news-detection  (~60MB, fallback)

10 Rule-based Signals (applied on top of model score):
  1.  repeated_content      — near-duplicate of another review (bot farm)
  2.  exclamation_burst     — excessive !!! + ALL CAPS
  3.  generic_praise        — vague superlatives with zero specifics
  4.  rating_mismatch       — 5★ text has negative words / 1★ has positive
  5.  urgency_cta           — "buy now", "click link", "check my profile"
  6.  emoji_overload        — >4 emojis in short text
  7.  impersonation_claim   — "verified buyer", "honest review" self-claims
  8.  short_padded          — very short + ALL CAPS / repeated words
  9.  sentiment_flip        — positive words but very low rating
  10. suspicious_pattern    — ad copy language, repetitive words

Final = adaptive_weight * BERT  +  adaptive_weight * rules
Boost applied when 3+ signals fire simultaneously
═══════════════════════════════════════════════════════════════════
"""
import re
import torch
from transformers import pipeline
from backend.models.schemas import FakeReviewResult
from loguru import logger

DEVICE = 0 if torch.cuda.is_available() else -1

# ── Cross-review memory for repetition detection ──────────────────────────────
_fingerprints: list = []
_MAX_MEM = 5000

def _fp(text: str) -> str:
    t = re.sub(r"[^a-z0-9 ]", "", text.lower())
    return " ".join(sorted(set(t.split())))[:150]

def _repetition_score(text: str) -> float:
    fp = _fp(text)
    fp_set = set(fp.split())
    best = 0.0
    for prev in _fingerprints[-1000:]:
        ps = set(prev.split())
        if fp_set and ps:
            j = len(fp_set & ps) / len(fp_set | ps)
            if j > best:
                best = j
    _fingerprints.append(fp)
    if len(_fingerprints) > _MAX_MEM:
        _fingerprints.pop(0)
    return round(min(best * 1.5, 1.0), 4)

def reset_memory():
    _fingerprints.clear()


# ── Regex patterns ─────────────────────────────────────────────────────────────
_URGENCY = re.compile(
    r"\b(buy now|order now|click (here|link|bio|below)|subscribe now|"
    r"limited (time|offer)|don.t miss|act now|hurry|today only|free gift|"
    r"check (my|our) (channel|profile|page|store)|dm (me|us)|"
    r"whatsapp|telegram|follow me|link in bio|visit (my|our) (website|page))\b", re.I
)
_GENERIC = re.compile(
    r"\b(best (ever|in (the )?city|product|place|food|service|restaurant|world)|"
    r"absolutely (amazing|love|perfect|wonderful|fantastic)|"
    r"incredible|outstanding|superb|brilliant|"
    r"must (try|visit|buy|have)|highly recommend|10\/10|5\/5|"
    r"changed my life|world class|top notch|second to none|"
    r"blown away|mind blowing|life changing)\b", re.I
)
_NEGATIVE = re.compile(
    r"\b(bad|poor|terrible|worst|horrible|awful|disgusting|disappointing|"
    r"waste|scam|fraud|fake|pathetic|useless|rude|dirty|stale|cold|slow|"
    r"overpriced|never (again|coming back|returning)|avoid|stay away)\b", re.I
)
_POSITIVE = re.compile(
    r"\b(good|great|nice|excellent|love|loved|amazing|awesome|fantastic|"
    r"perfect|delicious|wonderful|superb|brilliant|outstanding|recommend)\b", re.I
)
_IMPERSONATION = re.compile(
    r"\b(verified (buyer|purchase|review|customer)|top (reviewer|contributor)|"
    r"vine voice|real customer|genuine review|honest review|unbiased (review|opinion)|"
    r"i (bought|purchased|tried|tested) (this|it) (myself|personally)|"
    r"not (paid|sponsored|affiliated))\b", re.I
)
_AD_COPY = re.compile(
    r"\b(don.t (hesitate|wait)|you (won.t|will not) (regret|be disappointed)|"
    r"trust me|believe me|i (promise|guarantee)|"
    r"best decision (i|you).ve ever made|never looked back|"
    r"game changer|results (speak|show))\b", re.I
)
_REPETITIVE = re.compile(r"\b(\w{3,})\b(?:.*?\b\1\b){3,}", re.I)


def _rules(text: str, rating: float) -> tuple:
    signals = {}
    t   = text.strip()
    low = t.lower()
    words = t.split()
    wc    = max(len(words), 1)
    caps  = sum(1 for c in t if c.isupper()) / max(len(t), 1)
    excl  = t.count("!")

    # 1. Repetition
    rep = _repetition_score(t)
    if rep > 0.55:
        signals["repeated_content"] = min(rep, 1.0)

    # 2. Exclamation burst / ALL CAPS
    if excl >= 3 or caps > 0.35:
        signals["exclamation_burst"] = min(0.35 + excl * 0.07 + caps * 0.5, 1.0)

    # 3. Generic praise (tighter threshold)
    gh = len(_GENERIC.findall(low))
    if gh >= 3 or (gh >= 2 and wc < 20):
        signals["generic_praise"] = min(0.3 + gh * 0.15, 1.0)

    # 4. Rating–sentiment mismatch
    neg = len(_NEGATIVE.findall(low))
    pos = len(_POSITIVE.findall(low))
    if rating >= 4.5 and neg >= 2:
        signals["rating_mismatch"] = min(0.5 + neg * 0.1, 1.0)
    elif rating <= 1.5 and pos >= 3:
        signals["rating_mismatch"] = min(0.45 + pos * 0.08, 1.0)

    # 5. Urgency / CTA
    uh = len(_URGENCY.findall(low))
    if uh:
        signals["urgency_cta"] = min(0.6 + uh * 0.2, 1.0)

    # 6. Emoji overload
    emojis = sum(1 for c in t if ord(c) > 0x1F300)
    if emojis > 4 and wc < 25:
        signals["emoji_overload"] = min(0.3 + emojis * 0.05, 1.0)

    # 7. Impersonation claim
    if _IMPERSONATION.search(low):
        signals["impersonation_claim"] = 0.65

    # 8. Short padded review
    if wc < 8:
        uq = len(set(low.split())) / wc
        if caps > 0.45 or uq < 0.6:
            signals["short_padded"] = 0.45

    # 9. Sentiment flip (positive words but very low rating)
    if rating <= 2.0 and pos >= 4 and neg == 0:
        signals["sentiment_flip"] = min(0.4 + pos * 0.07, 0.9)

    # 10. Ad copy / suspicious templated language
    ad = len(_AD_COPY.findall(low))
    if ad >= 2 or _REPETITIVE.search(low):
        signals["suspicious_pattern"] = min(0.4 + ad * 0.15, 0.85)

    if not signals:
        return 0.0, []

    vals  = list(signals.values())
    score = round(0.6 * max(vals) + 0.4 * (sum(vals) / len(vals)), 4)
    return min(score, 1.0), list(signals.keys())


# ── Label normaliser — handles different model label formats ──────────────────
def _is_fake_label(label: str) -> bool:
    """Returns True if the model label means FAKE."""
    l = label.upper().strip()
    # FAKE labels across different models
    return l in {"FAKE", "LABEL_0", "FAKE_NEWS", "0", "NEGATIVE", "NEG"}


# ── Main detector ─────────────────────────────────────────────────────────────
class FakeReviewDetector:
    """
    Loads best available fake-detection model automatically.
    Priority:
      1. madhurjindal/autonlp-Fake-News-Detection-Multilingual-3490228
         (trained on real/fake multilingual content, ~250MB)
      2. mrm8488/bert-tiny-finetuned-fake-news-detection
         (LIAR dataset, ~60MB — less accurate but always works)
    """
    PRIORITY = [
        "madhurjindal/autonlp-Fake-News-Detection-Multilingual-3490228",
        "mrm8488/bert-tiny-finetuned-fake-news-detection",
    ]

    def __init__(self, model_id: str):
        self.model_id  = model_id   # from config, used as hint
        self.pipe      = None
        self.loaded_id = None

    def load(self):
        # Always try best model first, fall back if download fails
        for mid in self.PRIORITY:
            try:
                logger.info(f"⬇  Loading fake-review model: {mid}")
                self.pipe = pipeline(
                    "text-classification",
                    model=mid,
                    device=DEVICE,
                    truncation=True,
                    max_length=512,
                )
                self.loaded_id = mid
                logger.success(f"✅ Fake review model ready: {mid}")
                return self
            except Exception as e:
                logger.warning(f"   {mid} failed: {e} — trying next...")
        raise RuntimeError("All fake review models failed to load.")

    def _bert_score(self, text: str) -> float:
        """Returns 0.0–1.0 probability that text is FAKE."""
        try:
            res   = self.pipe(text[:512])[0]
            label = str(res["label"])
            conf  = float(res["score"])
            return conf if _is_fake_label(label) else 1.0 - conf
        except Exception as e:
            logger.warning(f"BERT inference error: {e}")
            return 0.5

    def predict(self, text: str, rating: float = 3.0) -> FakeReviewResult:
        # ── BERT model ───────────────────────────────────────────────────────
        bert_fake = self._bert_score(text)

        # ── Rule engine (10 signals) ─────────────────────────────────────────
        rule_fake, triggered = _rules(text, rating)

        # ── Adaptive ensemble ────────────────────────────────────────────────
        # More rule signals → trust rules more (obvious bots)
        # No signals → trust BERT more (subtle fakes)
        rw = min(0.20 + len(triggered) * 0.09, 0.60)
        bw = 1.0 - rw
        fs = round(bw * bert_fake + rw * rule_fake, 4)

        # Boost when 3+ signals fire (clearly a bot/fake)
        if len(triggered) >= 3:
            fs = min(fs * 1.2, 1.0)

        rs  = round(1.0 - fs, 4)
        lbl = "FAKE" if (fs > 0.5 or len(triggered) >= 2) else "REAL"

        return FakeReviewResult(
            is_fake    = fs > 0.5 or len(triggered) >= 2,
            fake_score = round(fs, 4),
            real_score = round(rs, 4),
            label      = lbl,
            model_used = f"{self.loaded_id}+rules[{','.join(triggered) or 'none'}]",
        )
