"""DecisionVersion ORM model."""
import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, Float, ForeignKey, Integer, JSON, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.database import Base


class VersionStatus(str, enum.Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class DecisionVersion(Base):
    __tablename__ = "decision_versions"

    version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    application_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("applications.application_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    parent_version: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Feature snapshot that produced this version
    modified_features: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    # Risk outputs
    risk_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    interest_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    approved_limit: Mapped[float | None] = mapped_column(Float, nullable=True)
    risk_grade: Mapped[str | None] = mapped_column(String(20), nullable=True)

    # Full structured output
    full_risk_output: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    feature_snapshot: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    weight_config_snapshot: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    status: Mapped[VersionStatus] = mapped_column(
        Enum(VersionStatus),
        default=VersionStatus.PENDING,
        nullable=False,
    )
    created_by: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    application: Mapped["Application"] = relationship(  # noqa: F821
        "Application", back_populates="decision_versions"
    )

    def __repr__(self) -> str:
        return (
            f"<DecisionVersion v{self.version_number} "
            f"app={self.application_id} status={self.status}>"
        )
