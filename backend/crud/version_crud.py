"""CRUD operations for DecisionVersion model."""
from __future__ import annotations

import uuid
from typing import Optional, Sequence

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from models.decision_version import DecisionVersion, VersionStatus
from schemas.decision_version import DecisionVersionCreate


async def create_version(
    db: AsyncSession, data: DecisionVersionCreate
) -> DecisionVersion:
    version = DecisionVersion(
        application_id=data.application_id,
        version_number=data.version_number,
        parent_version=data.parent_version,
        modified_features=data.modified_features,
        risk_score=data.risk_score,
        interest_rate=data.interest_rate,
        approved_limit=data.approved_limit,
        risk_grade=data.risk_grade,
        full_risk_output=data.full_risk_output,
        feature_snapshot=data.feature_snapshot,
        weight_config_snapshot=data.weight_config_snapshot,
        status=VersionStatus.PENDING,
        created_by=data.created_by,
    )
    db.add(version)
    await db.flush()
    await db.refresh(version)
    return version


async def get_version(
    db: AsyncSession, application_id: uuid.UUID, version_number: int
) -> Optional[DecisionVersion]:
    result = await db.execute(
        select(DecisionVersion).where(
            DecisionVersion.application_id == application_id,
            DecisionVersion.version_number == version_number,
        )
    )
    return result.scalar_one_or_none()


async def get_version_by_id(
    db: AsyncSession, version_id: uuid.UUID
) -> Optional[DecisionVersion]:
    result = await db.execute(
        select(DecisionVersion).where(DecisionVersion.version_id == version_id)
    )
    return result.scalar_one_or_none()


async def list_versions(
    db: AsyncSession, application_id: uuid.UUID
) -> Sequence[DecisionVersion]:
    result = await db.execute(
        select(DecisionVersion)
        .where(DecisionVersion.application_id == application_id)
        .order_by(DecisionVersion.version_number.asc())
    )
    return result.scalars().all()


async def approve_version(
    db: AsyncSession, application_id: uuid.UUID, version_number: int
) -> Optional[DecisionVersion]:
    await db.execute(
        update(DecisionVersion)
        .where(
            DecisionVersion.application_id == application_id,
            DecisionVersion.version_number == version_number,
        )
        .values(status=VersionStatus.APPROVED)
    )
    await db.flush()
    return await get_version(db, application_id, version_number)


async def reject_version(
    db: AsyncSession, application_id: uuid.UUID, version_number: int
) -> Optional[DecisionVersion]:
    await db.execute(
        update(DecisionVersion)
        .where(
            DecisionVersion.application_id == application_id,
            DecisionVersion.version_number == version_number,
        )
        .values(status=VersionStatus.REJECTED)
    )
    await db.flush()
    return await get_version(db, application_id, version_number)


async def get_next_version_number(
    db: AsyncSession, application_id: uuid.UUID
) -> int:
    """Return the next sequential version number for an application."""
    from sqlalchemy import func
    result = await db.execute(
        select(func.max(DecisionVersion.version_number)).where(
            DecisionVersion.application_id == application_id
        )
    )
    current_max = result.scalar_one_or_none()
    return (current_max or 0) + 1
