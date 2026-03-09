"""
Add missing fields to applications table: pan_number, contact_email,
requested_loan_amount, loan_purpose, document_paths.
Also add QUALITATIVE to analysisprogressstage enum.

Revision ID: 002_add_application_fields
Revises: 001_initial
Create Date: 2026-03-05
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from alembic import op

revision: str = "002_add_application_fields"
down_revision: Union[str, None] = "001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add new columns to applications
    op.add_column("applications", sa.Column("pan_number", sa.String(20), nullable=True))
    op.add_column("applications", sa.Column("contact_email", sa.String(255), nullable=True))
    op.add_column("applications", sa.Column("requested_loan_amount", sa.Float, nullable=True))
    op.add_column("applications", sa.Column("loan_purpose", sa.String(500), nullable=True))
    op.add_column("applications", sa.Column("document_paths", postgresql.JSON, nullable=True))

    # Add QUALITATIVE to the progress stage enum (if not already present)
    op.execute("ALTER TYPE analysisprogressstage ADD VALUE IF NOT EXISTS 'QUALITATIVE'")


def downgrade() -> None:
    op.drop_column("applications", "document_paths")
    op.drop_column("applications", "loan_purpose")
    op.drop_column("applications", "requested_loan_amount")
    op.drop_column("applications", "contact_email")
    op.drop_column("applications", "pan_number")
    # Note: PostgreSQL does not support DROP VALUE from an enum.
