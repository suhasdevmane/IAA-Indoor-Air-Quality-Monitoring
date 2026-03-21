-- ============================================================
-- IAA Sensor Database Schema
-- Per-device readings tables + shared reference tables
-- ============================================================

-- Homes / Devices registry
CREATE TABLE IF NOT EXISTS homes (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    device_id       VARCHAR(32)  NOT NULL UNIQUE,   -- RPi serial e.g. 00000000db5b17e8
    home_name       VARCHAR(128) NOT NULL,
    owner_email     VARCHAR(256) DEFAULT NULL,
    location_desc   VARCHAR(256) DEFAULT NULL,       -- e.g. "Living room, Cardiff"
    latitude        DOUBLE       DEFAULT NULL,       -- GPS latitude
    longitude       DOUBLE       DEFAULT NULL,       -- GPS longitude
    registered_at   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    is_active       BOOLEAN      NOT NULL DEFAULT TRUE,
    last_seen_at    DATETIME     DEFAULT NULL         -- last reading timestamp
) ENGINE=InnoDB;

-- ────────────────────────────────────────────────────────────
-- Per-device readings tables
-- Each registered device gets its own table: readings_<device_id>
-- The backend creates these dynamically when a device registers.
-- Template schema (identical for every device):
--
--   readings_<hex_device_id> (
--       id              BIGINT AUTO_INCREMENT PRIMARY KEY,
--       recorded_at     DATETIME     NOT NULL,
--       pm1             FLOAT,  pm25  FLOAT,  pm10  FLOAT,
--       co2             FLOAT,  temperature FLOAT,  humidity FLOAT,
--       created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
--       INDEX idx_recorded (recorded_at)
--   )
-- ────────────────────────────────────────────────────────────

-- Default device — first RPi (table created here; additional tables
-- are created automatically by the backend on device registration)
CREATE TABLE IF NOT EXISTS readings_00000000db5b17e8 (
    id              BIGINT AUTO_INCREMENT PRIMARY KEY,
    recorded_at     DATETIME     NOT NULL,
    pm1             FLOAT        DEFAULT NULL,
    pm25            FLOAT        DEFAULT NULL,
    pm10            FLOAT        DEFAULT NULL,
    co2             FLOAT        DEFAULT NULL,
    temperature     FLOAT        DEFAULT NULL,
    humidity        FLOAT        DEFAULT NULL,
    created_at      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_recorded (recorded_at)
) ENGINE=InnoDB;

-- Hourly aggregated summaries (populated by backend cron job)
CREATE TABLE IF NOT EXISTS hourly_summary (
    id              BIGINT AUTO_INCREMENT PRIMARY KEY,
    home_id         INT          NOT NULL,
    hour_start      DATETIME     NOT NULL,
    avg_pm1         FLOAT        DEFAULT NULL,
    avg_pm25        FLOAT        DEFAULT NULL,
    avg_pm10        FLOAT        DEFAULT NULL,
    avg_co2         FLOAT        DEFAULT NULL,
    avg_temperature FLOAT        DEFAULT NULL,
    avg_humidity    FLOAT        DEFAULT NULL,
    min_temperature FLOAT        DEFAULT NULL,
    max_humidity    FLOAT        DEFAULT NULL,
    max_co2         FLOAT        DEFAULT NULL,
    reading_count   INT          DEFAULT 0,
    FOREIGN KEY (home_id) REFERENCES homes(id) ON DELETE CASCADE,
    UNIQUE INDEX idx_home_hour (home_id, hour_start)
) ENGINE=InnoDB;

-- Daily aggregated summaries
CREATE TABLE IF NOT EXISTS daily_summary (
    id              BIGINT AUTO_INCREMENT PRIMARY KEY,
    home_id         INT          NOT NULL,
    day_date        DATE         NOT NULL,
    avg_pm1         FLOAT        DEFAULT NULL,
    avg_pm25        FLOAT        DEFAULT NULL,
    avg_pm10        FLOAT        DEFAULT NULL,
    avg_co2         FLOAT        DEFAULT NULL,
    avg_temperature FLOAT        DEFAULT NULL,
    avg_humidity    FLOAT        DEFAULT NULL,
    min_temperature FLOAT        DEFAULT NULL,
    max_temperature FLOAT        DEFAULT NULL,
    min_humidity    FLOAT        DEFAULT NULL,
    max_humidity    FLOAT        DEFAULT NULL,
    max_co2         FLOAT        DEFAULT NULL,
    mould_risk_score FLOAT       DEFAULT NULL,       -- 0-100 daily score
    reading_count   INT          DEFAULT 0,
    FOREIGN KEY (home_id) REFERENCES homes(id) ON DELETE CASCADE,
    UNIQUE INDEX idx_home_day (home_id, day_date)
) ENGINE=InnoDB;

-- Mould & damp risk assessments
CREATE TABLE IF NOT EXISTS mould_assessments (
    id              BIGINT AUTO_INCREMENT PRIMARY KEY,
    home_id         INT          NOT NULL,
    assessed_at     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    period_start    DATETIME     NOT NULL,
    period_end      DATETIME     NOT NULL,
    risk_score      FLOAT        NOT NULL,            -- 0-100
    risk_level      ENUM('LOW','MODERATE','HIGH','CRITICAL') NOT NULL,
    humidity_score  FLOAT        DEFAULT NULL,         -- component score
    temperature_score FLOAT      DEFAULT NULL,
    ventilation_score FLOAT      DEFAULT NULL,
    duration_score  FLOAT        DEFAULT NULL,
    dew_point_avg   FLOAT        DEFAULT NULL,
    details_json    JSON         DEFAULT NULL,         -- detailed breakdown
    FOREIGN KEY (home_id) REFERENCES homes(id) ON DELETE CASCADE,
    INDEX idx_home_assessed (home_id, assessed_at)
) ENGINE=InnoDB;

-- Notifications / alerts sent to users
CREATE TABLE IF NOT EXISTS notifications (
    id              BIGINT AUTO_INCREMENT PRIMARY KEY,
    home_id         INT          NOT NULL,
    created_at      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    notification_type ENUM('MOULD_RISK','HIGH_CO2','LOW_TEMP','HIGH_HUMIDITY','PM_ALERT','INFO') NOT NULL,
    severity        ENUM('INFO','WARNING','ALERT','CRITICAL') NOT NULL,
    title           VARCHAR(256) NOT NULL,
    message         TEXT         NOT NULL,
    is_read         BOOLEAN      NOT NULL DEFAULT FALSE,
    read_at         DATETIME     DEFAULT NULL,
    FOREIGN KEY (home_id) REFERENCES homes(id) ON DELETE CASCADE,
    INDEX idx_home_unread (home_id, is_read, created_at)
) ENGINE=InnoDB;

-- Home rankings (recalculated periodically)
CREATE TABLE IF NOT EXISTS home_rankings (
    id              BIGINT AUTO_INCREMENT PRIMARY KEY,
    home_id         INT          NOT NULL,
    period_type     ENUM('DAILY','WEEKLY','MONTHLY') NOT NULL,
    period_start    DATE         NOT NULL,
    overall_score   FLOAT        NOT NULL,             -- 0-100 (100 = best)
    rank_position   INT          DEFAULT NULL,
    total_homes     INT          DEFAULT NULL,
    air_quality_score FLOAT      DEFAULT NULL,
    humidity_score  FLOAT        DEFAULT NULL,
    ventilation_score FLOAT      DEFAULT NULL,
    temperature_score FLOAT      DEFAULT NULL,
    FOREIGN KEY (home_id) REFERENCES homes(id) ON DELETE CASCADE,
    UNIQUE INDEX idx_home_period (home_id, period_type, period_start)
) ENGINE=InnoDB;

-- Insert a default home for the existing RPi
INSERT INTO homes (device_id, home_name, location_desc)
VALUES ('00000000db5b17e8', 'Home 1', 'Default home - first RPi device')
ON DUPLICATE KEY UPDATE home_name = home_name;
