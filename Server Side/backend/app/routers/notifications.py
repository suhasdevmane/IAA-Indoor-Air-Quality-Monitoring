"""Notification & ranking API endpoints."""

from typing import List
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Home, Notification, HomeRanking
from app.schemas import NotificationOut, RankingOut

router = APIRouter(prefix="/api", tags=["Notifications & Rankings"])


# ── Notifications ─────────────────────────────────────────

@router.get("/notifications/{device_id}", response_model=List[NotificationOut])
async def get_notifications(
    device_id: str,
    unread_only: bool = Query(False),
    limit: int = Query(50, le=200),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Home).where(Home.device_id == device_id))
    home = result.scalar_one_or_none()
    if not home:
        raise HTTPException(404, "Home not found")

    q = select(Notification).where(Notification.home_id == home.id)
    if unread_only:
        q = q.where(Notification.is_read == False)
    q = q.order_by(Notification.created_at.desc()).limit(limit)
    rows = await db.execute(q)
    return rows.scalars().all()


@router.patch("/notifications/{notification_id}/read")
async def mark_notification_read(
    notification_id: int,
    db: AsyncSession = Depends(get_db),
):
    await db.execute(
        update(Notification)
        .where(Notification.id == notification_id)
        .values(is_read=True, read_at=datetime.utcnow())
    )
    await db.commit()
    return {"ok": True}


# ── Rankings ──────────────────────────────────────────────

@router.get("/rankings/device/{device_id}")
async def get_device_ranking(
    device_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get ranking for a specific device, plus the full leaderboard."""
    result = await db.execute(select(Home).where(Home.device_id == device_id))
    home = result.scalar_one_or_none()
    if not home:
        raise HTTPException(404, "Home not found")

    # Get the most recent DAILY ranking for this home
    q = (
        select(HomeRanking)
        .where(
            HomeRanking.home_id == home.id,
            HomeRanking.period_type == "DAILY",
        )
        .order_by(HomeRanking.period_start.desc())
        .limit(1)
    )
    row = await db.execute(q)
    ranking = row.scalar_one_or_none()

    if not ranking:
        return {"has_ranking": False, "device_id": device_id, "home_name": home.home_name}

    # Full leaderboard for the same period
    lb_q = (
        select(
            HomeRanking.home_id,
            Home.home_name,
            HomeRanking.overall_score,
            HomeRanking.rank_position,
            HomeRanking.total_homes,
            HomeRanking.air_quality_score,
            HomeRanking.humidity_score,
            HomeRanking.ventilation_score,
            HomeRanking.temperature_score,
        )
        .join(Home, Home.id == HomeRanking.home_id)
        .where(
            HomeRanking.period_type == ranking.period_type,
            HomeRanking.period_start == ranking.period_start,
        )
        .order_by(HomeRanking.rank_position)
        .limit(50)
    )
    lb_rows = await db.execute(lb_q)
    leaderboard = [
        {
            "home_id": r.home_id,
            "home_name": r.home_name,
            "overall_score": r.overall_score,
            "rank_position": r.rank_position,
            "air_quality_score": r.air_quality_score,
            "humidity_score": r.humidity_score,
            "ventilation_score": r.ventilation_score,
            "temperature_score": r.temperature_score,
        }
        for r in lb_rows
    ]

    return {
        "has_ranking": True,
        "device_id": device_id,
        "home_name": home.home_name,
        "home_id": home.id,
        "rank_position": ranking.rank_position,
        "total_homes": ranking.total_homes,
        "overall_score": ranking.overall_score,
        "air_quality_score": ranking.air_quality_score,
        "humidity_score": ranking.humidity_score,
        "ventilation_score": ranking.ventilation_score,
        "temperature_score": ranking.temperature_score,
        "period_type": ranking.period_type,
        "period_start": str(ranking.period_start),
        "leaderboard": leaderboard,
    }


@router.get("/rankings/{period_type}", response_model=List[RankingOut])
async def get_rankings(
    period_type: str,
    db: AsyncSession = Depends(get_db),
):
    """Get the latest home rankings for DAILY, WEEKLY, or MONTHLY."""
    period_type = period_type.upper()
    if period_type not in ("DAILY", "WEEKLY", "MONTHLY"):
        raise HTTPException(400, "period_type must be DAILY, WEEKLY, or MONTHLY")

    # Get the most recent period_start for this period type
    sub = (
        select(HomeRanking.period_start)
        .where(HomeRanking.period_type == period_type)
        .order_by(HomeRanking.period_start.desc())
        .limit(1)
    )
    latest = await db.execute(sub)
    latest_date = latest.scalar_one_or_none()
    if not latest_date:
        return []

    q = (
        select(
            HomeRanking.home_id,
            Home.home_name,
            HomeRanking.period_type,
            HomeRanking.period_start,
            HomeRanking.overall_score,
            HomeRanking.rank_position,
            HomeRanking.total_homes,
            HomeRanking.air_quality_score,
            HomeRanking.humidity_score,
            HomeRanking.ventilation_score,
            HomeRanking.temperature_score,
        )
        .join(Home, Home.id == HomeRanking.home_id)
        .where(
            HomeRanking.period_type == period_type,
            HomeRanking.period_start == latest_date,
        )
        .order_by(HomeRanking.rank_position)
    )
    rows = await db.execute(q)
    return [
        RankingOut(
            home_id=r.home_id, home_name=r.home_name,
            period_type=r.period_type, period_start=r.period_start,
            overall_score=r.overall_score, rank_position=r.rank_position,
            total_homes=r.total_homes, air_quality_score=r.air_quality_score,
            humidity_score=r.humidity_score, ventilation_score=r.ventilation_score,
            temperature_score=r.temperature_score,
        )
        for r in rows
    ]
