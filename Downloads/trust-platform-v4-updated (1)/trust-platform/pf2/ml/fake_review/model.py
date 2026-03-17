"""
ml/fake_review/model.py
Advanced Fake Review Detection — BERT + 8-signal rule ensemble

Pretrained model:
  └─ mrm8488/bert-tiny-finetuned-fake-news-detection

Rule-based signals:
  1. repetition          — duplicate/near-duplicate (bot farms)
  2. exclamation_burst   — excessive !!! and ALL CAPS
  3. generic_praise      — vague superlatives, no specific details
  4. rating_mismatch     — 5-star with negative words (or vice versa)
  5. urgency_cta         — "buy now", "click link", "check my profile"
  6. emoji_overload      — >4 emojis in short text
  7. impersonation_claim — "verified buyer", "honest review" self-claims
  8. short_padded        — very short + all-caps / repeated words

Final = 0.45–0.8 * BERT  +  0.2–0.55 * rules  (weights adjust per signal count)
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
            if j > best: best = j
    _fingerprints.append(fp)
    if len(_fingerprints) > _MAX_MEM:
        _fingerprints.pop(0)
    return round(min(best * 1.5, 1.0), 4)

def reset_memory():
    _fingerprints.clear()

# ── Regex patterns ────────────────────────────────────────────────────────────
_URGENCY = re.compile(
    r"\b(buy now|order now|click (here|link|bio|below)|subscribe now|"
    r"limited (time|offer)|don.t miss|act now|hurry|today only|free gift|"
    r"check (my|our) (channel|profile|page|store)|dm (me|us)|"
    r"whatsapp|telegram|follow me|link in bio)\b", re.I
)
_GENERIC = re.compile(
    r"\b(best (ever|in (the )?city|product|place|food|service|restaurant)|"
    r"amazing|awesome|incredible|fantastic|outstanding|excellent|superb|"
    r"wonderful|brilliant|perfect|love it|highly recommend|must (try|visit|buy)|"
    r"changed my life|world class|top notch|second to none|bar none)\b", re.I
)
_NEGATIVE = re.compile(
    r"\b(bad|poor|terrible|worst|horrible|awful|disgusting|disappointing|"
    r"waste|scam|fraud|fake|pathetic|useless|rude|dirty|stale|cold|slow)\b", re.I
)
_IMPERSONATION = re.compile(
    r"\b(verified (buyer|purchase|review|customer)|top (reviewer|contributor)|"
    r"vine voice|real customer|genuine review|honest review|unbiased (review|opinion)|"
    r"i (bought|purchased|tried|tested) (this|it) (myself|personally))\b", re.I
)
_REPETITIVE_WORDS = re.compile(r"\b(\w+)\b(?:.*?\b\1\b){3,}", re.I)  # same word 4+ times

def _rules(text: str, rating: float) -> tuple:
    signals = {}
    t, low = text.strip(), text.lower()
    words = t.split()
    wc    = max(len(words), 1)
    caps  = sum(1 for c in t if c.isupper()) / max(len(t), 1)
    excl  = t.count("!")

    # 1. Repetition
    rep = _repetition_score(t)
    if rep > 0.55: signals["repeated_content"] = min(rep, 1.0)

    # 2. Exclamation burst / ALL CAPS
    if excl >= 3 or caps > 0.35:
        signals["exclamation_burst"] = min(0.3 + excl*0.07 + caps*0.5, 1.0)

    # 3. Generic praise density
    gh = len(_GENERIC.findall(low))
    if gh >= 2 or (gh >= 1 and wc < 12):
        signals["generic_praise"] = min(0.25 + gh * 0.15, 1.0)

    # 4. Rating–sentiment mismatch
    neg = len(_NEGATIVE.findall(low))
    pos = len(_GENERIC.findall(low))
    if rating >= 4.5 and neg >= 2:
        signals["rating_mismatch"] = min(0.45 + neg*0.1, 1.0)
    elif rating <= 1.5 and pos >= 3:
        signals["rating_mismatch"] = min(0.4 + pos*0.08, 1.0)

    # 5. Urgency / CTA
    uh = len(_URGENCY.findall(low))
    if uh: signals["urgency_cta"] = min(0.55 + uh*0.2, 1.0)

    # 6. Emoji overload
    emojis = sum(1 for c in t if ord(c) > 0x1F300)
    if emojis > 4 and wc < 25:
        signals["emoji_overload"] = min(0.3 + emojis*0.05, 1.0)

    # 7. Impersonation claim
    if _IMPERSONATION.search(low):
        signals["impersonation_claim"] = 0.65

    # 8. Short padded / repetitive words
    if wc < 8:
        uq = len(set(low.split())) / wc
        if caps > 0.45 or uq < 0.6:
            signals["short_padded"] = 0.4
    elif _REPETITIVE_WORDS.search(low):
        signals["repetitive_words"] = 0.5

    if not signals:
        return 0.0, []

    vals = list(signals.values())
    score = round(0.6 * max(vals) + 0.4 * (sum(vals)/len(vals)), 4)
    return min(score, 1.0), list(signals.keys())


# ── Main detector ─────────────────────────────────────────────────────────────
class FakeReviewDetector:
    def __init__(self, model_id: str):
        self.model_id = model_id
        self.pipe     = None

    def load(self):
        logger.info(f"⬇  Loading: {self.model_id}")
        self.pipe = pipeline(
            "text-classification", model=self.model_id,
            device=DEVICE, truncation=True, max_length=512,
        )
        logger.success("✅ Fake review model ready  (BERT + 8-signal ensemble)")
        return self

    def predict(self, text: str, rating: float = 3.0) -> FakeReviewResult:
        # BERT
        res       = self.pipe(text)[0]
        bert_lbl  = res["label"].upper()
        conf      = res["score"]
        bert_fake = conf if bert_lbl == "FAKE" else 1.0 - conf

        # Rules
        rule_fake, triggered = _rules(text, rating)

        # Ensemble — more rule weight when multiple signals fire
        rw = min(0.20 + len(triggered) * 0.08, 0.55)
        bw = 1.0 - rw
        fs = round(bw * bert_fake + rw * rule_fake, 4)
        rs = round(1.0 - fs, 4)

        lbl = "FAKE" if (fs > 0.5 or triggered) else "REAL"
        return FakeReviewResult(
            is_fake    = fs > 0.5,
            fake_score = fs,
            real_score = rs,
            label      = lbl,
            model_used = f"BERT+rules[{','.join(triggered) or 'none'}]",
        )
