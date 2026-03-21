"""
Mould & Damp Risk Analysis Engine
===================================
Based on UK building standards and research:

References:
- CIBSE Guide A: recommended indoor RH 40-70 %, temperature >= 18 °C
- BS 5250:2021 — Management of moisture in buildings
- BS EN ISO 13788 — Hygrothermal performance, internal surface temperature
  to avoid critical surface humidity and interstitial condensation
- BRE Report BR 262 — Thermal insulation: avoiding risks
- WHO Guidelines for Indoor Air Quality: Dampness and Mould (2009)
- Housing Health and Safety Rating System (HHSRS) — Damp and mould growth

Scoring model (0-100):
    Humidity component    : 0 – 35 points  (most impactful factor)
    Temperature component : 0 – 25 points
    Ventilation / CO2     : 0 – 20 points
    PM component          : 0 – 10 points  (can indicate existing spores)
    Duration factor       : 0 – 10 points  (sustained bad conditions)
    ─────────────────────────────────────
    Total                 : 0 – 100

Risk levels:
    0-25   LOW       — Good conditions
    26-50  MODERATE  — Some concern, monitor
    51-75  HIGH      — Action recommended
    76-100 CRITICAL  — Immediate action required
"""

import math
import logging
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import Home, MouldAssessment, Notification, DailySummary
from app.device_tables import get_readings_table

logger = logging.getLogger("mould_analysis")


def calculate_dew_point(temperature: float, humidity: float) -> float:
    """Magnus formula — dew point in °C.

    Accurate to ±0.4 °C for -40 to 50 °C.
    """
    a = 17.27
    b = 237.7
    alpha = (a * temperature) / (b + temperature) + math.log(humidity / 100.0)
    return (b * alpha) / (a - alpha)


def _humidity_score(avg_rh: float, max_rh: float, hours_above_70: float, total_hours: float) -> float:
    """Score 0-35 based on humidity levels.

    UK guideline: sustained RH > 70 % promotes mould germination;
    RH > 85 % accelerates growth significantly.
    """
    score = 0.0

    # Average RH
    if avg_rh >= 85:
        score += 20
    elif avg_rh >= 75:
        score += 15
    elif avg_rh >= 65:
        score += 8
    elif avg_rh >= 55:
        score += 3

    # Peak humidity
    if max_rh >= 90:
        score += 8
    elif max_rh >= 80:
        score += 5
    elif max_rh >= 70:
        score += 2

    # Duration above 70 % RH
    if total_hours > 0:
        fraction = hours_above_70 / total_hours
        score += fraction * 7  # up to 7 points

    return min(score, 35.0)


def _temperature_score(avg_temp: float, min_temp: float) -> float:
    """Score 0-25 based on temperature.

    Cold surfaces increase condensation risk.  CIBSE recommends >= 18 °C.
    HHSRS considers < 16 °C a health hazard, < 12 °C severe.
    """
    score = 0.0

    # Average temperature
    if avg_temp < 12:
        score += 18
    elif avg_temp < 14:
        score += 14
    elif avg_temp < 16:
        score += 10
    elif avg_temp < 18:
        score += 5
    elif avg_temp < 20:
        score += 2

    # Minimum temperature spike
    if min_temp < 10:
        score += 7
    elif min_temp < 14:
        score += 5
    elif min_temp < 16:
        score += 3

    return min(score, 25.0)


def _ventilation_score(avg_co2: float, max_co2: float) -> float:
    """Score 0-20 based on CO2 as a proxy for ventilation.

    CIBSE / ASHRAE: < 1000 ppm is well-ventilated.
    > 1500 ppm indicates poor ventilation, promoting moisture buildup.
    """
    score = 0.0

    if avg_co2 >= 2000:
        score += 14
    elif avg_co2 >= 1500:
        score += 10
    elif avg_co2 >= 1000:
        score += 5
    elif avg_co2 >= 800:
        score += 2

    if max_co2 >= 2500:
        score += 6
    elif max_co2 >= 1500:
        score += 4
    elif max_co2 >= 1000:
        score += 2

    return min(score, 20.0)


def _pm_score(avg_pm25: float, avg_pm10: float) -> float:
    """Score 0-10 based on particulate matter.

    Elevated PM in an indoor environment can indicate existing mould
    spore release or poor air filtration. UK annual mean limit for
    PM2.5 is 10 ug/m³ (WHO 2021 guideline: 5 ug/m³).
    """
    score = 0.0

    if avg_pm25 >= 25:
        score += 6
    elif avg_pm25 >= 15:
        score += 4
    elif avg_pm25 >= 10:
        score += 2

    if avg_pm10 >= 50:
        score += 4
    elif avg_pm10 >= 25:
        score += 2
    elif avg_pm10 >= 15:
        score += 1

    return min(score, 10.0)


def _duration_score(hours_rh_above_70: float, hours_temp_below_16: float, total_hours: float) -> float:
    """Score 0-10 based on how long bad conditions persist.

    Mould needs sustained conditions (> 6 hrs / day) to germinate.
    """
    if total_hours == 0:
        return 0.0

    rh_frac = hours_rh_above_70 / total_hours
    temp_frac = hours_temp_below_16 / total_hours
    combined = (rh_frac * 0.7 + temp_frac * 0.3)
    return min(combined * 10.0, 10.0)


def compute_risk_score(
    avg_rh: float, max_rh: float,
    avg_temp: float, min_temp: float,
    avg_co2: float, max_co2: float,
    avg_pm25: float, avg_pm10: float,
    hours_rh_above_70: float,
    hours_temp_below_16: float,
    total_hours: float,
) -> dict:
    """Compute overall mould/damp risk score and breakdown."""

    h_score = _humidity_score(avg_rh, max_rh, hours_rh_above_70, total_hours)
    t_score = _temperature_score(avg_temp, min_temp)
    v_score = _ventilation_score(avg_co2, max_co2)
    p_score = _pm_score(avg_pm25, avg_pm10)
    d_score = _duration_score(hours_rh_above_70, hours_temp_below_16, total_hours)

    total = h_score + t_score + v_score + p_score + d_score

    if total >= 76:
        level = "CRITICAL"
    elif total >= 51:
        level = "HIGH"
    elif total >= 26:
        level = "MODERATE"
    else:
        level = "LOW"

    dew_pt = calculate_dew_point(avg_temp, avg_rh) if avg_rh > 0 else None

    return {
        "risk_score": round(total, 1),
        "risk_level": level,
        "humidity_score": round(h_score, 1),
        "temperature_score": round(t_score, 1),
        "ventilation_score": round(v_score, 1),
        "pm_score": round(p_score, 1),
        "duration_score": round(d_score, 1),
        "dew_point_avg": round(dew_pt, 1) if dew_pt is not None else None,
        "details": {
            "avg_humidity": avg_rh,
            "max_humidity": max_rh,
            "avg_temperature": avg_temp,
            "min_temperature": min_temp,
            "avg_co2": avg_co2,
            "max_co2": max_co2,
            "avg_pm25": avg_pm25,
            "avg_pm10": avg_pm10,
            "hours_rh_above_70": hours_rh_above_70,
            "hours_temp_below_16": hours_temp_below_16,
            "total_hours_analysed": total_hours,
        },
    }


def generate_recommendations(result: dict) -> list[str]:
    """Generate human-readable recommendations based on risk breakdown."""
    recs = []
    details = result.get("details", {})

    # Humidity
    if result["humidity_score"] >= 20:
        recs.append(
            "CRITICAL: Humidity levels are dangerously high (avg {:.0f}%). "
            "Use dehumidifiers immediately and check for water leaks.".format(details.get("avg_humidity", 0))
        )
    elif result["humidity_score"] >= 10:
        recs.append(
            "Humidity is elevated (avg {:.0f}%). Open windows for ventilation "
            "or use a dehumidifier to bring RH below 60%.".format(details.get("avg_humidity", 0))
        )

    # Temperature
    if result["temperature_score"] >= 15:
        recs.append(
            "Temperature is too low (avg {:.1f}°C). "
            "The NHS recommends heating rooms to at least 18°C to prevent damp and "
            "protect health. Consider improving insulation.".format(details.get("avg_temperature", 0))
        )
    elif result["temperature_score"] >= 5:
        recs.append(
            "Room temperature is below recommended levels (avg {:.1f}°C). "
            "Aim for 18-21°C as per CIBSE Guide A.".format(details.get("avg_temperature", 0))
        )

    # Ventilation
    if result["ventilation_score"] >= 10:
        recs.append(
            "CO2 levels indicate poor ventilation (avg {:.0f} ppm). "
            "Open windows regularly or install trickle vents / mechanical ventilation. "
            "UK Building Regulations Part F recommends adequate background ventilation.".format(
                details.get("avg_co2", 0))
        )

    # PM
    if result.get("pm_score", 0) >= 4:
        recs.append(
            "Particulate matter is elevated (PM2.5 avg {:.1f} ug/m³). "
            "This could indicate existing mould spores or poor air filtration. "
            "Consider an air purifier with HEPA filter.".format(details.get("avg_pm25", 0))
        )

    # Dew point
    dew = result.get("dew_point_avg")
    if dew is not None and details.get("avg_temperature", 25) - dew < 3:
        recs.append(
            "Dew point ({:.1f}°C) is very close to room temperature ({:.1f}°C). "
            "Condensation on cold surfaces is very likely. "
            "Wipe condensation from windows daily and improve ventilation.".format(
                dew, details.get("avg_temperature", 0))
        )

    if not recs:
        recs.append("Indoor environment looks good. Keep monitoring!")

    return recs


async def run_assessment_for_home(
    db: AsyncSession,
    home_id: int,
    device_id: str,
    period_hours: int = 24,
) -> dict:
    """Run a mould risk assessment for the given home over the last N hours."""
    now = datetime.utcnow()
    start = now - timedelta(hours=period_hours)

    tbl = get_readings_table(device_id)

    # Aggregate stats from per-device readings table
    result = await db.execute(
        select(
            func.avg(tbl.c.humidity),
            func.max(tbl.c.humidity),
            func.avg(tbl.c.temperature),
            func.min(tbl.c.temperature),
            func.avg(tbl.c.co2),
            func.max(tbl.c.co2),
            func.avg(tbl.c.pm25),
            func.avg(tbl.c.pm10),
            func.count(tbl.c.id),
        ).where(
            tbl.c.recorded_at >= start,
            tbl.c.recorded_at <= now,
        )
    )
    row = result.one()
    avg_rh, max_rh, avg_temp, min_temp, avg_co2, max_co2, avg_pm25, avg_pm10, count = row

    if count == 0 or avg_rh is None:
        return {"error": "No data available for the requested period"}

    # Count readings above thresholds to estimate duration
    rh70_result = await db.execute(
        select(func.count(tbl.c.id)).where(
            tbl.c.recorded_at >= start,
            tbl.c.humidity > 70,
        )
    )
    rh70_count = rh70_result.scalar()

    temp16_result = await db.execute(
        select(func.count(tbl.c.id)).where(
            tbl.c.recorded_at >= start,
            tbl.c.temperature < 16,
        )
    )
    temp16_count = temp16_result.scalar()

    # Each reading ≈ 10 seconds, estimate hours
    interval_secs = 10.0
    hours_rh_70 = (rh70_count * interval_secs) / 3600.0
    hours_temp_16 = (temp16_count * interval_secs) / 3600.0
    total_hours = (count * interval_secs) / 3600.0

    risk = compute_risk_score(
        avg_rh=avg_rh, max_rh=max_rh,
        avg_temp=avg_temp, min_temp=min_temp,
        avg_co2=avg_co2, max_co2=max_co2,
        avg_pm25=avg_pm25 or 0, avg_pm10=avg_pm10 or 0,
        hours_rh_above_70=hours_rh_70,
        hours_temp_below_16=hours_temp_16,
        total_hours=total_hours,
    )

    recommendations = generate_recommendations(risk)
    risk["recommendations"] = recommendations

    # Persist assessment
    assessment = MouldAssessment(
        home_id=home_id,
        period_start=start,
        period_end=now,
        risk_score=risk["risk_score"],
        risk_level=risk["risk_level"],
        humidity_score=risk["humidity_score"],
        temperature_score=risk["temperature_score"],
        ventilation_score=risk["ventilation_score"],
        duration_score=risk["duration_score"],
        dew_point_avg=risk["dew_point_avg"],
        details_json=risk["details"],
    )
    db.add(assessment)

    # Create notification if risk is HIGH or CRITICAL
    if risk["risk_level"] in ("HIGH", "CRITICAL"):
        severity = "CRITICAL" if risk["risk_level"] == "CRITICAL" else "ALERT"
        notif = Notification(
            home_id=home_id,
            notification_type="MOULD_RISK",
            severity=severity,
            title=f"Mould Risk: {risk['risk_level']} ({risk['risk_score']}/100)",
            message="\n".join(recommendations),
        )
        db.add(notif)

    await db.commit()
    return risk
