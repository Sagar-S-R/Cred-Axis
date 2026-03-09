"""
Initial migration — creates all CredAxis tables.

Revision ID: 001_initial
Revises: 
Create Date: 2026-03-02
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from alembic import op

revision: str = "001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── applications ────────────────────────────────────────────────────────
    op.create_table(
        "applications",
        sa.Column("application_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("company_name", sa.String(255), nullable=False),
        sa.Column("created_by", sa.String(255), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Enum(
                "INITIALIZED", "PROCESSING", "AWAITING_HITL", "SCORED",
                "UNDER_REVIEW", "APPROVED", "REJECTED", "FAILED",
                name="applicationstatus",
            ),
            nullable=False,
            server_default="INITIALIZED",
        ),
        sa.Column("active_version", sa.Integer, nullable=True),
        sa.Column("thread_id", sa.String(36), nullable=False),
        sa.Column("hitl_reason", sa.Text, nullable=True),
        sa.Column(
            "analysis_progress_stage",
            sa.Enum(
                "DOCUMENT_DETECTION", "EXTRACTION", "VALIDATION", "RESEARCH",
                "FEATURE_ENGINEERING", "SCORING", "CAM_GENERATION", "COMPLETE", "FAILED",
                name="analysisprogressstage",
            ),
            nullable=True,
        ),
    )
    op.create_index("ix_applications_application_id", "applications", ["application_id"])
    op.create_index("ix_applications_status", "applications", ["status"])

    # ── decision_versions ────────────────────────────────────────────────────
    op.create_table(
        "decision_versions",
        sa.Column("version_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("application_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("applications.application_id", ondelete="CASCADE"), nullable=False),
        sa.Column("version_number", sa.Integer, nullable=False),
        sa.Column("parent_version", sa.Integer, nullable=True),
        sa.Column("modified_features", postgresql.JSON, nullable=True),
        sa.Column("risk_score", sa.Float, nullable=True),
        sa.Column("interest_rate", sa.Float, nullable=True),
        sa.Column("approved_limit", sa.Float, nullable=True),
        sa.Column("risk_grade", sa.String(20), nullable=True),
        sa.Column("full_risk_output", postgresql.JSON, nullable=True),
        sa.Column("feature_snapshot", postgresql.JSON, nullable=True),
        sa.Column("weight_config_snapshot", postgresql.JSON, nullable=True),
        sa.Column(
            "status",
            sa.Enum("PENDING", "APPROVED", "REJECTED", name="versionstatus"),
            nullable=False,
            server_default="PENDING",
        ),
        sa.Column("created_by", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_decision_versions_application_id", "decision_versions", ["application_id"])
    op.create_index("ix_decision_versions_version_number", "decision_versions", ["version_number"])

    # ── agent_step_logs ──────────────────────────────────────────────────────
    op.create_table(
        "agent_step_logs",
        sa.Column("step_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("application_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("applications.application_id", ondelete="CASCADE"), nullable=False),
        sa.Column("version_number", sa.Integer, nullable=True),
        sa.Column("agent_name", sa.String(100), nullable=False),
        sa.Column("input_snapshot", postgresql.JSON, nullable=True),
        sa.Column("output_snapshot", postgresql.JSON, nullable=True),
        sa.Column("confidence_score", sa.Float, nullable=True),
        sa.Column("requires_human", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("execution_time_ms", sa.Integer, nullable=True),
        sa.Column("error_message", sa.String(2000), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_agent_step_logs_application_id", "agent_step_logs", ["application_id"])

    # ── risk_features ────────────────────────────────────────────────────────
    op.create_table(
        "risk_features",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("application_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("applications.application_id", ondelete="CASCADE"), nullable=False),
        sa.Column("version_number", sa.Integer, nullable=False),
        sa.Column("feature_name", sa.String(255), nullable=False),
        sa.Column("value", postgresql.JSON, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_risk_features_application_id", "risk_features", ["application_id"])
    op.create_index("ix_risk_features_version_number", "risk_features", ["version_number"])

    # ── chat_messages ────────────────────────────────────────────────────────
    op.create_table(
        "chat_messages",
        sa.Column("message_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("application_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("applications.application_id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "role",
            sa.Enum("OFFICER", "SYSTEM", name="chatrole"),
            nullable=False,
            server_default="OFFICER",
        ),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.create_index("ix_chat_messages_application_id", "chat_messages", ["application_id"])


def downgrade() -> None:
    op.drop_table("chat_messages")
    op.drop_table("risk_features")
    op.drop_table("agent_step_logs")
    op.drop_table("decision_versions")
    op.drop_table("applications")
    op.execute("DROP TYPE IF EXISTS applicationstatus")
    op.execute("DROP TYPE IF EXISTS analysisprogressstage")
    op.execute("DROP TYPE IF EXISTS versionstatus")
    op.execute("DROP TYPE IF EXISTS chatrole")
