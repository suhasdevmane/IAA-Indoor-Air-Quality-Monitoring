"""Analysis & mould risk API endpoints."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Home, MouldAssessment
from app.schemas import MouldAssessmentOut
from app.mould_analysis import run_assessment_for_home

router = APIRouter(prefix="/api/analysis", tags=["Analysis"])


@router.post("/{device_id}/mould-risk")
async def trigger_mould_assessment(
    device_id: str,
    hours: int = Query(24, ge=1, le=720),
    db: AsyncSession = Depends(get_db),
):
    """Run a mould/damp risk assessment for a home over the last N hours."""
    result = await db.execute(select(Home).where(Home.device_id == device_id))
    home = result.scalar_one_or_none()
    if not home:
        raise HTTPException(404, "Home not found")
    return await run_assessment_for_home(db, home.id, home.device_id, period_hours=hours)


@router.get("/{device_id}/mould-history", response_model=List[MouldAssessmentOut])
async def get_mould_history(
    device_id: str,
    limit: int = Query(30, le=365),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Home).where(Home.device_id == device_id))
    home = result.scalar_one_or_none()
    if not home:
        raise HTTPException(404, "Home not found")

    q = (
        select(MouldAssessment)
        .where(MouldAssessment.home_id == home.id)
        .order_by(MouldAssessment.assessed_at.desc())
        .limit(limit)
    )
    rows = await db.execute(q)
    return rows.scalars().all()
