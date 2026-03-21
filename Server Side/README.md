# IAA Server Side — Indoor Air Quality Monitoring Platform

Server-side infrastructure that receives sensor telemetry from Raspberry Pi devices via **MQTT** (and/or **HTTP**), stores it in **MySQL**, analyses **mould and damp risk** based on UK building standards, and provides a **web dashboard** with charts, notifications, and home rankings — all deployable with a single `docker compose up`.

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                        DOCKER COMPOSE                               │
│                                                                     │
│  ┌──────────────┐   ┌────────────────────┐   ┌──────────────────┐  │
│  │  Mosquitto   │   │    FastAPI Backend  │   │  Web Dashboard   │  │
│  │  MQTT Broker │──▶│                    │   │  (Nginx + JS)    │  │
│  │  :1883 :9001 │   │  • MQTT Subscriber │   │     :8080        │  │
│  └──────────────┘   │  • REST API        │   └────────┬─────────┘  │
│                     │  • Mould Analysis  │            │ /api/*     │
│  ┌──────────────┐   │  • Scheduler       │◀───────────┘ (proxy)    │
│  │    MySQL     │◀──│  • Notifications   │                         │
│  │   :3306      │   │     :8000          │                         │
│  └──────────────┘   └────────────────────┘                         │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
         ▲                     ▲
         │ MQTT                │ HTTP POST
     ┌───┴─────────────────────┴───┐
     │     Raspberry Pi (RPi)      │
     │  PMS5003 + SCD4x sensors    │
     │  Pi_PM_CO2_data.py          │
     └─────────────────────────────┘
```

### Services

| Service | Image | Port | Purpose |
|---------|-------|------|---------|
| **mosquitto** | eclipse-mosquitto:2 | 1883 (MQTT), 9001 (WebSocket) | MQTT broker — receives telemetry from RPi devices |
| **mysql** | mysql:8.0 | 3306 | Persistent storage for all sensor data, assessments, notifications |
| **backend** | Custom (Python 3.11 + FastAPI) | 8000 | MQTT subscriber, REST API, mould analysis engine, scheduler |
| **web-dashboard** | Custom (Nginx + static HTML/JS) | 8080 | User-facing dashboard with charts, rankings, alerts |

---

## Quick Start

### Prerequisites
- Docker & Docker Compose installed
- Git (to clone this repo)

### 1. Start the server

```bash
cd "Server Side"
docker compose up -d --build
```

This starts all 4 services. MySQL will auto-initialize the schema on first run.

### 2. Verify it's running

```bash
# Health check
curl http://localhost:8000/health
# → {"status": "ok"}

# API docs (Swagger UI)
# Open in browser: http://localhost:8000/docs

# Web dashboard
# Open in browser: http://localhost:8080
```

### 3. Import historical CSV data

```bash
# From your desktop/laptop — point to the Sensing layer output folder
pip install requests

python scripts/import_csv.py \
    --folder "../Sensing layer/output" \
    --device-id 00000000db5b17e8 \
    --api http://localhost:8000
```

This imports all daily CSV files + `send_this.csv` into the database.

### 4. Configure the RPi to send MQTT

On the Raspberry Pi, modify `Pi_PM_CO2_data.py` to add MQTT publishing (see Sensing layer README for details), pointing to your server's IP:

```python
MQTT_BROKER = 'your-server-ip'
MQTT_PORT = 1883
MQTT_TOPIC = 'sensors/homes/00000000db5b17e8/data'
```

---

## Database Schema

### Tables

| Table | Purpose |
|-------|---------|
| `homes` | Registry of RPi devices / homes — each device_id is a unique home |
| `readings_<device_id>` | Per-device raw 10-second readings (PM1, PM2.5, PM10, CO2, Temp, RH) — one table per registered device |
| `hourly_summary` | Aggregated hourly averages (auto-computed by scheduler) |
| `daily_summary` | Aggregated daily averages + mould risk score |
| `mould_assessments` | Full risk assessment results with component scores |
| `notifications` | Alerts sent to users (mould risk, high CO2, low temp, etc.) |
| `home_rankings` | Periodic rankings comparing all homes |

### Multi-Home Design

Each Raspberry Pi device is registered as a **home** (via `device_id` = RPi serial number). All sensor data is linked to a home via `home_id` foreign key. When you install a new RPi in a new home:

1. The RPi sends MQTT data with its `device_id`
2. The backend **auto-registers** it as a new home
3. Or you register manually via API: `POST /api/homes/`

---

## REST API Endpoints

### Homes
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/homes/` | List all registered homes |
| POST | `/api/homes/` | Register a new home/device |
| GET | `/api/homes/{device_id}` | Get home details |

### Readings
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/readings/` | Submit a single reading (HTTP alternative to MQTT) |
| POST | `/api/readings/bulk` | Bulk import readings (for CSV import, max 10k rows) |
| GET | `/api/readings/{device_id}` | Get raw readings (with ?start, ?end, ?limit) |
| GET | `/api/readings/{device_id}/hourly` | Get hourly aggregated data |
| GET | `/api/readings/{device_id}/daily` | Get daily aggregated data |

### Mould Analysis
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/analysis/{device_id}/mould-risk?hours=24` | Trigger mould risk assessment |
| GET | `/api/analysis/{device_id}/mould-history` | Past assessment results |

### Notifications
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/notifications/{device_id}` | Get notifications (?unread_only=true) |
| PATCH | `/api/notifications/{id}/read` | Mark notification as read |

### Rankings
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/rankings/DAILY` | Daily home rankings |
| GET | `/api/rankings/WEEKLY` | Weekly home rankings |
| GET | `/api/rankings/MONTHLY` | Monthly home rankings |

Full interactive API docs at: **http://localhost:8000/docs**

---

## MQTT Topic Structure

```
sensors/homes/{device_id}/data
```

### Expected JSON Payload

```json
{
    "device_id": "00000000db5b17e8",
    "timestamp": "2026-03-06 19:29:21",
    "pm1": 0,
    "pm25": 1,
    "pm10": 1,
    "co2": 1172,
    "temperature": 23.5,
    "humidity": 36.0
}
```

The backend subscribes to `sensors/homes/+/data` and automatically:
1. Looks up (or auto-registers) the device
2. Inserts the reading into the device's own `readings_<device_id>` table
3. The scheduler aggregates data hourly and daily

---

## Mould & Damp Risk Analysis

### Methodology

Based on UK building standards and research:

| Reference | Standard |
|-----------|----------|
| CIBSE Guide A | Indoor RH 40-70%, temperature >= 18°C |
| BS 5250:2021 | Management of moisture in buildings |
| BS EN ISO 13788 | Hygrothermal performance, surface humidity |
| BRE Report BR 262 | Thermal insulation: avoiding risks |
| WHO 2009 | Guidelines for indoor air quality: dampness and mould |
| HHSRS | Housing Health and Safety Rating System |

### Risk Scoring (0-100)

| Component | Max Points | What It Measures |
|-----------|-----------|------------------|
| **Humidity** | 35 | Average RH, peak RH, time above 70% |
| **Temperature** | 25 | Average and minimum temp vs 18°C threshold |
| **Ventilation (CO2)** | 20 | Average/peak CO2 as proxy for ventilation |
| **Duration** | 10 | How long bad conditions persist |
| **PM (Air Quality)** | 10 | Elevated PM may indicate existing spores |
| **Total** | **100** | |

### Risk Levels

| Score | Level | Meaning |
|-------|-------|---------|
| 0–25 | **LOW** | Good conditions — keep monitoring |
| 26–50 | **MODERATE** | Some concern — monitor closely |
| 51–75 | **HIGH** | Action recommended — improve ventilation/heating |
| 76–100 | **CRITICAL** | Immediate action — dehumidify, fix leaks, heat |

### Dew Point Calculation

The system calculates dew point using the Magnus formula:

$$T_{dew} = \frac{b \cdot \alpha}{a - \alpha}, \quad \alpha = \frac{a \cdot T}{b + T} + \ln\left(\frac{RH}{100}\right)$$

Where $a = 17.27$, $b = 237.7°C$. When room temperature approaches the dew point, condensation occurs on cold surfaces — a primary cause of damp and mould.

### Automatic Notifications

When a risk assessment returns **HIGH** or **CRITICAL**, the system automatically creates a notification with:
- The risk score and level
- Specific actionable recommendations (e.g., "Open windows", "Use dehumidifier", "Heat to 18°C")

---

## Web Dashboard Features

Access at **http://localhost:8080**

### Sections
1. **Home Selector** — Switch between registered homes/devices
2. **Mould Risk Gauge** — Current risk score (0-100) with colour coding and breakdown
3. **Recommendations** — Human-readable advice based on the latest assessment
4. **Live Readings** — Latest PM2.5, PM10, CO2, Temperature, Humidity, Dew Point
5. **Sensor Trend Charts** — Temperature, Humidity, CO2, PM2.5 over Day/Week/Month
6. **Mould Risk History** — Bar chart of past risk assessments
7. **Home Rankings** — Leaderboard comparing all homes (Daily/Weekly/Monthly)
8. **Notifications** — Alert feed with severity icons

### Charts
- Powered by Chart.js
- Time-series with day / week / month toggle
- Hourly resolution for day/week, daily resolution for month

---

## Scheduled Jobs

The backend runs these background jobs automatically:

| Job | Schedule | What It Does |
|-----|----------|--------------|
| `aggregate_hourly` | Every 30 minutes | Calculates hourly avg/min/max for all homes |
| `aggregate_daily` | Daily at 00:15 | Calculates daily summaries |
| `run_all_assessments` | Daily at 01:00 | Runs mould risk assessment for every active home |
| `compute_rankings` | Daily at 01:30 | Ranks all homes by indoor environment quality |

---

## Folder Structure

```
Server Side/
├── docker-compose.yml              # Orchestrates all services
├── .env                            # Environment variables (credentials, thresholds)
│
├── mosquitto/
│   └── config/
│       └── mosquitto.conf          # MQTT broker configuration
│
├── mysql/
│   └── init/
│       └── 01-schema.sql           # Database schema (auto-runs on first start)
│
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app/
│       ├── main.py                 # FastAPI app entry point + lifespan
│       ├── config.py               # Settings from .env
│       ├── database.py             # Async SQLAlchemy engine
│       ├── models.py               # ORM models
│       ├── schemas.py              # Pydantic request/response schemas
│       ├── mqtt_client.py          # MQTT subscriber → DB
│       ├── mould_analysis.py       # UK-standards mould risk engine
│       ├── scheduler.py            # Background aggregation & ranking jobs
│       └── routers/
│           ├── devices.py          # /api/homes/*
│           ├── readings.py         # /api/readings/*
│           ├── analysis.py         # /api/analysis/*
│           └── notifications.py    # /api/notifications/* + /api/rankings/*
│
├── web-dashboard/
│   ├── Dockerfile
│   ├── nginx.conf                  # Reverse proxy config
│   └── static/
│       ├── index.html              # Dashboard HTML
│       ├── css/style.css           # Styles
│       └── js/app.js               # Dashboard JavaScript
│
└── scripts/
    └── import_csv.py               # Import historical CSV → database
```

---

## Configuration (.env)

| Variable | Default | Description |
|----------|---------|-------------|
| `MYSQL_ROOT_PASSWORD` | `changeme_root_2026` | MySQL root password |
| `MYSQL_DATABASE` | `iaa_sensor_db` | Database name |
| `MYSQL_USER` | `iaa_app` | Application DB user |
| `MYSQL_PASSWORD` | `changeme_app_2026` | Application DB password |
| `MQTT_BROKER_HOST` | `mosquitto` | MQTT broker hostname (Docker service name) |
| `MQTT_BROKER_PORT` | `1883` | MQTT port |
| `MQTT_TOPIC_PREFIX` | `sensors/homes` | MQTT topic prefix |
| `MOULD_RISK_RH_WARNING` | `65` | RH% warning threshold |
| `MOULD_RISK_RH_HIGH` | `75` | RH% high-risk threshold |
| `MOULD_RISK_RH_CRITICAL` | `85` | RH% critical threshold |
| `CO2_WARNING` | `1000` | CO2 ppm warning threshold |
| `TEMP_LOW_WARNING` | `16` | Temperature °C low warning |
| `TEMP_LOW_CRITICAL` | `12` | Temperature °C critical low |

**Important:** Change all `changeme_*` values before deploying to production.

---

## Connecting Mobile App (Future)

The REST API is ready for a mobile app (iOS / Android). Key endpoints for the mobile app:

```
GET  /api/homes/                           → List user's homes
GET  /api/readings/{device_id}?limit=1     → Latest reading
POST /api/analysis/{device_id}/mould-risk  → Trigger assessment
GET  /api/notifications/{device_id}        → Push notification feed
GET  /api/rankings/DAILY                   → Leaderboard
GET  /api/readings/{device_id}/daily       → Charts data
```

The API supports CORS and returns JSON — compatible with any HTTP client (Swift URLSession, Kotlin Retrofit, Flutter http, React Native fetch).

---

## Production Checklist

- [ ] Change all passwords in `.env`
- [ ] Set `allow_origins` in CORS middleware to your domain only
- [ ] Set `allow_anonymous false` in mosquitto.conf and configure MQTT auth
- [ ] Add TLS/SSL to MQTT (port 8883) and HTTPS to Nginx
- [ ] Set up a reverse proxy (Nginx/Caddy) in front with Let's Encrypt SSL
- [ ] Configure log rotation for Mosquitto and backend logs
- [ ] Add database backups (mysqldump cron job)
- [ ] Consider adding authentication (JWT) to the REST API for mobile app
