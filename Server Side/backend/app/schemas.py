"""Pydantic schemas for request/response validation."""

from datetime import datetime, date
from typing import Optional
from pydantic import BaseModel


# ── Home ──────────────────────────────────────────────────

class HomeCreate(BaseModel):
    device_id: str
    home_name: str
    owner_email: Optional[str] = None
    location_desc: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class HomeOut(BaseModel):
    id: int
    device_id: str
    home_name: str
    owner_email: Optional[str]
    location_desc: Optional[str]
    latitude: Optional[float]
    longitude: Optional[float]
    registered_at: datetime
    is_active: bool
    last_seen_at: Optional[datetime]

    class Config:
        from_attributes = True


class HomeUpdate(BaseModel):
    device_id: Optional[str] = None
    home_name: Optional[str] = None
    location_desc: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None


# ── Sensor Reading ────────────────────────────────────────

class ReadingCreate(BaseModel):
    device_id: str
    recorded_at: datetime
    pm1: Optional[float] = None
    pm25: Optional[float] = None
    pm10: Optional[float] = None
    co2: Optional[float] = None
    temperature: Optional[float] = None
    humidity: Optional[float] = None


class ReadingOut(BaseModel):
    id: int
    recorded_at: datetime
    pm1: Optional[float]
    pm25: Optional[float]
    pm10: Optional[float]
    co2: Optional[float]
    temperature: Optional[float]
    humidity: Optional[float]

    class Config:
        from_attributes = True


# ── Aggregated Summary ────────────────────────────────────

class HourlySummaryOut(BaseModel):
    hour_start: datetime
    avg_pm1: Optional[float]
    avg_pm25: Optional[float]
    avg_pm10: Optional[float]
    avg_co2: Optional[float]
    avg_temperature: Optional[float]
    avg_humidity: Optional[float]
    reading_count: int

    class Config:
        from_attributes = True


class DailySummaryOut(BaseModel):
    day_date: date
    avg_pm1: Optional[float]
    avg_pm25: Optional[float]
    avg_pm10: Optional[float]
    avg_co2: Optional[float]
    avg_temperature: Optional[float]
    avg_humidity: Optional[float]
    min_temperature: Optional[float]
    max_temperature: Optional[float]
    max_humidity: Optional[float]
    max_co2: Optional[float]
    mould_risk_score: Optional[float]
    reading_count: int

    class Config:
        from_attributes = True


# ── Mould Assessment ─────────────────────────────────────

class MouldAssessmentOut(BaseModel):
    id: int
    home_id: int
    assessed_at: datetime
    period_start: datetime
    period_end: datetime
    risk_score: float
    risk_level: str
    humidity_score: Optional[float]
    temperature_score: Optional[float]
    ventilation_score: Optional[float]
    duration_score: Optional[float]
    dew_point_avg: Optional[float]
    details_json: Optional[dict]

    class Config:
        from_attributes = True


# ── Notification ──────────────────────────────────────────

class NotificationOut(BaseModel):
    id: int
    home_id: int
    created_at: datetime
    notification_type: str
    severity: str
    title: str
    message: str
    is_read: bool

    class Config:
        from_attributes = True


# ── Ranking ───────────────────────────────────────────────

class RankingOut(BaseModel):
    home_id: int
    home_name: str
    period_type: str
    period_start: date
    overall_score: float
    rank_position: Optional[int]
    total_homes: Optional[int]
    air_quality_score: Optional[float]
    humidity_score: Optional[float]
    ventilation_score: Optional[float]
    temperature_score: Optional[float]

    class Config:
        from_attributes = True
