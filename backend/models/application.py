"""Application ORM model."""
import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, Enum, Float, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import ARRAY, JSON, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.database import Base


class ApplicationStatus(str, enum.Enum):
    INITIALIZED = "INITIALIZED"
    PROCESSING = "PROCESSING"
    AWAITING_HITL = "AWAITING_HITL"
    SCORED = "SCORED"
    UNDER_REVIEW = "UNDER_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    FAILED = "FAILED"


class AnalysisProgressStage(str, enum.Enum):
    DOCUMENT_DETECTION = "DOCUMENT_DETECTION"
    EXTRACTION = "EXTRACTION"
    VALIDATION = "VALIDATION"
    RESEARCH = "RESEARCH"
    QUALITATIVE = "QUALITATIVE"
    FEATURE_ENGINEERING = "FEATURE_ENGINEERING"
    SCORING = "SCORING"
    CAM_GENERATION = "CAM_GENERATION"
    COMPLETE = "COMPLETE"
    FAILED = "FAILED"


class Application(Base):
    __tablename__ = "applications"

    application_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        index=True,
    )
    company_name: Mapped[str] = mapped_column(String(255), nullable=False)
    created_by: Mapped[str] = mapped_column(String(255), nullable=False)

    # ── New fields ───────────────────────────────────────────────────────────
    pan_number: Mapped[str | None] = mapped_column(String(20), nullable=True)
    contact_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    requested_loan_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    loan_purpose: Mapped[str | None] = mapped_column(String(500), nullable=True)
    document_paths: Mapped[list | None] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    status: Mapped[ApplicationStatus] = mapped_column(
        Enum(ApplicationStatus),
        default=ApplicationStatus.INITIALIZED,
        nullable=False,
        index=True,
    )
    active_version: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Thread ID mirrors application_id (LangGraph thread)
    thread_id: Mapped[str] = mapped_column(String(36), nullable=False)

    # HITL
    hitl_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Progress tracking for frontend polling
    analysis_progress_stage: Mapped[AnalysisProgressStage | None] = mapped_column(
        Enum(AnalysisProgressStage), nullable=True
    )

    # Relationships
    decision_versions: Mapped[list["DecisionVersion"]] = relationship(  # noqa: F821
        "DecisionVersion", back_populates="application", lazy="select"
    )
    agent_step_logs: Mapped[list["AgentStepLog"]] = relationship(  # noqa: F821
        "AgentStepLog", back_populates="application", lazy="select"
    )
    risk_features: Mapped[list["RiskFeature"]] = relationship(  # noqa: F821
        "RiskFeature", back_populates="application", lazy="select"
    )
    chat_messages: Mapped[list["ChatMessage"]] = relationship(  # noqa: F821
        "ChatMessage", back_populates="application", lazy="select"
    )

    def __repr__(self) -> str:
        return (
            f"<Application id={self.application_id} "
            f"company='{self.company_name}' status={self.status}>"
        )
