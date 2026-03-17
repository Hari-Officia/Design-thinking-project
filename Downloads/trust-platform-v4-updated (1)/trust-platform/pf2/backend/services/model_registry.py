"""backend/services/model_registry.py"""
from ml.fake_review.model import FakeReviewDetector
from ml.abuse_detection.model import AbuseDetector
from ml.ai_image.model import AIImageDetector
from backend.config.settings import settings
from loguru import logger

_r: dict = {}

class ModelRegistry:
    @staticmethod
    def load_all():
        logger.info("=" * 55)
        logger.info("  Loading HuggingFace Pretrained Models")
        logger.info("  ~800MB download on first run, cached after")
        logger.info("=" * 55)
        _r["fake"]  = FakeReviewDetector(settings.FAKE_REVIEW_MODEL).load()
        _r["abuse"] = AbuseDetector(settings.ABUSE_MODEL).load()
        _r["image"] = AIImageDetector(settings.AI_IMAGE_MODEL).load()
        logger.success("✅ All 3 HF models loaded!")

    @staticmethod
    def get(name: str):
        return _r.get(name)
