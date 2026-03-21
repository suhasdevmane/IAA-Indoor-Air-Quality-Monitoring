"""Scheduled background jobs — hourly/daily aggregation, rankings, assessments."""

import logging
from datetime import datetime, timedelta, date

from sqlalchemy import select, func, text
from sqlalchemy.dialects.mysql import insert as mysql_insert

from app.database import async_session
from app.models import (
    Home, HourlySummary, DailySummary,
    HomeRanking, MouldAssessment, Notification,
)
from app.device_tables import get_readings_table
from app.mould_analysis import run_assessment_for_home

logger = logging.getLogger("scheduler")


async def aggregate_hourly():
    """Aggregate raw readings into hourly_summary for all homes (last 2 hours)."""
    async with async_session() as db:
        now = datetime.utcnow()
        start = now.replace(minute=0, second=0, microsecond=0) - timedelta(hours=2)

        homes = await db.execute(
            select(Home.id, Home.device_id).where(Home.is_active == True)
        )
        for home_id, device_id in homes:
            tbl = get_readings_table(device_id)
            # For each hour in the window
            for h_offset in range(3):
                hour_start = start + timedelta(hours=h_offset)
                hour_end = hour_start + timedelta(hours=1)

                result = await db.execute(
                    select(
                        func.avg(tbl.c.pm1),
                        func.avg(tbl.c.pm25),
                        func.avg(tbl.c.pm10),
                        func.avg(tbl.c.co2),
                        func.avg(tbl.c.temperature),
                        func.avg(tbl.c.humidity),
                        func.min(tbl.c.temperature),
                        func.max(tbl.c.humidity),
                        func.max(tbl.c.co2),
                        func.count(tbl.c.id),
                    ).where(
                        tbl.c.recorded_at >= hour_start,
                        tbl.c.recorded_at < hour_end,
                    )
                )
                row = result.one()
                count = row[-1]
                if count == 0:
                    continue

                stmt = mysql_insert(HourlySummary).values(
                    home_id=home_id, hour_start=hour_start,
                    avg_pm1=row[0], avg_pm25=row[1], avg_pm10=row[2],
                    avg_co2=row[3], avg_temperature=row[4], avg_humidity=row[5],
                    min_temperature=row[6], max_humidity=row[7], max_co2=row[8],
                    reading_count=count,
                ).on_duplicate_key_update(
                    avg_pm1=row[0], avg_pm25=row[1], avg_pm10=row[2],
                    avg_co2=row[3], avg_temperature=row[4], avg_humidity=row[5],
                    min_temperature=row[6], max_humidity=row[7], max_co2=row[8],
                    reading_count=count,
                )
                await db.execute(stmt)

        await db.commit()
        logger.info("Hourly aggregation complete")


async def aggregate_daily():
    """Aggregate raw readings into daily_summary for all homes (yesterday + today)."""
    async with async_session() as db:
        today = date.today()
        yesterday = today - timedelta(days=1)

        homes = await db.execute(
            select(Home.id, Home.device_id).where(Home.is_active == True)
        )
        for home_id, device_id in homes:
            tbl = get_readings_table(device_id)
            for day in [yesterday, today]:
                day_start = datetime.combine(day, datetime.min.time())
                day_end = day_start + timedelta(days=1)

                result = await db.execute(
                    select(
                        func.avg(tbl.c.pm1),
                        func.avg(tbl.c.pm25),
                        func.avg(tbl.c.pm10),
                        func.avg(tbl.c.co2),
                        func.avg(tbl.c.temperature),
                        func.avg(tbl.c.humidity),
                        func.min(tbl.c.temperature),
                        func.max(tbl.c.temperature),
                        func.min(tbl.c.humidity),
                        func.max(tbl.c.humidity),
                        func.max(tbl.c.co2),
                        func.count(tbl.c.id),
                    ).where(
                        tbl.c.recorded_at >= day_start,
                        tbl.c.recorded_at < day_end,
                    )
                )
                row = result.one()
                count = row[-1]
                if count == 0:
                    continue

                stmt = mysql_insert(DailySummary).values(
                    home_id=home_id, day_date=day,
                    avg_pm1=row[0], avg_pm25=row[1], avg_pm10=row[2],
                    avg_co2=row[3], avg_temperature=row[4], avg_humidity=row[5],
                    min_temperature=row[6], max_temperature=row[7],
                    min_humidity=row[8], max_humidity=row[9], max_co2=row[10],
                    reading_count=count,
                ).on_duplicate_key_update(
                    avg_pm1=row[0], avg_pm25=row[1], avg_pm10=row[2],
                    avg_co2=row[3], avg_temperature=row[4], avg_humidity=row[5],
                    min_temperature=row[6], max_temperature=row[7],
                    min_humidity=row[8], max_humidity=row[9], max_co2=row[10],
                    reading_count=count,
                )
                await db.execute(stmt)

        await db.commit()
        logger.info("Daily aggregation complete")


async def run_all_assessments():
    """Run mould assessment for every active home (last 24h)."""
    async with async_session() as db:
        homes = await db.execute(select(Home).where(Home.is_active == True))
        for home in homes.scalars():
            try:
                await run_assessment_for_home(db, home.id, home.device_id, period_hours=24)
                logger.info("Assessment complete for home %s", home.device_id)
            except Exception:
                logger.exception("Assessment failed for home %s", home.device_id)


async def compute_rankings():
    """Compute daily rankings across all homes.

    Score: 100 = perfect indoor environment, 0 = worst.
    Inverted from risk score: ranking_score = 100 - mould_risk_score
    """
    async with async_session() as db:
        today = date.today()
        yesterday = today - timedelta(days=1)

        # Get latest assessment per home
        homes = await db.execute(select(Home).where(Home.is_active == True))
        home_list = homes.scalars().all()

        scores = []
        for home in home_list:
            # Get the latest assessment
            result = await db.execute(
                select(MouldAssessment)
                .where(MouldAssessment.home_id == home.id)
                .order_by(MouldAssessment.assessed_at.desc())
                .limit(1)
            )
            assessment = result.scalar_one_or_none()

            if assessment:
                # Invert: 100 = best, 0 = worst
                overall = max(0, 100.0 - assessment.risk_score)
                humidity = max(0, 35.0 - (assessment.humidity_score or 0)) / 35.0 * 100
                temperature = max(0, 25.0 - (assessment.temperature_score or 0)) / 25.0 * 100
                ventilation = max(0, 20.0 - (assessment.ventilation_score or 0)) / 20.0 * 100

                # Air quality from PM (max component = 10)
                pm_score = assessment.details_json.get("avg_pm25", 0) if assessment.details_json else 0
                aq = max(0, 100 - pm_score * 4)  # rough scale
            else:
                # No assessment yet — compute basic scores from raw readings
                tbl = get_readings_table(home.device_id)
                raw = await db.execute(
                    select(
                        func.avg(tbl.c.temperature),
                        func.avg(tbl.c.humidity),
                        func.avg(tbl.c.co2),
                        func.avg(tbl.c.pm25),
                        func.count(tbl.c.id),
                    )
                )
                r = raw.one()
                cnt = r[4] or 0
                if cnt == 0:
                    continue  # truly empty device — skip
                avg_t = float(r[0] or 20)
                avg_h = float(r[1] or 50)
                avg_co2 = float(r[2] or 400)
                avg_pm = float(r[3] or 5)
                # Estimate scores from averages
                temperature = max(0, min(100, 100 - abs(avg_t - 20) * 5))
                humidity = max(0, min(100, 100 - abs(avg_h - 50) * 2))
                ventilation = max(0, min(100, 100 - max(0, avg_co2 - 400) / 16))
                aq = max(0, min(100, 100 - avg_pm * 4))
                overall = 0.3 * temperature + 0.3 * humidity + 0.2 * ventilation + 0.2 * aq

            scores.append({
                "home_id": home.id,
                "overall": round(overall, 1),
                "aq": round(aq, 1),
                "humidity": round(humidity, 1),
                "ventilation": round(ventilation, 1),
                "temperature": round(temperature, 1),
            })

        # Sort by overall score descending and assign rank
        scores.sort(key=lambda x: x["overall"], reverse=True)
        total = len(scores)
        for rank, s in enumerate(scores, start=1):
            stmt = mysql_insert(HomeRanking).values(
                home_id=s["home_id"],
                period_type="DAILY",
                period_start=yesterday,
                overall_score=s["overall"],
                rank_position=rank,
                total_homes=total,
                air_quality_score=s["aq"],
                humidity_score=s["humidity"],
                ventilation_score=s["ventilation"],
                temperature_score=s["temperature"],
            ).on_duplicate_key_update(
                overall_score=s["overall"],
                rank_position=rank,
                total_homes=total,
                air_quality_score=s["aq"],
                humidity_score=s["humidity"],
                ventilation_score=s["ventilation"],
                temperature_score=s["temperature"],
            )
            await db.execute(stmt)

        await db.commit()
        logger.info("Rankings computed for %d homes", total)
