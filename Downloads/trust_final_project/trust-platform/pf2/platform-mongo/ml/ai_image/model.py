"""
ml/ai_image/model.py

Three image checks (all FREE):
  1. AI-generated detection     — ViT classifier (HuggingFace)
  2. Perceptual hash (pHash)    — detects exact / near-duplicate images
  3. EXIF metadata analysis     — detects edited / stock / AI images
"""
import io, hashlib, torch, httpx
from PIL         import Image
from loguru      import logger
from typing      import Optional

from backend.models.schemas import AIImageResult

DEVICE = 0 if torch.cuda.is_available() else -1

# ── pHash store: {image_id: {phash, source}} ─────────────────────────────────
_phash_store: dict = {}

# ─────────────────────────────────────────────────────────────────────────────
# 1. AI-GENERATED DETECTOR  (ViT)
# ─────────────────────────────────────────────────────────────────────────────
class AIImageDetector:
    def __init__(self, model_id: str):
        self.model_id = model_id
        self.pipe     = None

    def load(self):
        from transformers import pipeline
        logger.info(f"⬇  Downloading: {self.model_id}")
        self.pipe = pipeline("image-classification",
                             model=self.model_id, device=DEVICE)
        logger.success("✅ AI image model ready")
        return self

    def _score(self, image: Image.Image) -> AIImageResult:
        results    = {r["label"]: r["score"] for r in self.pipe(image)}
        ai_score   = results.get("artificial", results.get("ai", 0.0))
        real_score = results.get("human", results.get("real", 1.0 - ai_score))
        return AIImageResult(
            is_ai_generated = ai_score > 0.5,
            ai_score        = round(ai_score, 4),
            real_score      = round(real_score, 4),
            label           = "AI Generated" if ai_score > 0.5 else "Real Photo",
            model_used      = self.model_id,
        )

    def predict_bytes(self, image_bytes: bytes) -> AIImageResult:
        return self._score(Image.open(io.BytesIO(image_bytes)).convert("RGB"))

    async def predict_url(self, url: str) -> AIImageResult:
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.get(url)
                resp.raise_for_status()
            return self.predict_bytes(resp.content)
        except Exception as e:
            logger.error(f"Image fetch failed: {e}")
            return AIImageResult(is_ai_generated=False, ai_score=0.0,
                                 real_score=1.0, label="Fetch Error",
                                 model_used=self.model_id)


# ─────────────────────────────────────────────────────────────────────────────
# 2. PERCEPTUAL HASH (pHash) — duplicate / reuse detection
# ─────────────────────────────────────────────────────────────────────────────

def _compute_phash(image: Image.Image) -> str:
    try:
        import imagehash
        return str(imagehash.phash(image))
    except ImportError:
        # Fallback: md5 of resized thumbnail
        thumb = image.resize((16, 16)).convert("L")
        return hashlib.md5(thumb.tobytes()).hexdigest()

def _phash_distance(h1: str, h2: str) -> int:
    """
    Hamming distance between two pHash strings.
    0   = identical images
    <8  = very similar (crop/resize/minor edit)
    <16 = possibly similar
    """
    try:
        import imagehash
        return imagehash.hex_to_hash(h1) - imagehash.hex_to_hash(h2)
    except Exception:
        return sum(c1 != c2 for c1, c2 in zip(h1, h2))

def check_phash(image: Image.Image, image_id: str, source: str = "") -> dict:
    """
    Compare image pHash against all previously seen images.
    Stores hash for future comparisons.
    """
    current_hash = _compute_phash(image)
    result = {
        "phash":          current_hash,
        "is_duplicate":   False,
        "distance":       999,
        "matched_id":     None,
        "matched_source": None,
        "verdict":        "unique",
        "total_compared": len(_phash_store),
    }

    best_dist   = 999
    best_id     = None
    best_source = None

    for stored_id, stored in _phash_store.items():
        if stored_id == image_id:
            continue
        dist = _phash_distance(current_hash, stored["phash"])
        if dist < best_dist:
            best_dist   = dist
            best_id     = stored_id
            best_source = stored.get("source", "")

    result["distance"]       = best_dist
    result["matched_id"]     = best_id
    result["matched_source"] = best_source

    if best_dist == 0:
        result["is_duplicate"] = True
        result["verdict"]      = "exact_duplicate"
    elif best_dist < 8:
        result["is_duplicate"] = True
        result["verdict"]      = "near_duplicate"
    elif best_dist < 16:
        result["verdict"]      = "similar_image"

    # Store for future comparisons
    _phash_store[image_id] = {"phash": current_hash, "source": source}
    return result


# ─────────────────────────────────────────────────────────────────────────────
# 3. EXIF METADATA ANALYSIS
# ─────────────────────────────────────────────────────────────────────────────

_SUSPICIOUS_SOFTWARE = [
    "photoshop", "illustrator", "canva", "gimp", "lightroom",
    "midjourney", "stable diffusion", "dall-e", "firefly",
    "adobe", "paint.net", "affinity", "pixlr",
]

def extract_exif(image_bytes: bytes) -> dict:
    """
    Extract and analyse EXIF metadata.

    Suspicious signals:
      - No EXIF at all         → possibly stripped / downloaded / stock image
      - Editing software found → Photoshop / Canva / AI tools
      - No capture date        → suspicious for a real customer photo
      - No camera info         → real phones always have this
    """
    result = {
        "has_exif":      False,
        "camera":        None,
        "software":      None,
        "date_taken":    None,
        "has_gps":       False,
        "is_suspicious": False,
        "reasons":       [],
        "verdict":       "clean",
    }

    try:
        import exifread
        tags = exifread.process_file(io.BytesIO(image_bytes), details=False)

        if not tags:
            result["reasons"].append(
                "No EXIF metadata — image may be downloaded or stock photo")
            result["is_suspicious"] = True
            result["verdict"]       = "no_exif"
            return result

        result["has_exif"] = True

        make      = str(tags.get("Image Make",             "")).strip()
        model_cam = str(tags.get("Image Model",            "")).strip()
        software  = str(tags.get("Image Software",         "")).strip()
        date_orig = str(tags.get("EXIF DateTimeOriginal",  "")).strip()
        date_dig  = str(tags.get("EXIF DateTimeDigitized", "")).strip()

        result["camera"]     = f"{make} {model_cam}".strip() or None
        result["software"]   = software or None
        result["date_taken"] = date_orig or date_dig or None

        # Suspicious editing software
        sw_lower = software.lower()
        for sus in _SUSPICIOUS_SOFTWARE:
            if sus in sw_lower:
                result["is_suspicious"] = True
                result["reasons"].append(f"Edited with: {software}")
                result["verdict"] = "edited_image"
                break

        # No capture date
        if not date_orig and not date_dig:
            result["reasons"].append("No capture date in EXIF")
            result["is_suspicious"] = True
            if result["verdict"] == "clean":
                result["verdict"] = "missing_date"

        # GPS (good signal — real phones have GPS)
        result["has_gps"] = any("GPS" in str(k) for k in tags)

        # No camera make/model
        if not make and not model_cam:
            result["reasons"].append("No camera info — possibly AI/stock image")
            result["is_suspicious"] = True
            if result["verdict"] == "clean":
                result["verdict"] = "no_camera_info"

    except ImportError:
        # Pillow fallback
        try:
            img  = Image.open(io.BytesIO(image_bytes))
            exif = img._getexif()
            if not exif:
                result["reasons"].append("No EXIF data found")
                result["is_suspicious"] = True
                result["verdict"]       = "no_exif"
            else:
                result["has_exif"] = True
        except Exception:
            result["reasons"].append("Could not read EXIF")
    except Exception as e:
        result["reasons"].append(f"EXIF error: {str(e)}")

    return result


# ─────────────────────────────────────────────────────────────────────────────
# COMBINED FULL ANALYSIS
# ─────────────────────────────────────────────────────────────────────────────

def full_image_analysis(image_bytes: bytes, image_id: str,
                         source: str = "",
                         ai_detector=None) -> dict:
    """
    Run all 3 checks:
      1. AI generated (ViT)
      2. pHash duplicate
      3. EXIF metadata
    Returns combined verdict.
    """
    try:
        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except Exception as e:
        return {"error": f"Cannot decode image: {e}", "flagged": False}

    # 1. AI generated
    ai_result = {"is_ai_generated": False, "ai_score": 0.0, "label": "skipped"}
    if ai_detector and ai_detector.pipe:
        try:
            r = ai_detector.predict_bytes(image_bytes)
            ai_result = {
                "is_ai_generated": r.is_ai_generated,
                "ai_score":        r.ai_score,
                "label":           r.label,
            }
        except Exception as e:
            logger.warning(f"AI check failed: {e}")

    # 2. pHash
    phash_result = check_phash(image, image_id, source)

    # 3. EXIF
    exif_result = extract_exif(image_bytes)

    # Overall verdict
    flags = []
    if ai_result.get("is_ai_generated"):
        flags.append("ai_generated")
    if phash_result.get("is_duplicate"):
        flags.append(phash_result["verdict"])
    if exif_result.get("is_suspicious"):
        flags.append(exif_result["verdict"])

    overall_verdict = flags[0] if flags else "clean"

    return {
        "image_id":        image_id,
        "source":          source,
        "flagged":         len(flags) > 0,
        "verdict":         overall_verdict,
        "all_flags":       flags,
        "ai_check":        ai_result,
        "duplicate_check": phash_result,
        "exif_check":      exif_result,
    }


async def full_image_analysis_url(url: str, image_id: str,
                                   source: str = "",
                                   ai_detector=None) -> dict:
    """Download image from URL then run full analysis."""
    if not url:
        return {"flagged": False, "verdict": "no_image", "image_id": image_id}
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(
                url,
                headers={"User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 Chrome/122.0 Safari/537.36"
                )},
                follow_redirects=True,
            )
            resp.raise_for_status()
            image_bytes = resp.content
    except Exception as e:
        return {
            "flagged": False, "verdict": "fetch_failed",
            "image_id": image_id, "error": str(e),
        }
    return full_image_analysis(image_bytes, image_id, source, ai_detector)
