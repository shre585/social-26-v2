from sqlalchemy import Boolean, Column, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship
from app.database import Base


class JobORM(Base):
    """Persistent job metadata, pipeline status, and full JSON payload."""

    __tablename__ = "jobs"

    job_id = Column(String(12), primary_key=True, index=True)
    filename = Column(String(255), nullable=False)
    kind = Column(String(32), nullable=False)
    purpose = Column(String(32), default="general", nullable=False)
    status = Column(String(32), default="pending", nullable=False, index=True)
    stage = Column(String(64), default="uploaded", nullable=False)
    progress = Column(Integer, default=0, nullable=False)
    message = Column(Text, default="", nullable=False)
    error = Column(Text, nullable=True)
    warning = Column(Text, nullable=True)
    ai_provider = Column(String(32), default="mock", nullable=False)
    ai_model = Column(String(128), nullable=True)
    ai_status = Column(String(32), default="pending", nullable=False)
    clip_count = Column(Integer, default=0, nullable=False)
    duration = Column(Float, default=0.0, nullable=False)
    created_at = Column(String(64), nullable=False, index=True)
    updated_at = Column(String(64), nullable=False)
    data_json = Column(Text, nullable=False)

    clips = relationship("ClipORM", back_populates="job", cascade="all, delete-orphan")


class ClipORM(Base):
    """Normalized child table tracking extracted clips and playback speeds."""

    __tablename__ = "clips"
    __table_args__ = (
        UniqueConstraint("job_id", "clip_id", name="uq_job_clip"),
        Index("idx_clips_job_id", "job_id"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    job_id = Column(String(12), ForeignKey("jobs.job_id", ondelete="CASCADE"), nullable=False)
    clip_id = Column(String(64), nullable=False)
    topic = Column(String(255), default="", nullable=False)
    subtopic = Column(String(255), default="", nullable=False)
    title = Column(String(255), default="", nullable=False)
    start_sec = Column(Float, default=0.0, nullable=False)
    end_sec = Column(Float, default=0.0, nullable=False)
    duration = Column(Float, default=0.0, nullable=False)
    speed = Column(Float, default=1.0, nullable=False)
    score = Column(Float, default=0.0, nullable=False)
    preserve_pitch = Column(Boolean, default=True, nullable=False)

    job = relationship("JobORM", back_populates="clips")
