"""Sensor reading endpoints — ingest via HTTP POST + query for charts."""

from datetime import datetime, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db, engine
from app.models import Home, HourlySummary, DailySummary, Notification
from app.schemas import ReadingCreate, ReadingOut, HourlySummaryOut, DailySummaryOut
from app.device_tables import get_readings_table, ensure_device_table

router = APIRouter(prefix="/api/readings", tags=["Readings"])


async def _check_thresholds(db: AsyncSession, home_id: int, reading: ReadingCreate):
    """Generate notifications for readings that exceed safety thresholds.

    Rate-limited: skips if a notification of the same type exists within the last hour.
    """
    checks = []
    if reading.co2 is not None and reading.co2 > 1500:
        checks.append((
            "HIGH_CO2", "WARNING",
            f"High CO2: {reading.co2:.0f} ppm",
            f"CO2 level is {reading.co2:.0f} ppm, exceeding the 1500 ppm threshold. "
            "Open windows or improve ventilation.",
        ))
    if reading.temperature is not None and reading.temperature < 16:
        checks.append((
            "LOW_TEMP", "WARNING",
            f"Low Temperature: {reading.temperature:.1f} C",
            f"Room temperature has dropped to {reading.temperature:.1f} C. "
            "The NHS recommends at least 18 C to prevent damp and protect health.",
        ))
    if reading.humidity is not None and reading.humidity > 75:
        checks.append((
            "HIGH_HUMIDITY", "WARNING",
            f"High Humidity: {reading.humidity:.0f}%",
            f"Humidity is {reading.humidity:.0f}%, above the 75% threshold. "
            "Use a dehumidifier or improve ventilation to reduce mould risk.",
        ))
    if reading.pm25 is not None and reading.pm25 > 25:
        checks.append((
            "PM_ALERT", "ALERT",
            f"High PM2.5: {reading.pm25:.1f} ug/m3",
            f"PM2.5 level is {reading.pm25:.1f} ug/m3, exceeding the WHO 24h guideline of 25 ug/m3. "
            "Consider using an air purifier.",
        ))

    if not checks:
        return

    one_hour_ago = datetime.utcnow() - timedelta(hours=1)
    for ntype, severity, title, message in checks:
        existing = await db.execute(
            select(func.count(Notification.id)).where(
                Notification.home_id == home_id,
                Notification.notification_type == ntype,
                Notification.created_at >= one_hour_ago,
            )
        )
        if existing.scalar() > 0:
            continue
        db.add(Notification(
            home_id=home_id,
            notification_type=ntype,
            severity=severity,
            title=title,
            message=message,
        ))


# ── Ingest a single reading via HTTP (alternative to MQTT) ─

@router.post("/", response_model=ReadingOut, status_code=201)
async def create_reading(body: ReadingCreate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Home).where(Home.device_id == body.device_id))
    home = result.scalar_one_or_none()
    if not home:
        raise HTTPException(404, "Device not registered")

    tbl = get_readings_table(body.device_id)
    insert_result = await db.execute(
        tbl.insert().values(
            recorded_at=body.recorded_at,
            pm1=body.pm1, pm25=body.pm25, pm10=body.pm10,
            co2=body.co2, temperature=body.temperature, humidity=body.humidity,
            created_at=datetime.utcnow(),
        )
    )
    home.last_seen_at = datetime.utcnow()

    # Check thresholds for real-time alerts
    await _check_thresholds(db, home.id, body)

    await db.commit()

    # Fetch the inserted row to return it
    new_id = insert_result.inserted_primary_key[0]
    row = await db.execute(select(tbl).where(tbl.c.id == new_id))
    return row.mappings().one()


# ── Bulk ingest (for CSV import) ─────────────────────────

@router.post("/bulk", status_code=201)
async def create_readings_bulk(
    readings: List[ReadingCreate],
    db: AsyncSession = Depends(get_db),
):
    if len(readings) > 10_000:
        raise HTTPException(400, "Max 10 000 rows per request")

    # Group readings by device_id
    by_device: dict[str, list[ReadingCreate]] = {}
    for r in readings:
        by_device.setdefault(r.device_id, []).append(r)

    total = 0
    now = datetime.utcnow()

    for device_id, device_readings in by_device.items():
        # Verify device is registered
        result = await db.execute(select(Home).where(Home.device_id == device_id))
        home = result.scalar_one_or_none()
        if not home:
            raise HTTPException(404, f"Device {device_id} not registered")

        tbl = get_readings_table(device_id)
        rows = [
            {
                "recorded_at": r.recorded_at,
                "pm1": r.pm1, "pm25": r.pm25, "pm10": r.pm10,
                "co2": r.co2, "temperature": r.temperature, "humidity": r.humidity,
                "created_at": now,
            }
            for r in device_readings
        ]
        await db.execute(tbl.insert(), rows)
        total += len(rows)
        # Set last_seen_at to the latest recorded_at in this batch
        # (not current time — so historical imports don't show as "online")
        max_recorded = max(r.recorded_at for r in device_readings)
        if home.last_seen_at is None or max_recorded > home.last_seen_at:
            home.last_seen_at = max_recorded

    await db.commit()
    return {"inserted": total}


# ── Raw readings for a home (paginated) ──────────────────

@router.get("/{device_id}", response_model=List[ReadingOut])
async def get_readings(
    device_id: str,
    start: Optional[datetime] = Query(None),
    end: Optional[datetime] = Query(None),
    limit: int = Query(500, le=5000),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Home).where(Home.device_id == device_id))
    home = result.scalar_one_or_none()
    if not home:
        raise HTTPException(404, "Home not found")

    tbl = get_readings_table(device_id)
    q = select(tbl)
    if start:
        q = q.where(tbl.c.recorded_at >= start)
    if end:
        q = q.where(tbl.c.recorded_at <= end)
    q = q.order_by(tbl.c.recorded_at.desc()).limit(limit)
    rows = await db.execute(q)
    return rows.mappings().all()


# ── Hourly summary ───────────────────────────────────────

@router.get("/{device_id}/hourly", response_model=List[HourlySummaryOut])
async def get_hourly(
    device_id: str,
    start: Optional[datetime] = Query(None),
    end: Optional[datetime] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Home).where(Home.device_id == device_id))
    home = result.scalar_one_or_none()
    if not home:
        raise HTTPException(404, "Home not found")

    q = select(HourlySummary).where(HourlySummary.home_id == home.id)
    if start:
        q = q.where(HourlySummary.hour_start >= start)
    if end:
        q = q.where(HourlySummary.hour_start <= end)
    q = q.order_by(HourlySummary.hour_start.desc()).limit(720)  # ~30 days
    rows = await db.execute(q)
    return rows.scalars().all()


# ── Daily summary ────────────────────────────────────────

@router.get("/{device_id}/daily", response_model=List[DailySummaryOut])
async def get_daily(
    device_id: str,
    start: Optional[datetime] = Query(None),
    end: Optional[datetime] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Home).where(Home.device_id == device_id))
    home = result.scalar_one_or_none()
    if not home:
        raise HTTPException(404, "Home not found")

    q = select(DailySummary).where(DailySummary.home_id == home.id)
    if start:
        q = q.where(DailySummary.day_date >= start)
    if end:
        q = q.where(DailySummary.day_date <= end)
    q = q.order_by(DailySummary.day_date.desc()).limit(365)
    rows = await db.execute(q)
    return rows.scalars().all()
