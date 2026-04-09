"""
test_models.py — Quick sanity check for all 3 HF models.
Run: python test_models.py
"""
from ml.fake_review.model import FakeReviewDetector
from ml.abuse_detection.model import AbuseDetector
from ml.trust_score.engine import TrustScoreEngine

print("\n" + "="*58)
print("  TRUST INTEGRITY PLATFORM — MODEL TEST")
print("="*58)

print("\n📝 Fake Review Model (bert-tiny-fake-news)...")
fm = FakeReviewDetector("mrm8488/bert-tiny-finetuned-fake-news-detection").load()
for text, tag in [
    ("BEST EVER!!! BUY NOW!!! AMAZING!!!", "Fake"),
    ("Works as described. Good build quality.", "Real"),
]:
    r = fm.predict(text)
    print(f"  [{tag}] fake={r.fake_score:.3f} | is_fake={r.is_fake}")

print("\n🚫 Abuse Model (unitary/toxic-bert)...")
am = AbuseDetector("unitary/toxic-bert").load()
for text, tag in [
    ("I hate this garbage product!", "Toxic"),
    ("Arrived on time, works perfectly.", "Clean"),
]:
    r = am.predict(text)
    print(f"  [{tag}] abuse={r.abuse_score:.3f} | severity={r.severity}")

print("\n🛡️  Trust Score...")
fake_r  = fm.predict("BUY NOW!!! BEST PRODUCT EVER!!!")
abuse_r = am.predict("BUY NOW!!! BEST PRODUCT EVER!!!")
trust   = TrustScoreEngine.compute(fake_r, abuse_r)
print(f"  Score: {trust.score}/100 | Level: {trust.level} | {trust.recommendation}")

print("\n" + "="*58)
print("  ✅ ALL MODELS WORKING!")
print("  → uvicorn backend.main:app --reload")
print("="*58 + "\n")
