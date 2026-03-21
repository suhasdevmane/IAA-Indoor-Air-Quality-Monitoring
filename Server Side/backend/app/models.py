"""SQLAlchemy ORM models — mirrors the MySQL schema.

NOTE: Per-device readings tables (readings_<device_id>) are handled
dynamically via app.device_tables, not as ORM models here.
"""

from datetime import datetime, date
from sqlalchemy import (
    Column, Integer, BigInteger, String, Float, Boolean, DateTime, Date,
    Enum, Text, JSON, ForeignKey, Index
)
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


class Home(Base):
    __tablename__ = "homes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    device_id = Column(String(32), unique=True, nullable=False)
    home_name = Column(String(128), nullable=False)
    owner_email = Column(String(256), nullable=True)
    location_desc = Column(String(256), nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    registered_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    last_seen_at = Column(DateTime, nullable=True)

    notifications = relationship("Notification", back_populates="home", cascade="all, delete-orphan")


class HourlySummary(Base):
    __tablename__ = "hourly_summary"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    home_id = Column(Integer, ForeignKey("homes.id", ondelete="CASCADE"), nullable=False)
    hour_start = Column(DateTime, nullable=False)
    avg_pm1 = Column(Float)
    avg_pm25 = Column(Float)
    avg_pm10 = Column(Float)
    avg_co2 = Column(Float)
    avg_temperature = Column(Float)
    avg_humidity = Column(Float)
    min_temperature = Column(Float)
    max_humidity = Column(Float)
    max_co2 = Column(Float)
    reading_count = Column(Integer, default=0)


class DailySummary(Base):
    __tablename__ = "daily_summary"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    home_id = Column(Integer, ForeignKey("homes.id", ondelete="CASCADE"), nullable=False)
    day_date = Column(Date, nullable=False)
    avg_pm1 = Column(Float)
    avg_pm25 = Column(Float)
    avg_pm10 = Column(Float)
    avg_co2 = Column(Float)
    avg_temperature = Column(Float)
    avg_humidity = Column(Float)
    min_temperature = Column(Float)
    max_temperature = Column(Float)
    min_humidity = Column(Float)
    max_humidity = Column(Float)
    max_co2 = Column(Float)
    mould_risk_score = Column(Float)
    reading_count = Column(Integer, default=0)


class MouldAssessment(Base):
    __tablename__ = "mould_assessments"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    home_id = Column(Integer, ForeignKey("homes.id", ondelete="CASCADE"), nullable=False)
    assessed_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    period_start = Column(DateTime, nullable=False)
    period_end = Column(DateTime, nullable=False)
    risk_score = Column(Float, nullable=False)
    risk_level = Column(Enum("LOW", "MODERATE", "HIGH", "CRITICAL"), nullable=False)
    humidity_score = Column(Float)
    temperature_score = Column(Float)
    ventilation_score = Column(Float)
    duration_score = Column(Float)
    dew_point_avg = Column(Float)
    details_json = Column(JSON)


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    home_id = Column(Integer, ForeignKey("homes.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    notification_type = Column(
        Enum("MOULD_RISK", "HIGH_CO2", "LOW_TEMP", "HIGH_HUMIDITY", "PM_ALERT", "INFO"),
        nullable=False
    )
    severity = Column(Enum("INFO", "WARNING", "ALERT", "CRITICAL"), nullable=False)
    title = Column(String(256), nullable=False)
    message = Column(Text, nullable=False)
    is_read = Column(Boolean, default=False, nullable=False)
    read_at = Column(DateTime, nullable=True)

    home = relationship("Home", back_populates="notifications")


class HomeRanking(Base):
    __tablename__ = "home_rankings"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    home_id = Column(Integer, ForeignKey("homes.id", ondelete="CASCADE"), nullable=False)
    period_type = Column(Enum("DAILY", "WEEKLY", "MONTHLY"), nullable=False)
    period_start = Column(Date, nullable=False)
    overall_score = Column(Float, nullable=False)
    rank_position = Column(Integer)
    total_homes = Column(Integer)
    air_quality_score = Column(Float)
    humidity_score = Column(Float)
    ventilation_score = Column(Float)
    temperature_score = Column(Float)
