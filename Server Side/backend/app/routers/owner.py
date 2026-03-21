"""Owner / admin API endpoints — fleet overview, maps, reports."""

from datetime import datetime, timedelta, date
from typing import List, Optional
import numpy as np
from pydantic import BaseModel, Field

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, update, or_, desc, asc
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Home, HourlySummary, DailySummary, MouldAssessment, Notification
from app.device_tables import get_readings_table

router = APIRouter(prefix="/api/owner", tags=["Owner"])


class AdminNotificationCreate(BaseModel):
    device_id: Optional[str] = None
    send_to_all: bool = False
    only_active: bool = True
    notification_type: str = Field(default="INFO")
    severity: str = Field(default="INFO")
    title: str = Field(min_length=3, max_length=256)
    message: str = Field(min_length=3, max_length=4000)


def _series_stats(values: list[Optional[float]]) -> dict:
    arr = np.array([v for v in values if v is not None], dtype=float)
    if arr.size == 0:
        return {
            "count": 0,
            "mean": None,
            "std": None,
            "min": None,
            "max": None,
            "trend_slope": 0.0,
            "anomaly_count": 0,
            "volatility": 0.0,
        }

    mean_v = float(np.mean(arr))
    std_v = float(np.std(arr)) if arr.size > 1 else 0.0
    slope = float(np.polyfit(np.arange(arr.size), arr, 1)[0]) if arr.size >= 3 else 0.0
    z = np.abs((arr - mean_v) / (std_v + 1e-6))
    anomaly_count = int(np.sum(z > 2.2)) if arr.size > 3 else 0
    volatility = float((std_v / (abs(mean_v) + 1e-6)) * 100.0)

    return {
        "count": int(arr.size),
        "mean": round(mean_v, 3),
        "std": round(std_v, 3),
        "min": round(float(np.min(arr)), 3),
        "max": round(float(np.max(arr)), 3),
        "trend_slope": round(slope, 6),
        "anomaly_count": anomaly_count,
        "volatility": round(volatility, 3),
    }


def _corr(xs: list[Optional[float]], ys: list[Optional[float]]) -> Optional[float]:
    pairs = [(x, y) for x, y in zip(xs, ys) if x is not None and y is not None]
    if len(pairs) < 3:
        return None
    xa = np.array([p[0] for p in pairs], dtype=float)
    ya = np.array([p[1] for p in pairs], dtype=float)
    if np.std(xa) < 1e-6 or np.std(ya) < 1e-6:
        return None
    return round(float(np.corrcoef(xa, ya)[0, 1]), 4)


async def _upsert_owner_alert(
    db: AsyncSession,
    home: Home,
    severity: str,
    title: str,
    message: str,
    lookback_hours: int = 6,
) -> bool:
    cutoff = datetime.utcnow() - timedelta(hours=lookback_hours)
    exists = await db.execute(
        select(Notification.id)
        .where(
            Notification.home_id == home.id,
            Notification.title == title,
            Notification.created_at >= cutoff,
        )
        .limit(1)
    )
    if exists.scalar_one_or_none():
        return False

    notif = Notification(
        home_id=home.id,
        notification_type="INFO",
        severity=severity,
        title=title,
        message=message,
        is_read=False,
    )
    db.add(notif)
    return True


# ── Fleet Overview ────────────────────────────────────────

@router.get("/dashboard")
async def fleet_dashboard(db: AsyncSession = Depends(get_db)):
    """High-level KPIs for the owner dashboard."""
    homes = await db.execute(select(Home))
    all_homes = homes.scalars().all()

    total = len(all_homes)
    active = sum(1 for h in all_homes if h.is_active)
    now = datetime.utcnow()

    online = 0
    offline_ids = []
    for h in all_homes:
        if h.last_seen_at and (now - h.last_seen_at).total_seconds() < 300:
            online += 1
        elif h.is_active:
            offline_ids.append(h.device_id)

    # Latest assessments — count by risk level
    risk_counts = {"LOW": 0, "MODERATE": 0, "HIGH": 0, "CRITICAL": 0}
    for h in all_homes:
        result = await db.execute(
            select(MouldAssessment.risk_level)
            .where(MouldAssessment.home_id == h.id)
            .order_by(MouldAssessment.assessed_at.desc())
            .limit(1)
        )
        level = result.scalar_one_or_none()
        if level:
            risk_counts[level] = risk_counts.get(level, 0) + 1

    # Unread notifications count
    unread = await db.execute(
        select(func.count(Notification.id)).where(Notification.is_read == False)
    )
    unread_count = unread.scalar()

    return {
        "total_devices": total,
        "active_devices": active,
        "online_devices": online,
        "offline_devices": offline_ids,
        "risk_distribution": {
            "low": risk_counts.get("LOW", 0),
            "moderate": risk_counts.get("MODERATE", 0),
            "high": risk_counts.get("HIGH", 0),
            "critical": risk_counts.get("CRITICAL", 0),
        },
        "unread_alerts": unread_count,
    }


# ── All Devices with status ──────────────────────────────

@router.get("/devices")
async def all_devices(
    q: Optional[str] = Query(None, description="Search by device_id/home_name/location"),
    status: str = Query("all", description="all|online|offline|active|inactive"),
    risk: str = Query("all", description="all|LOW|MODERATE|HIGH|CRITICAL"),
    sort_by: str = Query("registered_at", description="registered_at|last_seen_at|home_name|device_id"),
    sort_dir: str = Query("desc", description="asc|desc"),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    """List devices with online status and latest risk, with filtering and pagination."""
    now = datetime.utcnow()
    online_cutoff = now - timedelta(minutes=5)

    latest_assessment = (
        select(
            MouldAssessment.home_id.label("home_id"),
            func.max(MouldAssessment.assessed_at).label("max_assessed_at"),
        )
        .group_by(MouldAssessment.home_id)
        .subquery()
    )

    latest_risk = (
        select(
            MouldAssessment.home_id.label("home_id"),
            MouldAssessment.risk_score.label("risk_score"),
            MouldAssessment.risk_level.label("risk_level"),
        )
        .join(
            latest_assessment,
            (MouldAssessment.home_id == latest_assessment.c.home_id)
            & (MouldAssessment.assessed_at == latest_assessment.c.max_assessed_at),
        )
        .subquery()
    )

    query = (
        select(Home, latest_risk.c.risk_score, latest_risk.c.risk_level)
        .outerjoin(latest_risk, latest_risk.c.home_id == Home.id)
    )

    if q:
        q_like = f"%{q.strip()}%"
        query = query.where(
            or_(
                Home.device_id.ilike(q_like),
                Home.home_name.ilike(q_like),
                Home.location_desc.ilike(q_like),
            )
        )

    s = status.lower()
    if s == "online":
        query = query.where(Home.last_seen_at.isnot(None), Home.last_seen_at >= online_cutoff)
    elif s == "offline":
        query = query.where(or_(Home.last_seen_at.is_(None), Home.last_seen_at < online_cutoff))
    elif s == "active":
        query = query.where(Home.is_active == True)
    elif s == "inactive":
        query = query.where(Home.is_active == False)

    r = risk.upper()
    if r in {"LOW", "MODERATE", "HIGH", "CRITICAL"}:
        query = query.where(latest_risk.c.risk_level == r)

    sort_map = {
        "registered_at": Home.registered_at,
        "last_seen_at": Home.last_seen_at,
        "home_name": Home.home_name,
        "device_id": Home.device_id,
    }
    sort_col = sort_map.get(sort_by, Home.registered_at)
    sort_expr = asc(sort_col) if sort_dir.lower() == "asc" else desc(sort_col)

    total_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(total_query)).scalar_one()

    offset = (page - 1) * page_size
    rows = await db.execute(query.order_by(sort_expr).offset(offset).limit(page_size))

    devices = []
    for h, risk_score, risk_level in rows:
        is_online = h.last_seen_at is not None and h.last_seen_at >= online_cutoff
        devices.append({
            "id": h.id,
            "device_id": h.device_id,
            "home_name": h.home_name,
            "owner_email": h.owner_email,
            "location_desc": h.location_desc,
            "latitude": h.latitude,
            "longitude": h.longitude,
            "registered_at": h.registered_at.isoformat(),
            "is_active": h.is_active,
            "is_online": is_online,
            "last_seen_at": h.last_seen_at.isoformat() if h.last_seen_at else None,
            "risk_score": risk_score,
            "risk_level": risk_level,
        })

    return {
        "devices": devices,
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": (total + page_size - 1) // page_size,
        },
    }


# ── Map data (lightweight) ────────────────────────────────

@router.get("/map-data")
async def map_data(db: AsyncSession = Depends(get_db)):
    """Return lat/lng + risk for map markers."""
    homes = await db.execute(
        select(Home).where(Home.latitude.isnot(None), Home.longitude.isnot(None))
    )
    now = datetime.utcnow()
    markers = []
    for h in homes.scalars():
        risk_result = await db.execute(
            select(MouldAssessment.risk_score, MouldAssessment.risk_level)
            .where(MouldAssessment.home_id == h.id)
            .order_by(MouldAssessment.assessed_at.desc())
            .limit(1)
        )
        risk_row = risk_result.one_or_none()
        is_online = (
            h.last_seen_at is not None
            and (now - h.last_seen_at).total_seconds() < 300
        )
        markers.append({
            "device_id": h.device_id,
            "name": h.home_name,
            "latitude": h.latitude,
            "longitude": h.longitude,
            "is_online": is_online,
            "last_seen_at": h.last_seen_at.isoformat() if h.last_seen_at else None,
            "risk_score": risk_row[0] if risk_row else None,
            "risk_level": risk_row[1] if risk_row else None,
        })
    return {"devices": markers}


# ── Report Generation ─────────────────────────────────────

@router.get("/report")
async def generate_report(
    device_id: Optional[str] = Query(None, description="Filter by device; omit for all"),
    days: int = Query(7, ge=1, le=90),
    db: AsyncSession = Depends(get_db),
):
    """Generate a JSON report for one or all devices over N days."""
    start_date = date.today() - timedelta(days=days)

    if device_id:
        result = await db.execute(select(Home).where(Home.device_id == device_id))
        home = result.scalar_one_or_none()
        if not home:
            raise HTTPException(404, "Device not found")
        homes_list = [home]
    else:
        result = await db.execute(select(Home).where(Home.is_active == True))
        homes_list = result.scalars().all()

    report = []
    for home in homes_list:
        # Daily summaries
        daily_result = await db.execute(
            select(DailySummary)
            .where(DailySummary.home_id == home.id, DailySummary.day_date >= start_date)
            .order_by(DailySummary.day_date)
        )
        daily_rows = daily_result.scalars().all()

        # Latest assessment
        assess_result = await db.execute(
            select(MouldAssessment)
            .where(MouldAssessment.home_id == home.id)
            .order_by(MouldAssessment.assessed_at.desc())
            .limit(1)
        )
        assessment = assess_result.scalar_one_or_none()

        # Compute averages from daily data for the report summary
        if daily_rows:
            n = len(daily_rows)
            avg_temp = sum(d.avg_temperature or 0 for d in daily_rows) / n
            avg_hum  = sum(d.avg_humidity or 0 for d in daily_rows) / n
            avg_co2  = sum((d.avg_co2 or 0) for d in daily_rows) / n
            avg_pm25 = sum((d.avg_pm25 or 0) for d in daily_rows) / n
            total_readings = sum(d.reading_count or 0 for d in daily_rows)
        else:
            # Fallback: compute from raw readings when no daily summaries yet
            tbl = get_readings_table(home.device_id)
            since = datetime.combine(start_date, datetime.min.time())
            raw = await db.execute(
                select(
                    func.avg(tbl.c.temperature),
                    func.avg(tbl.c.humidity),
                    func.avg(tbl.c.co2),
                    func.avg(tbl.c.pm25),
                    func.count(tbl.c.id),
                ).where(tbl.c.recorded_at >= since)
            )
            r = raw.one()
            total_readings = r[4] or 0
            if total_readings > 0:
                avg_temp, avg_hum, avg_co2, avg_pm25 = r[0], r[1], r[2], r[3]
            else:
                avg_temp = avg_hum = avg_co2 = avg_pm25 = None

        report.append({
            "device_id": home.device_id,
            "home_name": home.home_name,
            "location_desc": home.location_desc,
            "latitude": home.latitude,
            "longitude": home.longitude,
            "period_days": days,
            "total_readings": total_readings,
            "averages": {
                "temperature": round(avg_temp, 2) if avg_temp is not None else None,
                "humidity": round(avg_hum, 2) if avg_hum is not None else None,
                "co2": round(avg_co2, 2) if avg_co2 is not None else None,
                "pm25": round(avg_pm25, 2) if avg_pm25 is not None else None,
            },
            "latest_risk_score": assessment.risk_score if assessment else None,
            "latest_risk": {
                "score": assessment.risk_score if assessment else None,
                "level": assessment.risk_level if assessment else None,
                "assessed_at": assessment.assessed_at.isoformat() if assessment else None,
            },
            "daily_data": [
                {
                    "date": str(d.day_date),
                    "avg_temp": d.avg_temperature,
                    "avg_humidity": d.avg_humidity,
                    "avg_co2": d.avg_co2,
                    "avg_pm25": d.avg_pm25,
                    "mould_risk": d.mould_risk_score,
                    "readings": d.reading_count,
                }
                for d in daily_rows
            ],
        })

    return {"period_days": days, "generated_at": datetime.utcnow().isoformat(), "devices": report}


# ── Toggle device active status ───────────────────────────

@router.patch("/devices/{device_id}/toggle")
async def toggle_device(device_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Home).where(Home.device_id == device_id))
    home = result.scalar_one_or_none()
    if not home:
        raise HTTPException(404, "Device not found")
    home.is_active = not home.is_active
    await db.commit()
    return {"device_id": device_id, "is_active": home.is_active}


# ── All alerts across all devices ─────────────────────────

@router.get("/alerts")
async def all_alerts(
    limit: int = Query(100, le=500),
    unread_only: bool = Query(False),
    unread: bool = Query(False),
    db: AsyncSession = Depends(get_db),
):
    q = (
        select(Notification, Home.device_id, Home.home_name)
        .join(Home, Home.id == Notification.home_id)
    )
    if unread_only or unread:
        q = q.where(Notification.is_read == False)
    q = q.order_by(Notification.created_at.desc()).limit(limit)
    rows = await db.execute(q)
    return {"alerts": [
        {
            "id": n.id,
            "device_id": dev_id,
            "home_name": name,
            "type": n.notification_type,
            "severity": n.severity,
            "title": n.title,
            "message": n.message,
            "created_at": n.created_at.isoformat(),
            "is_read": n.is_read,
        }
        for n, dev_id, name in rows
    ]}


@router.post("/notifications/manual")
async def send_manual_notification(
    payload: AdminNotificationCreate,
    db: AsyncSession = Depends(get_db),
):
    """Send manual notifications from admin to one device or all devices."""
    allowed_types = {"MOULD_RISK", "HIGH_CO2", "LOW_TEMP", "HIGH_HUMIDITY", "PM_ALERT", "INFO"}
    allowed_severity = {"INFO", "WARNING", "ALERT", "CRITICAL"}

    ntype = (payload.notification_type or "INFO").upper()
    sev = (payload.severity or "INFO").upper()
    if ntype not in allowed_types:
        raise HTTPException(400, "Invalid notification_type")
    if sev not in allowed_severity:
        raise HTTPException(400, "Invalid severity")

    if payload.send_to_all:
        homes_q = select(Home)
        if payload.only_active:
            homes_q = homes_q.where(Home.is_active == True)
        homes_res = await db.execute(homes_q)
        homes = homes_res.scalars().all()
    else:
        if not payload.device_id:
            raise HTTPException(400, "device_id is required when send_to_all is false")
        home_res = await db.execute(select(Home).where(Home.device_id == payload.device_id))
        home = home_res.scalar_one_or_none()
        if not home:
            raise HTTPException(404, "Device not found")
        homes = [home]

    if not homes:
        raise HTTPException(404, "No target homes found")

    for home in homes:
        db.add(Notification(
            home_id=home.id,
            notification_type=ntype,
            severity=sev,
            title=payload.title.strip(),
            message=payload.message.strip(),
            is_read=False,
        ))

    await db.commit()
    return {
        "ok": True,
        "sent": len(homes),
        "target": "all" if payload.send_to_all else payload.device_id,
    }


@router.get("/advanced-analytics")
async def advanced_analytics(
    hours: int = Query(48, ge=6, le=720),
    device_id: Optional[str] = Query(None),
    auto_alerts: bool = Query(True, description="Create admin alerts from anomaly detection"),
    db: AsyncSession = Depends(get_db),
):
    """Advanced fleet analytics using statistical/ML-style features.

    Includes trend detection, z-score anomalies, volatility analysis,
    cross-device comparisons, and optional automatic owner notifications.
    """
    since = datetime.utcnow() - timedelta(hours=hours)

    if device_id:
        homes_q = await db.execute(select(Home).where(Home.device_id == device_id, Home.is_active == True))
    else:
        homes_q = await db.execute(select(Home).where(Home.is_active == True))
    homes = homes_q.scalars().all()

    if not homes:
        raise HTTPException(404, "No active devices found")

    devices_payload = []
    anomalies = []
    generated_alerts = 0

    fleet_temp = []
    fleet_hum = []
    fleet_co2 = []
    fleet_pm = []
    fleet_risk = []

    for home in homes:
        tbl = get_readings_table(home.device_id)
        raw_q = await db.execute(
            select(
                tbl.c.recorded_at,
                tbl.c.temperature,
                tbl.c.humidity,
                tbl.c.co2,
                tbl.c.pm25,
            )
            .where(tbl.c.recorded_at >= since)
            .order_by(tbl.c.recorded_at)
        )
        rows = raw_q.all()

        temps = [r[1] for r in rows]
        hums = [r[2] for r in rows]
        co2s = [r[3] for r in rows]
        pm25s = [r[4] for r in rows]

        temp_stats = _series_stats(temps)
        hum_stats = _series_stats(hums)
        co2_stats = _series_stats(co2s)
        pm_stats = _series_stats(pm25s)

        latest_assess = await db.execute(
            select(MouldAssessment.risk_score, MouldAssessment.risk_level)
            .where(MouldAssessment.home_id == home.id)
            .order_by(MouldAssessment.assessed_at.desc())
            .limit(1)
        )
        assess = latest_assess.one_or_none()
        risk_score = float(assess[0]) if assess and assess[0] is not None else 0.0
        risk_level = assess[1] if assess else "LOW"

        # Composite anomaly index (0-100)
        anomaly_index = min(
            100.0,
            (
                co2_stats["anomaly_count"] * 8
                + hum_stats["anomaly_count"] * 6
                + pm_stats["anomaly_count"] * 7
                + max(0.0, co2_stats["volatility"] - 10) * 0.35
                + max(0.0, pm_stats["volatility"] - 20) * 0.25
                + max(0.0, risk_score - 35) * 0.4
            ),
        )
        anomaly_index = round(anomaly_index, 2)

        anomaly_level = "LOW"
        if anomaly_index >= 70:
            anomaly_level = "CRITICAL"
        elif anomaly_index >= 50:
            anomaly_level = "HIGH"
        elif anomaly_index >= 30:
            anomaly_level = "MODERATE"

        rising_humidity = hum_stats["trend_slope"] > 0.03
        rising_co2 = co2_stats["trend_slope"] > 0.8
        unstable_pm = pm_stats["volatility"] > 35

        if anomaly_level in {"HIGH", "CRITICAL"}:
            anomalies.append({
                "device_id": home.device_id,
                "home_name": home.home_name,
                "anomaly_index": anomaly_index,
                "anomaly_level": anomaly_level,
                "risk_level": risk_level,
                "reasons": {
                    "rising_humidity": rising_humidity,
                    "rising_co2": rising_co2,
                    "unstable_pm": unstable_pm,
                    "risk_score": round(risk_score, 2),
                },
            })

            if auto_alerts:
                severity = "CRITICAL" if anomaly_level == "CRITICAL" else "ALERT"
                created = await _upsert_owner_alert(
                    db,
                    home,
                    severity=severity,
                    title="Advanced Analytics Alert",
                    message=(
                        f"{home.home_name} ({home.device_id}) shows {anomaly_level.lower()} anomaly behavior. "
                        f"Index={anomaly_index}, Risk={risk_level}, "
                        f"Humidity trend={hum_stats['trend_slope']}, CO2 trend={co2_stats['trend_slope']}."
                    ),
                )
                if created:
                    generated_alerts += 1

        devices_payload.append({
            "device_id": home.device_id,
            "home_name": home.home_name,
            "sample_count": len(rows),
            "risk_score": round(risk_score, 2),
            "risk_level": risk_level,
            "anomaly_index": anomaly_index,
            "anomaly_level": anomaly_level,
            "stats": {
                "temperature": temp_stats,
                "humidity": hum_stats,
                "co2": co2_stats,
                "pm25": pm_stats,
            },
        })

        fleet_temp.append(temp_stats["mean"])
        fleet_hum.append(hum_stats["mean"])
        fleet_co2.append(co2_stats["mean"])
        fleet_pm.append(pm_stats["mean"])
        fleet_risk.append(risk_score)

    if generated_alerts > 0:
        await db.commit()

    humidity_risk_corr = _corr(fleet_hum, fleet_risk)
    co2_risk_corr = _corr(fleet_co2, fleet_risk)
    pm_risk_corr = _corr(fleet_pm, fleet_risk)

    recommendations = []
    if humidity_risk_corr is not None and humidity_risk_corr > 0.35:
        recommendations.append("Humidity has a strong positive correlation with mould risk; prioritize ventilation/dehumidification in high RH homes.")
    if co2_risk_corr is not None and co2_risk_corr > 0.35:
        recommendations.append("CO2 is strongly linked to elevated risk; improve airflow in homes with poor ventilation signatures.")
    if pm_risk_corr is not None and pm_risk_corr > 0.3:
        recommendations.append("PM2.5 excursions are associated with higher risk; investigate cooking/combustion and filtration opportunities.")
    if not recommendations:
        recommendations.append("No dominant global driver detected; continue collecting longer history for stronger model confidence.")

    devices_payload.sort(key=lambda d: d["anomaly_index"], reverse=True)

    return {
        "generated_at": datetime.utcnow().isoformat(),
        "hours": hours,
        "device_count": len(devices_payload),
        "generated_alerts": generated_alerts,
        "correlations": {
            "humidity_vs_risk": humidity_risk_corr,
            "co2_vs_risk": co2_risk_corr,
            "pm25_vs_risk": pm_risk_corr,
        },
        "recommendations": recommendations,
        "anomalies": anomalies,
        "devices": devices_payload,
    }
