from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from enum import Enum
from datetime import datetime

class TrustLevel(str, Enum):
    HIGH="high"; MEDIUM="medium"; LOW="low"
class ModerationStatus(str, Enum):
    PENDING="pending"; APPROVED="approved"; REJECTED="rejected"; ESCALATED="escalated"

# Auth
class RegisterRequest(BaseModel):
    email: str; password: str = Field(..., min_length=6); name: str
class LoginRequest(BaseModel):
    email: str; password: str
class OTPRequest(BaseModel):
    email: str
class OTPVerifyRequest(BaseModel):
    email: str; otp: str
class ResetPasswordRequest(BaseModel):
    email: str; new_password: str = Field(..., min_length=6)

# Workspace
class WorkspaceCreate(BaseModel):
    name: str; description: str = ""
class RatingSubmit(BaseModel):
    rating: int = Field(..., ge=1, le=5); comment: str = ""

# Analysis
class ReviewInput(BaseModel):
    text:        str   = Field(..., min_length=3, max_length=5000)
    rating:      float = Field(3.0, ge=1.0, le=5.0)
    image_url:   Optional[str] = None
    reviewer_id: Optional[str] = None
    source:      Optional[str] = "manual"

class FakeReviewResult(BaseModel):
    is_fake:    bool
    fake_score: float
    real_score: float
    label:      str
    model_used: str   # includes triggered rule signals e.g. "BERT+rules[exclamation_burst,generic_praise]"

class AbuseResult(BaseModel):
    is_abusive:  bool
    abuse_score: float
    severity:    str
    categories:  Dict[str, float]
    model_used:  str

class AIImageResult(BaseModel):
    is_ai_generated: bool
    ai_score:        float
    real_score:      float
    label:           str
    model_used:      str

class TrustScore(BaseModel):
    score:          float
    level:          TrustLevel
    fake_risk:      float
    abuse_risk:     float
    image_risk:     float
    recommendation: str

class Explanation(BaseModel):
    summary:      str
    fake_reason:  str
    abuse_reason: str
    overall:      str

class FullAnalysisResponse(BaseModel):
    review_id:   str
    analyzed_at: datetime
    source:      str = "manual"
    text:        str = ""
    fake_review: FakeReviewResult
    abuse:       AbuseResult
    image:       Optional[AIImageResult] = None
    trust:       TrustScore
    explanation: Optional[Explanation]  = None
    status:      ModerationStatus       = ModerationStatus.PENDING

# Scraper — max 500 items
class ScrapeRequest(BaseModel):
    url:          str
    workspace_id: Optional[str] = None
    max_items:    int = Field(20, ge=1, le=500)   # ← up to 500

class ScrapeItem(BaseModel):
    source:     str
    author:     str            = ""
    text:       str
    rating:     Optional[float] = None
    image_url:  Optional[str]   = None    # image attached to review
    copy_paste: bool            = False   # copy-paste / near-duplicate detected
    dup_count:  int             = 1       # how many times this exact text appeared
    analysis:   Optional[FullAnalysisResponse] = None

class ScrapeResponse(BaseModel):
    platform: str
    url:      str
    total:    int
    items:    List[ScrapeItem]
    summary:  Dict[str, Any] = {}

# Moderation
class ModerationAction(BaseModel):
    review_id: str
    action:    ModerationStatus
    moderator: str          = "admin"
    reason:    Optional[str] = None

class StatsResponse(BaseModel):
    total_analyzed:    int
    pending:           int
    approved:          int
    rejected:          int
    escalated:         int
    avg_trust_score:   float
    fake_detected:     int
    abuse_detected:    int
    ai_image_detected: int
