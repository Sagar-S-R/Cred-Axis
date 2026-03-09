"""CRUD for RiskFeature."""
from __future__ import annotations

import uuid
from typing import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.risk_feature import RiskFeature


async def bulk_create_risk_features(
    db: AsyncSession,
    application_id: uuid.UUID,
    version_number: int,
    features: dict,
) -> Sequence[RiskFeature]:
    """Persist a dict of feature_name → value as individual RiskFeature rows."""
    records = []
    for name, val in features.items():
        rf = RiskFeature(
            application_id=application_id,
            version_number=version_number,
            feature_name=name,
            value={"v": val} if not isinstance(val, dict) else val,
        )
        db.add(rf)
        records.append(rf)
    await db.flush()
    return records


async def list_risk_features(
    db: AsyncSession,
    application_id: uuid.UUID,
    version_number: int | None = None,
) -> Sequence[RiskFeature]:
    stmt = select(RiskFeature).where(RiskFeature.application_id == application_id)
    if version_number is not None:
        stmt = stmt.where(RiskFeature.version_number == version_number)
    stmt = stmt.order_by(RiskFeature.version_number.asc(), RiskFeature.feature_name.asc())
    result = await db.execute(stmt)
    return result.scalars().all()
