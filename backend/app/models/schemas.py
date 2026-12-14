import re
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator

JOB_ID_REGEX = re.compile(r"^[a-f0-9]{12}$")


def validate_job_id(v: str) -> str:
    if not isinstance(v, str) or not JOB_ID_REGEX.match(v):
        raise ValueError("Invalid job_id: must be exactly 12 lowercase hexadecimal characters.")
    return v


def validate_speed_range(v: float) -> float:
    if isinstance(v, bool):
        raise ValueError("Speed must be numeric between 0.25 and 4.0.")
    val = float(v)
    if val < 0.25 or val > 4.0:
        raise ValueError("Speed must be between 0.25 and 4.0.")
    return round(val, 2)


class UploadResponse(BaseModel):
    job_id: str
    filename: str
    kind: Literal["video", "audio", "document", "text"]
    size_mb: float
    duration: Optional[float] = None
    message: str


class UploadUrlRequest(BaseModel):
    url: str


class ProcessRequest(BaseModel):
    job_id: str
    platforms: List[str] = Field(
        default_factory=lambda: ["instagram", "youtube", "facebook", "x", "snapchat", "linkedin"]
    )
    purpose: Literal["general", "educational"] = "general"
    tone: Literal["educational", "genz", "professional", "funny", "storytelling", "inspirational"] = "educational"
    language: Literal["english", "hinglish", "hindi"] = "english"
    max_clips: int = Field(default=5, ge=1, le=15)
    min_clip_seconds: int = Field(default=15, ge=3, le=180)
    max_clip_seconds: int = Field(default=60, ge=10, le=300)
    reframe: Literal["blur", "crop"] = "blur"
    default_speed: float = Field(default=1.0, ge=0.25, le=4.0)
    platform_speeds: Dict[str, float] = Field(default_factory=dict)
    preserve_pitch: bool = True

    @field_validator("job_id")
    @classmethod
    def check_job_id(cls, v: str) -> str:
        return validate_job_id(v)

    @field_validator("platform_speeds")
    @classmethod
    def check_platform_speeds(cls, v: Dict[str, float]) -> Dict[str, float]:
        return {k: validate_speed_range(val) for k, val in v.items()}


class SpeedRequest(BaseModel):
    job_id: str
    clip_id: Optional[str] = "original"
    platform: Optional[str] = None
    speed: float
    preserve_pitch: bool = True

    @field_validator("job_id")
    @classmethod
    def check_job_id(cls, v: str) -> str:
        return validate_job_id(v)

    @field_validator("speed")
    @classmethod
    def check_speed(cls, v: float) -> float:
        return validate_speed_range(v)


class RegenerateClipsRequest(BaseModel):
    job_id: str
    min_clip_seconds: int = Field(default=15, ge=3, le=180)
    max_clip_seconds: int = Field(default=60, ge=10, le=300)
    max_clips: int = Field(default=10, ge=1, le=15)
    topic_filter: List[str] = Field(default_factory=list)
    platforms: Optional[List[str]] = None
    reframe: Optional[Literal["blur", "crop"]] = None
    tone: Optional[str] = None
    language: Optional[str] = None
    platform_speeds: Optional[Dict[str, float]] = None
    preserve_pitch: Optional[bool] = None

    @field_validator("job_id")
    @classmethod
    def check_job_id(cls, v: str) -> str:
        return validate_job_id(v)


class AnalyzeRetryRequest(BaseModel):
    job_id: str
    purpose: Optional[Literal["general", "educational"]] = None
    tone: Optional[str] = None
    language: Optional[str] = None
    min_clip_seconds: Optional[int] = Field(default=None, ge=3, le=180)
    max_clip_seconds: Optional[int] = Field(default=None, ge=10, le=300)
    max_clips: Optional[int] = Field(default=None, ge=1, le=15)

    @field_validator("job_id")
    @classmethod
    def check_job_id(cls, v: str) -> str:
        return validate_job_id(v)


class TranscriptSegment(BaseModel):
    start: float
    end: float
    text: str


class ClipPlatformContent(BaseModel):
    title: str
    caption: str
    hashtags: List[str]
    description: Optional[str] = None
    text: str
    char_limit: Optional[int] = None


class ClipPlatformMedia(BaseModel):
    url: str
    download: str
    type: str
    width: int
    height: int
    duration: float
    speed: float = 1.0
    original_duration: float = 0.0
    adjusted_duration: float = 0.0
    preserve_pitch: bool = True
    speed_processed: bool = False
    av_sync_diff: float = 0.0
    trimmed: bool = False
    error: Optional[str] = None


class ClipPlatformData(BaseModel):
    label: str
    emoji: str
    aspect: str
    best_time: str
    tip: str
    content: ClipPlatformContent
    media: Optional[ClipPlatformMedia] = None


class ClipResult(BaseModel):
    id: str
    topic: str
    subtopic: str = ""
    title: str
    hook: str
    keywords: List[str] = Field(default_factory=list)
    hashtags: List[str] = Field(default_factory=list)
    key_points: List[str] = Field(default_factory=list)
    importance: float = 0.8
    confidence: float = 0.85
    score: float = 0.8
    reason: str = ""
    quality_breakdown: Dict[str, float] = Field(default_factory=dict)
    start: float
    end: float
    duration: float
    original_duration: float = 0.0
    adjusted_duration: float = 0.0
    speed: float = 1.0
    preserve_pitch: bool = True
    speed_processed: bool = False
    carousel: List[str] = Field(default_factory=list)
    thumbnail: Optional[str] = None
    srt: Optional[str] = None
    audio: Optional[str] = None
    platforms: Dict[str, ClipPlatformData] = Field(default_factory=dict)


class SeoData(BaseModel):
    title: str
    meta_description: str
    keywords: List[str] = Field(default_factory=list)


class ExtrasData(BaseModel):
    blog: str = ""
    x_thread: List[str] = Field(default_factory=list)
    linkedin_post: str = ""
    seo: SeoData = Field(default_factory=lambda: SeoData(title="", meta_description="", keywords=[]))
    youtube_chapters: List[str] = Field(default_factory=list)
    study_quiz: Optional[List[Dict[str, Any]]] = Field(default_factory=list)
    key_takeaways: Optional[List[str]] = Field(default_factory=list)
    viral_hook_matrix: Optional[List[Dict[str, Any]]] = Field(default_factory=list)
    newsletter_edition: Optional[str] = ""


class UpdateClipContentRequest(BaseModel):
    title: Optional[str] = None
    caption: Optional[str] = None
    hashtags: Optional[List[str]] = None


class JobRecord(BaseModel):
    job_id: str
    kind: Literal["video", "audio", "document", "text"]
    filename: str
    filepath: str
    source_url: Optional[str] = None
    status: Literal["pending", "processing", "completed", "failed"] = "pending"
    stage: str = "uploaded"
    progress: int = 0
    message: str = "Ready to process"
    error: Optional[str] = None
    warning: Optional[str] = None
    ai_provider: str = "mock"
    ai_model: Optional[str] = None
    ai_status: str = "heuristic_fallback"
    speech_detected: bool = True
    created_at: str
    updated_at: str
    metadata: Dict[str, Any] = Field(default_factory=dict)
    pipeline_config: Dict[str, Any] = Field(default_factory=dict)
    transcript: List[TranscriptSegment] = Field(default_factory=list)
    scenes: List[float] = Field(default_factory=list)
    topics: List[Dict[str, Any]] = Field(default_factory=list)
    summary: Optional[str] = None
    keywords: List[str] = Field(default_factory=list)
    clips: List[ClipResult] = Field(default_factory=list)
    extras: Optional[ExtrasData] = None
    speed_settings: Dict[str, Any] = Field(default_factory=dict)
    original_speed_outputs: Dict[str, Any] = Field(default_factory=dict)
    processing_errors: List[str] = Field(default_factory=list)


class PlatformSpec(BaseModel):
    id: str
    label: str
    emoji: str
    aspect: str
    width: int
    height: int
    max_seconds: int
    caption_limit: Optional[int] = None
    title_limit: Optional[int] = None
    post_limit: Optional[int] = None
    hashtag_limit: int
    best_times: List[str]
    tip: str


class PlatformsResponse(BaseModel):
    platforms: List[PlatformSpec]
    ai_enabled: bool
    provider: str
