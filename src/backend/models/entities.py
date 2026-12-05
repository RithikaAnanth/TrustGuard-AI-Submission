import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database.base import Base


class AnalysisStatus(str, enum.Enum):
    pending = "pending"
    completed = "completed"
    failed = "failed"
    partial = "partial"


class Severity(str, enum.Enum):
    critical = "critical"
    high = "high"
    medium = "medium"
    low = "low"


class ReviewStatus(str, enum.Enum):
    needs_review = "needs_review"
    confirmed = "confirmed"
    false_positive = "false_positive"


class Call(Base):
    __tablename__ = "calls"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    call_id: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    agent_id: Mapped[str] = mapped_column(String(128), index=True)
    call_timestamp: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    transcript: Mapped[str] = mapped_column(Text)
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    customer_identifier: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[AnalysisStatus] = mapped_column(Enum(AnalysisStatus), default=AnalysisStatus.pending, index=True)
    is_flagged: Mapped[bool] = mapped_column(Boolean, default=False)
    analysis_timestamp: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    analysis_error: Mapped[str | None] = mapped_column(Text, nullable=True)

    violations: Mapped[list["Violation"]] = relationship(back_populates="call", cascade="all, delete-orphan")


class Policy(Base):
    __tablename__ = "policies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    description: Mapped[str] = mapped_column(Text)
    rules: Mapped[str] = mapped_column(Text, default="[]")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    violations: Mapped[list["Violation"]] = relationship(back_populates="policy")


class Violation(Base):
    __tablename__ = "violations"
    __table_args__ = (
        UniqueConstraint("call_id", "policy_id", "category", "excerpt", name="uq_violation"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    call_id: Mapped[int] = mapped_column(ForeignKey("calls.id", ondelete="CASCADE"), index=True)
    policy_id: Mapped[int] = mapped_column(ForeignKey("policies.id", ondelete="RESTRICT"), index=True)
    category: Mapped[str] = mapped_column(String(128), index=True)
    severity: Mapped[Severity] = mapped_column(Enum(Severity), index=True)
    confidence: Mapped[float] = mapped_column(Float)
    explanation: Mapped[str] = mapped_column(Text)
    excerpt: Mapped[str] = mapped_column(Text)
    detection_method: Mapped[str] = mapped_column(String(32))
    active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)

    call: Mapped["Call"] = relationship(back_populates="violations")
    policy: Mapped["Policy"] = relationship(back_populates="violations")
    reviews: Mapped[list["Review"]] = relationship(back_populates="violation", cascade="all, delete-orphan")


class Review(Base):
    __tablename__ = "reviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    violation_id: Mapped[int] = mapped_column(ForeignKey("violations.id", ondelete="CASCADE"), index=True)
    status: Mapped[ReviewStatus] = mapped_column(Enum(ReviewStatus), index=True)
    comments: Mapped[str] = mapped_column(Text, default="")
    reviewer: Mapped[str] = mapped_column(String(128), default="administrator")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    violation: Mapped["Violation"] = relationship(back_populates="reviews")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    call_id: Mapped[int | None] = mapped_column(ForeignKey("calls.id", ondelete="SET NULL"), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(128), index=True)
    details: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
