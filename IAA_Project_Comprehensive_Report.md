# IAA Indoor Air Quality Monitoring System
## Comprehensive Project Report — Architecture, Operations, and Future AI Vision

**Developed by Mr. Suhas Devmane | COMSC, Cardiff University, UK | March 2026**

![IAA Logo](files/IIA%20logo.png)

---

> *This report covers the complete design, working principles, technical architecture, user-facing features, decision-making engine, deployment strategy, and future AI roadmap of the IAA Indoor Air Quality Monitoring System. It is authored for use in PowerPoint presentations, NotebookLM video generation, and academic submission.*

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Problem Definition — Why Indoor Air Quality Matters](#2-problem-definition)
3. [The Solution — IAA System Overview](#3-the-solution)
4. [Target Audience and Beneficiaries](#4-target-audience)
5. [System Architecture — Five-Layer Microservices Platform](#5-system-architecture)
6. [Layer 1 — Hardware and Sensing](#6-hardware-and-sensing)
7. [Layer 2 — Data Ingestion (HTTP and MQTT)](#7-data-ingestion)
8. [Layer 3 — Backend Engine (FastAPI + Database + Scheduler)](#8-backend-engine)
9. [The Mould and Damp Risk Analysis Engine](#9-mould-risk-engine)
10. [Health Guidance Thresholds and Standards](#10-health-thresholds)
11. [Alert and Notification System](#11-alert-system)
12. [Layer 4 — Admin Portal (Web Dashboard)](#12-admin-portal)
13. [Layer 5 — User-Facing Applications](#13-user-applications)
14. [App 1 — Windows Server Manager](#14-windows-server-manager)
15. [App 2 — Android User App](#15-android-app)
16. [App 3 — Raspberry Pi Desktop App](#16-rpi-app)
17. [Database Architecture and Schema](#17-database-schema)
18. [Background Scheduler and Automated Tasks](#18-background-scheduler)
19. [Security and Privacy Architecture](#19-security-privacy)
20. [REST API Reference](#20-api-reference)
21. [Deployment Options and Topologies](#21-deployment)
22. [End-to-End Data Flow — From Sensor to User Alert](#22-end-to-end-flow)
23. [Admin Operational Workflow](#23-admin-workflow)
24. [Current Limitations of Rule-Based Decision Making](#24-current-limitations)
25. [Future Vision — AI-Driven Predictive Engine](#25-future-ai-vision)
26. [Production Roadmap and Scalability](#26-production-roadmap)
27. [Summary and Conclusion](#27-summary)

---

## 1. Executive Summary

The **IAA (Indoor Air Analysis) System** is a full-stack IoT platform developed to continuously monitor, analyse, and predict indoor air quality conditions inside smart homes and residential buildings. The system addresses a critical and often overlooked public health challenge: the silent buildup of mould, dampness, elevated CO2, and harmful particulate matter inside poorly ventilated, modern, energy-efficient homes.

The platform operates across multiple hardware and software layers:
- **Physical IoT sensing nodes** built on Raspberry Pi devices capture real-time air quality data every 10 seconds.
- A **centralised server** — deployable via Docker on cloud infrastructure or as a self-contained Windows application — processes this data, evaluates it against established health and building standards, and triggers intelligent alerts.
- **Web portals, an Android app, and a Raspberry Pi desktop app** deliver insights directly to both property administrators (councils, housing associations, building owners) and individual tenants.

Currently the system uses a **rule-based decision-making engine** founded on CIBSE Guide A, BS 5250, WHO, and NHS thresholds to assess risk and dispatch notifications. The **strategic roadmap** envisions replacing this rules engine with **AI/ML predictive models** trained on labelled survey data from homes with confirmed mould presence and absence — enabling the system to predict mould outbreaks days before they materialise.

---

## 2. Problem Definition — Why Indoor Air Quality Matters

### 2.1 The Silent Health Crisis in Modern Buildings

Modern homes are built with increasing airtightness to improve energy efficiency. While beneficial for heating costs, this sealing effect traps moisture, carbon dioxide, and airborne pollutants indoors. The consequences are measurable:

- **Over 2 million UK homes** are estimated to have significant damp or mould problems (English Housing Survey).
- The **Awaab Ishak tragedy (Rochdale, 2020)** — where a two-year-old died from prolonged mould exposure — became a pivotal moment, prompting the UK government to introduce **Awaab's Law**, requiring social landlords to fix damp and mould hazards within strict timeframes.
- **NHS England** estimates that cold, damp homes cost the health service over **£1.4 billion per year** in treatment costs.
- Building fabric deterioration from unchecked damp can reduce property value by **10-25%**.

### 2.2 The Four Key Environmental Hazards

The IAA system monitors and assesses four primary indoor air quality parameters:

#### Humidity and Mould Formation
Relative Humidity (RH) above **70%** combined with temperatures below **18°C** creates perfect germination conditions for mould spores. Mould colonies can become established within **24–48 hours** of sustained adverse conditions on susceptible surfaces such as plasterboard, soft furnishings, and behind furniture.

| RH Level | Risk Level | What Happens |
|----------|------------|--------------|
| 40–60% | Safe | Ideal range. Dust mites suppressed. No mould risk. |
| 60–70% | Caution | Dust mites thrive. Extended periods risky. |
| 70–80% | High Risk | Mould germination begins on cold surfaces. |
| >80% | Critical | Active mould growth highly likely within 24 hours. |

#### Carbon Dioxide (CO2) and Ventilation
CO2 is the primary proxy for indoor ventilation quality. Every occupied room generates CO2 through breathing. When windows are closed and ventilation is poor, CO2 accumulates rapidly.

| CO2 Level | Meaning | Health Impact |
|-----------|---------|---------------|
| <800 ppm | Well ventilated | Ideal. Fresh air exchange adequate. |
| 800–1000 ppm | Moderate | Acceptable. CIBSE Guide A threshold. |
| 1000–1500 ppm | Poor ventilation | Fatigue, headaches, reduced cognitive function. |
| >1500 ppm | Very poor | WHO danger threshold. Significant health risk. |
| >2000 ppm | Dangerous | Severe drowsiness, accelerated mould conditions. |

Poor ventilation also means moisture produced by cooking, bathing, and breathing cannot escape — directly driving humidity upward and creating the compounding effect that leads to mould.

#### Particulate Matter (PM1, PM2.5, PM10)
Microscopic airborne particles from cooking, combustion, and — critically — **existing mould spore release** directly irritate lung tissue.

| Particle Type | Size | Sources | WHO Guideline (24h) |
|--------------|------|---------|---------------------|
| PM1 | <1 µm | Combustion, mould spores | Monitored |
| PM2.5 | <2.5 µm | Cooking, smoke, mould | 15 µg/m³ |
| PM10 | <10 µm | Dust, pollen, mould | 45 µg/m³ |

Elevated PM2.5 in a home with no obvious combustion source is a strong indicator of active mould spore circulation — meaning the system can detect mould indirectly through its PM signature even before visible growth appears.

#### Temperature and Condensation
The NHS recommends a minimum indoor temperature of **18°C** for living areas, with **21°C** for bedrooms where vulnerable occupants sleep. Below these levels:
- Cold wall surfaces create **condensation points** where water vapour deposits.
- The **dew point** — the temperature at which air becomes fully saturated — moves closer to room temperature, causing moisture to precipitate on window frames, external walls, and cold bridges in the building fabric.
- Under **HHSRS (Housing Health and Safety Rating System)**, temperatures below 16°C represent a Category 1 hazard — legally actionable by local authorities.

### 2.3 The Regulatory and Compliance Context

The IAA system was designed within the framework of UK and international standards:

| Standard | Relevance |
|---------|-----------|
| **CIBSE Guide A** | Recommended indoor RH 40–70%, temperature ≥18°C |
| **BS 5250:2021** | Management of moisture in buildings |
| **BS EN ISO 13788** | Hygrothermal performance — surface temperature to avoid critical humidity |
| **BRE Report BR 262** | Thermal insulation — avoiding risks |
| **WHO IAQ Guidelines (2009)** | Indoor Air Quality: Dampness and Mould |
| **HHSRS** | Housing Health and Safety Rating System — damp and mould growth hazard |
| **Awaab's Law (2023)** | Statutory timeframes for damp and mould remediation in social housing |
| **ASHRAE Standard 62.1** | Ventilation for Acceptable Indoor Air Quality |

---

## 3. The Solution — IAA System Overview

### 3.1 Core Concept

The IAA system creates a **continuous, automated, data-driven bridge** between the physical environment of a home and the people responsible for keeping that environment healthy. The core value proposition is:

> *Know before the mould grows. Act before the damage occurs. Protect health proactively.*

### 3.2 What the System Does

| Capability | Description |
|-----------|-------------|
| **Real-time telemetry** | Reads temperature, humidity, CO2, PM1, PM2.5, PM10 every 10 seconds from IoT sensors |
| **Mould risk scoring** | Calculates a 0–100 risk score based on UK building and health standards |
| **Automated alerts** | Triggers instant notifications when critical thresholds are breached |
| **Historical trend analysis** | Hourly and daily aggregations reveal seasonal patterns and deterioration |
| **Fleet management** | Single dashboard manages dozens to hundreds of sensor devices |
| **Gamified rankings** | Motivates healthy habits by comparing homes' air quality scores |
| **Advanced analytics** | Statistical anomaly detection, trend slopes, cross-device correlations |
| **Report generation** | 7/30-day compliance reports for property managers and councils |
| **Multi-platform access** | Web dashboards, Android app, Raspberry Pi display, Windows Manager |

### 3.3 System at a Glance

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        IAA SYSTEM OVERVIEW                              │
│                                                                         │
│   SENSING LAYER          SERVER LAYER              ACCESS LAYER         │
│                                                                         │
│  ┌─────────────┐    HTTP/MQTT    ┌─────────────┐   ┌──────────────┐    │
│  │ Raspberry Pi │ ─────────────► │  FastAPI    │ ► │ Admin Portal │    │
│  │ + Sensors   │                │  Backend    │   │ (Web :3000)  │    │
│  │ (PM, CO2,   │                │  + MariaDB  │   └──────────────┘    │
│  │  Temp, RH)  │                │  + Mosquitto│   ┌──────────────┐    │
│  └─────────────┘                │  + Scheduler│ ► │ User Portal  │    │
│                                └─────────────┘   │ (Web :3001)  │    │
│                                       │           └──────────────┘    │
│                                       │           ┌──────────────┐    │
│                                       └─────────► │ Android App  │    │
│                                                   └──────────────┘    │
│                                                   ┌──────────────┐    │
│                                                   │  RPI Desktop │    │
│                                                   │  App         │    │
│                                                   └──────────────┘    │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 4. Target Audience and Beneficiaries

The IAA system is designed with a dual-tier approach, serving both macro-level property management and individual household well-being.

### 4.1 Primary Administrators — Councils, Housing Associations, Property Companies

Organisations responsible for managing residential properties — including local councils, registered housing providers, private lettings companies, and building community owners — use the system to:

- Monitor an entire portfolio of homes from a **single Admin Portal dashboard**.
- Identify at-risk properties proactively, before tenants report problems or legal complaints arise.
- Prioritise maintenance resources based on **objective, data-driven risk scores** rather than tenant self-reporting.
- Demonstrate compliance with **HHSRS, Awaab's Law**, and environmental health standards.
- Generate compliance documentation (7-day and 30-day reports) for regulatory submissions.
- Issue targeted remediation advice backed by sensor evidence.
- Track the effectiveness of interventions (e.g., installing a dehumidifier or improving ventilation) through measurable before-and-after data.

### 4.2 Tenants and Homeowners — End Users

Individual residents benefit from:

- **Real-time visibility** into their home's air quality — accessible via Android phone, Raspberry Pi display, or any web browser.
- **Mould risk alerts** before conditions become visible, enabling early intervention.
- **Actionable recommendations** ("Open windows to reduce CO2", "Use a dehumidifier — humidity is 78%") that translate technical data into practical daily actions.
- **Gamified rankings** that compare their home's air quality against neighbours' or other homes in their building, encouraging healthy ventilation habits through positive competition.
- **Historical charts** showing how conditions have evolved over 24 hours, 7 days, or 30 days.

### 4.3 Use Case Scenarios

| Organisation Type | Scale | Use Case |
|------------------|-------|---------|
| Local council | 100–10,000 homes | Monitor all social housing stock; comply with Awaab's Law |
| Housing association | 50–500 homes | Proactive maintenance scheduling based on risk scores |
| Private lettings company | 10–100 properties | Evidence-based property management; reduce liability |
| Building community owner | 10–50 units (e.g., apartment block) | Monitor shared building conditions, protect property value |
| Individual homeowner | 1–5 rooms | Personal health monitoring; detect problems early |
| University/research body | Variable | Longitudinal study of indoor air quality and health outcomes |

---

## 5. System Architecture — Five-Layer Microservices Platform

The IAA system is built on a **five-service microservices architecture**. Each service is independently containerised, deployable via Docker Compose or embedded within a standalone Windows application.

### 5.1 Service Map

| Service | Port | Technology | Role |
|---------|------|-----------|------|
| **MariaDB** | 3307 | MySQL 8.0 / MariaDB | Relational database — all sensor readings, device registry, assessments, alerts, rankings |
| **Mosquitto** | 1883 / 9001 | Eclipse MQTT 3.1.1 | Real-time message broker for IoT sensor data ingestion |
| **FastAPI Backend** | 8000 | Python / FastAPI / SQLAlchemy | Central API — data ingestion, risk analysis, alert generation, scheduled jobs |
| **Admin Portal** | 3000 | NGINX + HTML5/CSS/JS | Fleet dashboard for administrators — 6 sections covering all management functions |
| **User Portal** | 3001 | NGINX + HTML5/CSS/JS | Individual home view for tenants — 7 tabs covering readings, risk, alerts, rankings |

All five services communicate over a dedicated internal Docker network (`iaa-network`), completely isolated from external network traffic except through controlled port bindings.

### 5.2 Architectural Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                    IAA Server Platform                          │
│                                                                 │
│   ┌──────────────┐  ┌──────────────┐  ┌──────────────────────┐  │
│   │  MariaDB     │  │  Mosquitto   │  │  FastAPI Backend     │  │
│   │  Port 3307   │◄─┤  Port 1883   │◄─┤  Port 8000           │  │
│   │  (Database)  │  │  (MQTT)      │  │  (REST API + Jobs)   │  │
│   └──────┬───────┘  └──────────────┘  └──────────┬───────────┘  │
│          │                                        │              │
│          └────────────────────────────────────────┘              │
│                              │                                   │
│          ┌─────────────────────────────────────┐                │
│          │         Data Layer (MariaDB)         │                │
│          │  homes | readings_* | hourly_summary │                │
│          │  daily_summary | mould_assessments   │                │
│          │  notifications | home_rankings       │                │
│          └─────────────────────────────────────┘                │
│                                                                 │
│   ┌──────────────────────┐  ┌──────────────────────────────┐    │
│   │  Admin Portal        │  │  User Portal                 │    │
│   │  Port 3000           │  │  Port 3001                   │    │
│   │  (Owner Dashboard)   │  │  (Tenant Dashboard)          │    │
│   └──────────────────────┘  └──────────────────────────────┘    │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
          ▲                                        ▲
          │ HTTP POST / MQTT                       │ HTTP/HTTPS
          │                                        │
    ┌─────────────┐                       ┌────────────────┐
    │ Raspberry Pi│                       │  End Users     │
    │ Sensors     │                       │  (Android,     │
    │ (14+ homes) │                       │   RPI, Web)    │
    └─────────────┘                       └────────────────┘
```

---

## 6. Layer 1 — Hardware and Sensing

![Raspberry Pi Hardware Setup 1](files/RaspberryPI-1.jpeg)

### 6.1 The IoT Sensor Node

Each monitored home or room is equipped with a **Raspberry Pi-based IoT sensor node**. These devices operate as autonomous, always-on environmental monitoring stations. They collect multi-parameter air quality data every 10 seconds and transmit it to the central server continuously.

The Raspberry Pi was selected for this role because:
- It provides GPIO pins and I2C/UART interfaces for connecting multiple sensors.
- It runs a full Linux OS (Raspberry Pi OS), enabling Python-based data collection and network communication.
- It is cost-effective, compact, and widely supported.
- It can simultaneously run the sensor data collection process and display an air quality dashboard on a connected screen.

### 6.2 Sensor Hardware

The sensor nodes integrate multiple environmental sensors:

| Sensor | Parameter | Interface | Resolution | Range |
|--------|-----------|-----------|------------|-------|
| **SDS011** | PM2.5, PM10 | UART (Serial) | 0.3 µg/m³ | 0–999.9 µg/m³ |
| **SCD41** | CO2, Temperature, Relative Humidity | I2C | 1 ppm / 0.1°C / 0.1% | 400–5000 ppm |
| **DHT22** | Temperature, Humidity (backup) | GPIO | 0.5°C / 1% RH | –40 to 80°C |
| **Enviro+ HAT** | PM1, PM2.5, PM10, temperature, pressure | I2C + SPI | — | Combined multi-sensor |

Together, these sensors measure six distinct parameters:
- **PM1** — Ultra-fine particles (sub-micron; includes combustion byproducts)
- **PM2.5** — Fine respirable particles (cooking smoke, mould spores, outdoor pollution)
- **PM10** — Coarse particles (dust, pollen, larger mould fragments)
- **CO2** — Carbon dioxide in parts per million (ventilation quality proxy)
- **Temperature** — Ambient room temperature in °C
- **Relative Humidity** — Moisture content of air as a percentage

### 6.3 Data Collection Script

The Python data collection script (`Pi_PM_CO2_TRH.py`) runs continuously on the Raspberry Pi. It:

1. Initialises serial communication with the SDS011 PM sensor on the UART bus.
2. Initialises I2C communication with the SCD41 CO2/temperature/humidity sensor.
3. Reads all sensor values every 10 seconds.
4. Packages the readings into a JSON payload containing the device ID, UTC timestamp, and all six measured parameters.
5. Transmits the payload to the central server via **HTTP POST** to the `/api/readings/` endpoint or via **MQTT** to the Mosquitto broker.
6. Logs any transmission errors and retries automatically.

This script runs in the background as a continuous process, designed for 24/7 operation without human intervention. The Raspberry Pi device ID (a unique 16-character hexadecimal hardware serial number, e.g., `00000000db5b17e9`) serves as the globally unique device identifier across the entire system.

![Raspberry Pi Hardware Setup 2](files/RaspberryPI-2.jpeg)
![Raspberry Pi Hardware Setup 3](files/RaspberryPI-3.jpeg)
![Raspberry Pi Hardware Setup 4](files/RaspberryPI-4.jpeg)

---

## 7. Layer 2 — Data Ingestion (HTTP and MQTT)

The system supports two parallel data ingestion pathways, allowing flexibility based on network conditions and deployment requirements.

### 7.1 HTTP REST API (Primary Method)

Raspberry Pi devices send data as JSON payloads via HTTP POST to the FastAPI backend:

**Endpoint:** `POST /api/readings/`

**Payload:**
```json
{
  "device_id": "00000000db5b17e9",
  "recorded_at": "2026-03-21T10:30:00",
  "pm1": 5.2,
  "pm25": 8.1,
  "pm10": 12.3,
  "co2": 650.0,
  "temperature": 21.5,
  "humidity": 55.0
}
```

HTTP POST is the primary method because:
- It works on any network (WiFi, mobile, VPN, Cloudflare tunnel).
- The server can validate the payload and return an immediate HTTP status code confirming receipt.
- It requires only outbound connectivity from the Raspberry Pi — no firewall configuration is needed at the sensor side.

#### Bulk Ingestion
For importing historical data or batch uploads, up to **10,000 readings** can be submitted in a single request:

**Endpoint:** `POST /api/readings/bulk`

This is useful for onboarding a sensor that has been collecting data locally without network access, or for importing historical survey data used in AI model training.

### 7.2 MQTT (Alternative Real-Time Method)

For environments where low-latency streaming is required, devices can publish directly to the embedded Mosquitto MQTT broker:

- **Topic pattern:** `iaa/{device_id}/data`
- **Payload format:** Identical JSON structure to the HTTP method
- **QoS level:** 1 (at least once delivery — guarantees the message reaches the broker)
- **WebSocket port (9001):** Enables real-time browser-based subscription for live dashboard streaming

The FastAPI backend subscribes to the wildcard topic `iaa/+/data` and processes incoming MQTT messages in exactly the same way as HTTP POST — validating, storing, and triggering threshold checks.

### 7.3 Auto-Save Architecture — Dynamic Table Creation

A key architectural feature of the data ingestion pipeline is its **automatic database table provisioning**. When a reading arrives for a device, the system:

1. Checks whether a dedicated table for this device (e.g., `readings_00000000db5b17e9`) already exists.
2. If not, **dynamically creates** a new SQL table for this device using the same schema.
3. Inserts the reading into the device's dedicated table.
4. Immediately runs threshold checks against the new values.

This design means:
- **No manual schema changes** are needed when a new sensor joins the network.
- **Each device's data is completely isolated** in its own table, enabling fast queries that do not scan unrelated device records.
- **Privacy is enforced at the database level** — a query for one device cannot accidentally surface another device's data.

---

## 8. Layer 3 — Backend Engine (FastAPI + Database + Scheduler)

### 8.1 FastAPI Application

The FastAPI backend (`backend/app/main.py`) is the central intelligence of the IAA platform. It is a high-performance, asynchronous Python web API built on:

- **FastAPI 0.115.0** — ASGI-based web framework with automatic OpenAPI/Swagger documentation generation
- **SQLAlchemy (async)** — Object-Relational Mapper for all database interactions
- **aiomysql** — Asynchronous MySQL driver for non-blocking database operations
- **Pydantic 2.9.0** — Strict data validation for all API request and response schemas
- **paho-mqtt 2.1.0** — MQTT client for subscribing to the Mosquitto broker
- **APScheduler 3.10.4** — Background task scheduler for automated aggregation and analysis jobs
- **NumPy 1.26.4** — Numerical computations for statistical analytics and risk scoring
- **python-jose + passlib** — JWT authentication and password hashing

### 8.2 API Router Structure

The backend is organised into five dedicated routers, each handling a specific domain:

| Router | Path Prefix | Responsibility |
|--------|------------|----------------|
| `readings.py` | `/api/readings/` | Sensor data ingestion, retrieval, hourly/daily summaries |
| `devices.py` | `/api/homes/` | Device registration, updates, deletion |
| `analysis.py` | `/api/analysis/` | On-demand mould risk assessments and history retrieval |
| `notifications.py` | `/api/notifications/` | Alert retrieval and read-status management |
| `owner.py` | `/api/owner/` | Admin-only fleet management, analytics, reports, manual notifications |

### 8.3 Threshold Checker — Real-Time Alert Generation

Every time a new sensor reading is saved, the backend immediately evaluates it against health thresholds. This **synchronous threshold check** happens within the same API request that receives the data — meaning alert generation occurs in real time, typically within milliseconds of data arrival.

The threshold checker evaluates:

| Parameter | Threshold | Alert Type | Severity |
|-----------|-----------|-----------|---------|
| CO2 | > 1,500 ppm | HIGH_CO2 | WARNING |
| Temperature | < 16°C | LOW_TEMP | WARNING |
| Humidity | > 75% RH | HIGH_HUMIDITY | WARNING |
| PM2.5 | > 25 µg/m³ | PM_ALERT | ALERT |

To prevent alert spam, **rate limiting** enforces a maximum of one notification per alert type per device per hour.

---

## 9. The Mould and Damp Risk Analysis Engine

This is the scientific heart of the IAA system. The engine produces a single **composite risk score (0–100)** for each home based on the most recent 24 hours of sensor data, with the score broken down into five weighted components.

### 9.1 Scientific Foundations

The scoring model is grounded in peer-reviewed building science and public health research:

| Standard / Source | Specific Contribution |
|------------------|----------------------|
| CIBSE Guide A | Recommended RH 40–70%, temperature ≥18°C for living spaces |
| BS 5250:2021 | Moisture management in buildings — condensation risk methodology |
| BS EN ISO 13788 | Hygrothermal performance — critical surface humidity methodology |
| WHO IAQ Guidelines (2009) | PM2.5 exposure limits and mould health impact evidence base |
| HHSRS | Legal minimum temperature 18°C, Category 1 hazard classification |
| BRE BR 262 | Thermal bridging and cold surface condensation risk |

The key insight from this research is that **mould risk is multi-factorial** — it is not determined by any single threshold but by the combination and duration of unfavourable conditions. A room at 75% humidity is at modest risk if warm and well-ventilated; the same humidity at 14°C with poor airflow presents severe risk.

### 9.2 The Five-Component Scoring Model

The engine scores five independent factors, each contributing a weighted maximum to the total score of 100:

| Component | Max Points | What It Measures |
|-----------|-----------|-----------------|
| **Humidity** | 35 | Average RH, peak RH, fraction of time above 70% |
| **Temperature** | 25 | Average temperature, minimum temperature reached |
| **Ventilation (CO2)** | 20 | Average CO2, peak CO2 as ventilation quality proxy |
| **Particulate Matter** | 10 | Average PM2.5 and PM10 concentrations |
| **Duration** | 10 | Sustained time in hazardous conditions |

#### Humidity Scoring (0–35 points)

| Condition | Base Points |
|----------|------------|
| Average RH ≥ 85% | 20 points |
| Average RH ≥ 75% | 15 points |
| Average RH ≥ 65% | 8 points |
| Average RH ≥ 55% | 3 points |
| Peak RH ≥ 90% | +8 bonus |
| Peak RH ≥ 80% | +5 bonus |
| Peak RH ≥ 70% | +2 bonus |
| % of readings above 70% RH | Up to +7 bonus |

**Why humidity is weighted most heavily (35%):** Humidity is the single most significant driver of mould germination. Once RH consistently exceeds 70% on a surface, mould spore activation is near-certain within 24–48 hours regardless of other factors.

#### Temperature Scoring (0–25 points)

| Condition | Points |
|----------|--------|
| Average temperature < 12°C | 18 points |
| Average temperature < 14°C | 14 points |
| Average temperature < 16°C | 10 points |
| Average temperature < 18°C | 5 points |
| Average temperature < 20°C | 2 points |
| Minimum temperature < 10°C | +7 bonus |
| Minimum temperature < 14°C | +5 bonus |
| Minimum temperature < 16°C | +3 bonus |

**Why temperature is second (25%):** Cold surfaces create condensation points. Low average temperatures mean walls, windows, and structural elements remain cold even when the air warms briefly — sustaining conditions for condensation through most of the day.

#### Ventilation / CO2 Scoring (0–20 points)

| Condition | Points |
|----------|--------|
| Average CO2 ≥ 2000 ppm | 14 points |
| Average CO2 ≥ 1500 ppm | 10 points |
| Average CO2 ≥ 1000 ppm | 5 points |
| Average CO2 ≥ 800 ppm | 2 points |
| Peak CO2 ≥ 2500 ppm | +6 bonus |
| Peak CO2 ≥ 1500 ppm | +4 bonus |
| Peak CO2 ≥ 1000 ppm | +2 bonus |

**Why CO2 as a ventilation proxy:** CO2 accumulation is the most reliable real-time indicator of air exchange rate. High CO2 means occupant-generated moisture (breathing, perspiration) is not being expelled, directly feeding humidity accumulation.

#### Particulate Matter Scoring (0–10 points)

| Condition | Points |
|----------|--------|
| Average PM2.5 ≥ 25 µg/m³ | 6 points |
| Average PM2.5 ≥ 15 µg/m³ | 4 points |
| Average PM2.5 ≥ 10 µg/m³ | 2 points |
| Average PM10 ≥ 50 µg/m³ | +4 bonus |
| Average PM10 ≥ 25 µg/m³ | +2 bonus |
| Average PM10 ≥ 15 µg/m³ | +1 bonus |

**PM as a mould indicator:** Elevated PM in the absence of cooking or combustion activity is a strong signature of existing mould spore release — meaning PM scores act as a downstream detector that can identify mould already present.

#### Duration Scoring (0–10 points)

Duration recognises that **mould germination requires sustained conditions, not just momentary peaks**. Research shows that mould colonies require a minimum of 6 consecutive hours of adverse conditions to establish.

Duration score is calculated as a weighted fraction of the 24-hour assessment window:
- 70% weight on hours where RH > 70%
- 30% weight on hours where temperature < 16°C

A home spending 12 of 24 hours above 70% RH scores significantly higher than one that spikes briefly then recovers.

### 9.3 Dew Point Calculation

Beyond the composite score, the engine continuously computes the **dew point temperature** for each reading using the Magnus formula:

```
α = (17.27 × T) / (237.7 + T) + ln(RH / 100)
Dew Point (°C) = (237.7 × α) / (17.27 − α)
```

When the difference between room temperature and dew point falls below **3°C**, condensation on cold surfaces is thermodynamically inevitable. The system generates a specific warning alert and recommendation whenever this condition is detected.

### 9.4 Risk Categories and Interpretation

| Score Range | Risk Level | Colour | Interpretation | Recommended Action |
|------------|-----------|--------|----------------|-------------------|
| 0–25 | **LOW** | Green | Good indoor conditions | No action needed |
| 26–50 | **MODERATE** | Yellow | Some concern emerging | Monitor; improve ventilation |
| 51–75 | **HIGH** | Orange | Risk of mould development | Dehumidifier; heating; ventilation investigation |
| 76–100 | **CRITICAL** | Red | Mould growth highly likely or already present | Immediate remediation; professional inspection |

### 9.5 Automated Recommendations Engine

Based on the component scores and threshold analysis, the engine generates specific, actionable text recommendations tailored to the dominant risk factor:

| Condition Detected | Recommendation Generated |
|-------------------|--------------------------|
| Humidity critical (>85%) | "Use dehumidifiers immediately and check for water leaks or blocked drainage" |
| Humidity elevated (>70%) | "Open windows or run a dehumidifier to bring RH below 60%. Avoid drying clothes indoors" |
| Temperature too low (<16°C) | "NHS recommends heating to at least 18°C. Check insulation; refer to energy support schemes" |
| Poor ventilation (CO2 >1000 ppm) | "Open windows for 15 minutes every few hours or install trickle vents/MVHR" |
| High PM (>15 µg/m³) | "Elevated particles may indicate existing mould spores. Consider HEPA air purifier" |
| Dew point close (<3°C margin) | "Condensation very likely on cold surfaces. Wipe windows daily; improve ventilation" |
| High PM + high humidity | "Combined PM and humidity readings suggest possible active mould. Inspect walls and furniture" |

---

## 10. Health Guidance Thresholds and Standards

### 10.1 Safe Parameter Ranges

| Parameter | Ideal Range | Warning Level | Danger Level | Standard |
|-----------|------------|---------------|--------------|---------|
| **Temperature** | 18–24°C | < 16°C | < 12°C | NHS / HHSRS |
| **Humidity** | 40–60% RH | > 65% | > 80% | CIBSE / BS 5250 |
| **CO2** | < 800 ppm | > 1,000 ppm | > 1,500 ppm | CIBSE / ASHRAE |
| **PM2.5** | < 10 µg/m³ | > 15 µg/m³ | > 25 µg/m³ | WHO (2021) |
| **PM10** | < 20 µg/m³ | > 25 µg/m³ | > 50 µg/m³ | WHO (2021) |

### 10.2 Practical Remediation Guidance

| Problem | Root Cause | System Response | Recommended Solution |
|---------|-----------|-----------------|---------------------|
| High humidity (>70%) | Poor ventilation, drying clothes indoors, no extractor fans | HIGH_HUMIDITY alert; elevated humidity score | Install extractor fans; open trickle vents; avoid drying indoors |
| Low temperature (<16°C) | Poor insulation, heating off, fuel poverty | LOW_TEMP alert; elevated temperature score | Improve insulation; check heating system; energy support referral |
| High CO2 (>1500 ppm) | Sealed windows, overcrowding, no ventilation | HIGH_CO2 alert; elevated ventilation score | Install MVHR; open windows 15 min daily; check trickle vents |
| High PM2.5 (>25 µg/m³) | Cooking, mould spores, combustion | PM_ALERT; elevated PM score | Cooker hoods; HEPA purifiers; investigate mould source |
| Condensation | Temperature near dew point | Dew point alert in recommendations | Double glazing; thermal breaks; daily wiping; ventilation |

---

## 11. Alert and Notification System

The IAA notification system combines **automated threshold-based alerts** generated by the backend with **manual administrative broadcasts** dispatched by administrators — ensuring both machine-speed response and human judgement are available.

### 11.1 Alert Types

| Type | Trigger | Threshold | Severity |
|------|---------|-----------|---------|
| **HIGH_CO2** | CO2 exceeds safe limit | > 1,500 ppm | WARNING |
| **LOW_TEMP** | Temperature drops below NHS minimum | < 16°C | WARNING |
| **HIGH_HUMIDITY** | Humidity enters mould-risk zone | > 75% RH | WARNING |
| **PM_ALERT** | Particulate matter exceeds WHO guideline | PM2.5 > 25 µg/m³ | ALERT |
| **MOULD_RISK** | Daily assessment returns HIGH or CRITICAL | Score > 50 | ALERT / CRITICAL |
| **INFO** | Manual admin notification or system message | N/A | INFO |

### 11.2 Severity Levels

| Severity | Meaning | User Experience | Admin Action |
|---------|---------|-----------------|-------------|
| **INFO** | Informational | Blue badge in app | Acknowledge |
| **WARNING** | Threshold breached | Yellow badge | Investigate within 24 hours |
| **ALERT** | Significant issue | Orange badge | Corrective action within hours |
| **CRITICAL** | Immediate health risk | Red badge + urgent | Respond immediately |

### 11.3 Alert Rate Limiting

To prevent notification flooding while ensuring critical conditions are not missed:
- **Threshold alerts** (CO2, temp, humidity, PM): Maximum one notification per type per device per hour.
- **Mould risk alerts**: One per daily assessment cycle.
- **Anomaly alerts**: Deduplicated within a 6-hour window.

### 11.4 Manual Administrator Notifications

Administrators can compose and dispatch custom notifications — either to a specific device or as a fleet-wide broadcast — using the Admin Portal or directly via the API. This enables:
- Proactive tenant communication about scheduled maintenance.
- Targeted guidance when the admin identifies an issue in the analytics.
- Fleet-wide announcements about seasonal health risks (e.g., winter heating advice).

---

## 12. Layer 4 — Admin Portal (Web Dashboard)

The Admin Portal runs on port 3000 and serves as the **command centre for property administrators**. It provides six navigation sections, each designed for a specific fleet management task.

![Admin Dashboard Overview](files/ADMIN-1.png)

### 12.1 Dashboard — Fleet Health at a Glance

**URL:** `http://localhost:3000` | Navigation: Sidebar > Dashboard

The Dashboard displays four critical KPI cards and a risk distribution summary:

| KPI Card | What It Shows | How to Use It |
|---------|--------------|---------------|
| **Total Devices** | All registered sensors across the fleet | Baseline count for capacity planning |
| **Online Now** | Devices that reported data within the last 5 minutes | If lower than expected, sensors may be offline |
| **Offline** | Active devices not reporting for 5+ minutes | Drill down to identify disconnected sensors |
| **Unread Alerts** | Total unacknowledged notifications across all devices | Priority queue for daily admin review |

**Risk Distribution Panel** shows the count of devices in each risk category (LOW / MODERATE / HIGH / CRITICAL) in a visual breakdown — enabling an instant fleet-wide health assessment without reviewing individual devices.

**Daily Admin Routine:**
1. Check Dashboard KPIs each morning for fleet health overview.
2. Identify offline devices and investigate connectivity.
3. Note CRITICAL/HIGH risk device count and drill into Devices page if elevated.
4. Navigate to Alerts for overnight notification review.

### 12.2 Devices — Device Registry and Management

![Admin Devices](files/ADMIN-2.png)

**URL:** `http://localhost:3000` | Navigation: Sidebar > Devices

A searchable, filterable, sortable table of all registered sensor devices:

| Column | Information Shown |
|--------|-----------------|
| Device ID | Unique 16-character hex hardware serial number |
| Home Name | Administrator-assigned friendly name |
| Location | Physical description (room, floor, building, city) |
| Owner Email | Tenant contact for notification delivery |
| Status | Online (green dot) / Offline (grey dot) based on 5-minute heartbeat |
| Risk Level | Latest mould assessment: LOW / MODERATE / HIGH / CRITICAL |
| Last Seen | Exact timestamp of most recent sensor reading |
| Registered | Date device was first added to the system |

**Available filters:** Status (All/Online/Offline/Active/Inactive), Risk Level, Search by name/ID/location, Sort by registration date/last seen/name/ID, Pagination (25–200 devices per page).

**Device lifecycle management:**
- **Register:** Add new sensors before they begin transmitting data.
- **Rename/Update:** Change home name, location, email, or GPS coordinates at any time.
- **Toggle Active/Inactive:** Deactivate a device temporarily (e.g., tenant moves out) without deleting historical data.
- **Delete:** Permanently remove a device and all its historical data (irreversible).

### 12.3 Device Map — Geographic Risk Visualisation

![Admin Device Map](files/ADMIN-3.png)

**URL:** `http://localhost:3000` | Navigation: Sidebar > Device Map

An interactive **Leaflet.js** map displaying all GPS-registered devices as colour-coded markers:

| Marker Colour | Meaning |
|--------------|---------|
| Green | Online, LOW risk |
| Yellow | Online, MODERATE risk |
| Orange | Online, HIGH risk |
| Red | Online, CRITICAL risk |
| Grey | Offline |

Clicking any marker opens a popup showing device name, ID, online status, latest risk score, and last seen timestamp.

**Strategic value:** The map enables administrators to identify **geographic patterns** — clusters of high-risk properties in a specific street, block, or building often indicate structural issues (poor insulation, a shared damp wall, inadequate central heating) rather than individual tenant behaviour. This insight directs maintenance resources to the right buildings rather than individual units.

### 12.4 Analytics — Advanced Statistical Analysis

![Admin Analytics Part 1](files/ADMIN-4.png)
![Admin Analytics Part 2](files/ADMIN-5.png)

**URL:** `http://localhost:3000` | Navigation: Sidebar > Analytics

The Analytics page provides statistical analysis beyond basic averages, computed over a configurable lookback window of 6 to 720 hours.

#### Per-Device Statistical Metrics

For each of Temperature, Humidity, CO2, and PM2.5:

| Metric | Meaning | Why It Matters |
|--------|---------|---------------|
| **Count** | Number of readings in period | Data completeness check |
| **Mean** | Average value | Baseline environmental conditions |
| **Std Dev** | Fluctuation magnitude | Higher variability = more dynamic conditions |
| **Min / Max** | Extreme values | Identifies worst-case exposures |
| **Trend Slope** | Direction of change (+/-) | Rising humidity slope > 0.03 indicates worsening |
| **Anomaly Count** | Readings with Z-score > 2.2 | Statistical outliers requiring investigation |
| **Volatility (%)** | Coefficient of variation | >35% for PM indicates unstable air quality |

#### Composite Anomaly Index

The system computes a **Composite Anomaly Index (0–100)** per device by combining:
- CO2 anomaly count (8 points each)
- Humidity anomaly count (6 points each)
- PM anomaly count (7 points each)
- CO2 volatility above 10% (0.35× weight)
- PM volatility above 20% (0.25× weight)
- Risk score above 35 (0.4× weight)

**Anomaly levels:** LOW (0–29) → MODERATE (30–49) → HIGH (50–69) → CRITICAL (70–100)

#### Cross-Device Correlation Analysis

The analytics engine computes **Pearson correlation coefficients** across all devices to reveal which parameters most strongly drive mould risk across the fleet:

| Correlation | What It Reveals |
|------------|----------------|
| Humidity vs Risk | If >0.35: humidity is the primary risk driver fleet-wide |
| CO2 vs Risk | Whether poor ventilation directly correlates with higher risk |
| PM2.5 vs Risk | Whether particulate matter is associated with risk levels |

These fleet-level insights are converted into automated text recommendations displayed on the analytics page, enabling the admin to make portfolio-wide strategic decisions (e.g., invest in dehumidifiers rather than air purifiers if humidity-risk correlation dominates).

### 12.5 Rankings — Gamified Leaderboard

![Admin Customer Rankings](files/ADMIN-6.png)

**URL:** `http://localhost:3000` | Navigation: Sidebar > Rankings

The Rankings page shows a gamified leaderboard comparing all homes across four sub-dimensions:

| Sub-Score | Measures | Perfect Score |
|----------|---------|---------------|
| **Air Quality** | PM2.5 concentration | Clean air, minimal particulates |
| **Humidity** | Distance from ideal 40–60% RH | Well within safe humidity range |
| **Ventilation** | CO2 as air exchange proxy | CO2 well below 1,000 ppm |
| **Temperature** | Proximity to ideal 18–21°C | Comfortable, no condensation risk |

**Important:** Rankings invert the mould risk score — **100 = perfect environment**, 0 = worst conditions.

**Available periods:** Daily (yesterday's data), Weekly (7-day aggregate), Monthly (30-day aggregate).

**Strategic value for administrators:** Consistently bottom-ranked homes highlight properties where structural or behavioural issues persist. Sharing rankings with tenants (appropriately anonymised) motivates ventilation behaviour improvements through social comparison.

### 12.6 Alerts and Notifications — Fleet-Wide Alert Management

![Admin Alerts](files/ADMIN-7.png)

**URL:** `http://localhost:3000` | Navigation: Sidebar > Alerts

Displays all notifications generated across the fleet, sorted by date (newest first), with filtering by read status, severity, and device.

**Capabilities:**
- View automated threshold alerts (HIGH_CO2, LOW_TEMP, HIGH_HUMIDITY, PM_ALERT, MOULD_RISK).
- Send manual custom notifications to individual devices or broadcast to all active devices.
- Mark alerts as read (reduces the unread badge count on Dashboard).
- Filter to show only CRITICAL or unread alerts.

### 12.7 Reports — Compliance Documentation

![Admin Reports](files/ADMIN-8.png)

**URL:** `http://localhost:3000` | Navigation: Sidebar > Reports

Each generated report contains:
- Device ID, home name, location, GPS coordinates.
- Total readings count for the selected period.
- Mean temperature, humidity, CO2, PM2.5 averages.
- Latest mould assessment score, level, and timestamp.
- Day-by-day breakdown of daily averages and reading counts.

**Generation options:** Single device or all devices; configurable 1–90 day periods.

**Use cases:** Weekly property management records, monthly compliance submissions, tenant-facing evidence reports, seasonal comparison analysis.

---

## 13. Layer 5 — User-Facing Applications

The User Portal (port 3001) and its mobile/desktop wrappers provide the **tenant-facing interface** to the IAA system. The design philosophy is to present complex sensor data in a simple, actionable, and motivating format accessible to non-technical users.

### 13.1 User Portal Web Interface — Seven Tabs

| Tab | Purpose | Key Content |
|----|---------|-------------|
| **Register** | New device setup | Device ID entry, email, GPS auto-capture, home name |
| **Home** | Live dashboard | Real-time readings, mould risk summary, 24h trend chart |
| **Data** | Historical charts | Temperature/humidity, CO2, PM charts for 24h/7d/30d |
| **Risk** | Mould risk assessment | 0–100 gauge, component breakdown, recommendations, history |
| **Alerts** | Notifications | Severity-badged alert list, read/unread management |
| **Ranking** | Leaderboard position | Rank vs. all homes, component bar charts, daily/weekly/monthly |
| **Settings** | Device management | Home name edit, GPS update, server connection, disconnect |

### 13.2 The Home Tab — Live Readings Dashboard

The Home tab is the first thing users see after connecting their device. It shows:
- **Four sensor cards** (temperature, humidity, CO2, PM2.5) with colour-coded indicators: green (safe) → orange (warning) → red (danger).
- **Mould Risk mini-card** showing the current risk level in plain language.
- **Trend chart** showing the last 24 hours of sensor data with selectable range (24h / 7 days / 1 month / 1 year).
- **Last reading card** showing the exact timestamp and values of the most recent reading.

### 13.3 The Risk Tab — Understanding Mould Risk

The Risk tab translates the technical 0–100 score into a user-friendly format:
- **Visual gauge** with colour zones (green/yellow/orange/red).
- **Component breakdown** showing which factors (humidity, temperature, ventilation, PM, duration) are driving the score.
- **Plain language recommendations** tailored to the current dominant risk factor.
- **Assessment history table** showing how the risk score has evolved over time.
- **"Run new assessment" button** allowing on-demand calculation at any time.

---

## 14. App 1 — Windows Server Manager

![IAA Server Manager](files/IIA%20server%20manager.png)

**Platform:** Windows 10/11 | **Technology:** Python + PySide6 + Qt WebEngine

The Windows Server Manager is the **administrator's control centre** — not just a dashboard, but the entire server infrastructure packaged into a single Windows executable. Installing it provisions and manages all five backend services simultaneously.

### 14.1 What Gets Bundled

```
IAA Server Manager v3.1.0
│
├── MariaDB (Port 3307) .............. Database engine
├── Mosquitto (Port 1883) ............ MQTT broker
├── FastAPI Backend (Port 8000) ...... REST API + analysis engine
├── Admin Portal (Port 3000) ......... Owner dashboard
├── User Portal (Port 3001) .......... Tenant dashboard
│
└── Embedded Python 3.10 Runtime
    └── FastAPI, Uvicorn, SQLAlchemy, paho-mqtt, APScheduler, etc.
```

### 14.2 Installation Process

The installer (`IAA-v3.1.0.exe`, ~176 MB) handles the complete setup:

![Windows App Installation Step 1](files/INSTALL-1.png)
![Windows App Installation Step 2](files/INSTALL-2.png)
![Windows App Installation Step 3](files/INSTALL-3.png)

| Step | Action | Duration |
|------|--------|---------|
| 0 | Python 3.10 embeddable runtime download + pip + 13 packages | 30–60 seconds |
| 1 | MariaDB data directory initialisation | 10–20 seconds |
| 2 | Database schema import (iaa_sensor_db + all tables) | 5–10 seconds |
| 3 | Windows Firewall rules for all 6 ports | ~5 seconds |

![Windows App Post Install 1](files/INSTALL-4.png)
![Windows App Post Install 2](files/INSTALL-5.png)
![Windows App Installation Complete](files/INSTALL-6.png)

### 14.3 Service Management

Once launched, all five services start automatically in sequence (MariaDB first, ensuring the database is ready before FastAPI starts). The Services tab provides real-time status monitoring:

| Status | Indicator | Meaning | Action |
|--------|-----------|---------|--------|
| Running | Green dot | Operational | None |
| Starting | Yellow dot | Booting | Wait 10–15 seconds |
| Error | Red dot | Failed | Check Logs tab |
| Stopped | Grey dot | Not running | Click Start |

Each service can be started, stopped, or restarted independently. The application runs in the Windows system tray — minimising to tray keeps all services running. Right-clicking the tray icon provides Quick Start All / Stop All / Quit controls.

### 14.4 Embedded Portals

The Windows application embeds both the Admin Portal (port 3000) and User Portal (port 3001) directly within the application window using Qt WebEngine. Both portals are also accessible from any web browser on the same machine.

---

## 15. App 2 — Android User App

**Platform:** Android 8.0+ | **Technology:** Native Kotlin + Jetpack Compose + WebView

The Android app is the **primary interface for tenants** on mobile devices. It wraps the User Portal web interface in a native Android shell, adding platform-specific capabilities.

### 15.1 Native Android Features

| Feature | How It Works |
|---------|-------------|
| **Pull-to-refresh** | Swipe down from the top to reload current data |
| **Connection status bar** | Green (connected) / Yellow (connecting) / Red (error) |
| **Network detection** | Displays WiFi vs. Mobile Data connection type |
| **GPS auto-grant** | Automatically handles location permission for device registration |
| **Double-back to exit** | First back press navigates history; second exits the app |
| **Error page with retry** | Full-screen error screen with Retry and Edit Server Settings buttons |
| **Notification vibration** | Vibrates on receiving CRITICAL alerts |

### 15.2 Server Configuration

The app supports configurable server addresses, enabling use across three deployment topologies:

| Scenario | Server URL | Port |
|----------|-----------|------|
| Production (cloud) | `https://www.talk2futurebuildings.systems` | 443 |
| Local network (same WiFi) | `http://192.168.1.100` | 3001 |
| Android emulator | `http://10.0.2.2` | 3001 |

### 15.3 App Walkthrough — All Screens

**Registration and Permissions**

![App Permissions and Setup](files/Android%20USER-1.png)
*Initial launch — grant notifications permission and allow app access.*

![Server Connection](files/Android%20USER-2.png)
*Connecting to the IAA server — loading the User Portal.*

**Device Setup**

![Register Device](files/Android%20USER-3.png)
*Register tab — enter the 16-character Device ID, home name, email, and GPS location.*

![Login Existing Device](files/Android%20USER-4.png)
*If device already registered, log in using the Device ID.*

**Live Monitoring**

![Device Homepage](files/Android%20USER-5.png)
*Home tab — live readings cards (temperature, humidity, CO2, PM2.5), mould risk summary, and 24-hour trend chart.*

![Recent Sensor Readings](files/Android%20USER-6.png)
*Most recent sensor readings with exact timestamps.*

**Historical Data**

![Climate Visualisation](files/Android%20USER-7.png)
*Data tab — temperature and humidity visualisation over 24h, 7 days, or 30 days.*

![PM Visualisation](files/Android%20USER-8.png)
*Particulate matter (PM1, PM2.5, PM10) chart with selectable time range.*

**Risk and Alerts**

![Mould Risk Assessment](files/Android%20USER-9.png)
*Risk tab — 0–100 gauge, component breakdown, and actionable recommendations.*

![Admin Notifications](files/Android%20USER-10.png)
*Alerts tab — automated threshold alerts and manual admin notifications with severity badges.*

**Rankings and Settings**

![Rankings](files/Android%20USER-11.png)
*Ranking tab — position among all monitored homes with component bar charts.*

![Device Settings](files/Android%20USER-12.png)
*Settings tab — update home name, GPS, or server connection details.*

![Server Diagnostics](files/Android%20USER-13.png)
*Server diagnostics — connection tests, port checks, app version, developer information.*

---

## 16. App 3 — Raspberry Pi Desktop App

**Platform:** Raspberry Pi OS (Bookworm+) | **Technology:** Python + PySide6 + Qt WebEngine

The Raspberry Pi desktop app provides the **same seven-tab user interface** as the Android app but in a desktop window on the Raspberry Pi. This enables the sensor device itself to double as a wall-mounted air quality display — a kiosk-mode installation ideal for communal areas, reception rooms, or building lobbies.

### 16.1 Dual-Mode Raspberry Pi Operation

A single Raspberry Pi unit can simultaneously:
- **Collect sensor data** via `Pi_PM_CO2_TRH.py` running as a background process, transmitting to the server every 10 seconds.
- **Display the live dashboard** via the desktop app showing server-processed data in a graphical interface.

Both processes operate completely independently — the display app shows data fetched from the server, not directly from the sensors. This means:
- The display app works on any Pi, even without sensors attached (pure display kiosk).
- The sensor script works headlessly without a display (pure data collection).

### 16.2 Auto-Reconnect and Reliability

The Raspberry Pi app features **automatic reconnection every 30 seconds** if the server becomes unavailable. This is critical for always-on kiosk deployments where the server may restart or briefly lose connectivity. The reconnect is silent — the user sees a status indicator change rather than an error prompt.

### 16.3 Key Differences vs. Android App

| Feature | Android App | Raspberry Pi App |
|---------|------------|-----------------|
| Pull-to-refresh | Swipe down gesture | Press F5 or click Refresh button |
| Navigation | Android back button | Menu bar |
| Server settings | Gear icon in app bar | File > Server Settings (Ctrl+,) |
| Error recovery | Retry / Edit buttons | Auto-reconnect every 30 seconds |
| Window | Full-screen mobile | Resizable desktop (default 1200×820) |

---

## 17. Database Architecture and Schema

The IAA system uses **MariaDB** (MySQL 8.0 compatible) with a carefully designed schema that balances query performance, data isolation, and storage efficiency.

### 17.1 Database Design Philosophy

The schema is built around three key principles:
1. **Per-device data isolation:** Each sensor's raw data lives in its own dedicated table, preventing any query from accidentally accessing another device's data.
2. **Multi-resolution storage:** Raw 10-second data is preserved indefinitely, but pre-computed hourly and daily summaries enable fast chart rendering without scanning millions of raw rows.
3. **Minimal PII storage:** The system intentionally stores only the minimum personally identifiable information necessary (owner email and approximate GPS) and keeps it separated from telemetry data.

### 17.2 Core Tables

| Table | Purpose | Key Columns |
|-------|---------|------------|
| `homes` | Device registry — one row per sensor | `device_id` (PK), `home_name`, `owner_email`, `latitude`, `longitude`, `is_active`, `registered_at` |
| `readings_{device_id}` | Per-device raw sensor data (dynamic) | `id` (PK), `recorded_at`, `pm1`, `pm25`, `pm10`, `co2`, `temperature`, `humidity` |
| `hourly_summary` | Aggregated hourly statistics | `id` (PK), `device_id`, `hour_timestamp`, `avg_temp`, `max_co2`, `avg_humidity` |
| `daily_summary` | Aggregated daily rollups | `id` (PK), `device_id`, `date`, `avg_risk_score`, `avg_temp`, `avg_humidity`, `avg_co2` |
| `mould_assessments` | Full risk assessment results | `id` (PK), `device_id`, `total_score`, `risk_level`, `humidity_score`, `temp_score`, `ventilation_score`, `pm_score`, `duration_score` |
| `notifications` | All alerts and notifications | `id` (PK), `device_id`, `notification_type`, `severity`, `title`, `message`, `is_read`, `created_at` |
| `home_rankings` | Gamified leaderboard entries | `id` (PK), `device_id`, `period_type`, `rank`, `total_score`, `air_quality_score`, `humidity_score`, `ventilation_score`, `temperature_score` |

### 17.3 Dynamic Per-Device Tables

The most architecturally distinctive feature is the **dynamic table creation pattern**. When a device ID is first seen in the data ingestion pipeline:

1. The backend checks if `readings_{device_id}` exists.
2. If not, SQLAlchemy dynamically constructs and executes a `CREATE TABLE` statement.
3. All future readings from this device go into this table.

**Advantages:**
- No pre-configuration required to add new sensors.
- Queries for any single device scan only that device's table — no cross-device data exposure.
- Database administration (backup, archival, deletion) can be done at per-device granularity.
- Query performance scales linearly with number of readings per device, not total readings across all devices.

### 17.4 Data Retention and Volume Estimates

| Collection rate | Data volume per device | At 14 devices |
|----------------|----------------------|---------------|
| 10 seconds | ~8,640 rows/day | ~120,960 rows/day |
| Hourly summary | 24 rows/day | 336 rows/day |
| Daily summary | 1 row/day | 14 rows/day |
| Assessment | 1 row/day | 14 rows/day |

At these rates, a single device generates approximately **3.1 million raw readings per year**, making the per-device table isolation essential for query performance.

---

## 18. Background Scheduler and Automated Tasks

The FastAPI backend runs a **persistent background scheduler (APScheduler)** that executes four automated jobs maintaining the system's analytical capabilities without manual intervention.

### 18.1 Scheduled Jobs

| Job | Frequency | What It Computes | Tables Updated |
|-----|-----------|-----------------|----------------|
| **Hourly Aggregation** | Every hour | Average, min, max for all sensor parameters per device for the past hour | `hourly_summary` |
| **Daily Aggregation** | Once per day | Daily averages, extremes, reading counts, and estimated risk | `daily_summary` |
| **Mould Assessment** | Once per day | Full 5-component risk score using last 24 hours of data for all active devices | `mould_assessments` |
| **Rankings Computation** | Once per day | Daily, weekly, and monthly leaderboard positions for all active devices | `home_rankings` |

### 18.2 Why Multi-Resolution Storage Matters

Raw 10-second readings are essential for short-term analysis and precise mould risk scoring, but querying millions of raw rows for a 30-day chart would be slow. The scheduler ensures:
- **Charts always render from pre-computed summaries** — fast retrieval regardless of historical data volume.
- **Mould assessments always reflect the full 24-hour picture** — the scheduler runs after midnight when the full day's data is available.
- **Rankings are stable and predictable** — users always see where they stood yesterday and how the week progressed.

### 18.3 On-Demand Assessment

Users can also trigger a mould risk assessment **on demand** at any time via the Risk tab's "Run New Assessment" button. This calls the `/api/analysis/{device_id}/mould-risk` endpoint, which runs the full scoring algorithm using the most recent available data and returns results immediately.

---

## 19. Security and Privacy Architecture

Given that the IAA system monitors the private living environments of residential occupants, data protection and security are foundational design requirements.

### 19.1 Data Isolation

Per-device database tables are the primary privacy enforcement mechanism. A SQL query for `readings_homeA` physically cannot return rows from `readings_homeB`. Even in the event of an application-level vulnerability, per-device table isolation limits the blast radius of any data exposure.

### 19.2 Encrypted Transmission

In production deployment:
- All traffic flows through **Cloudflare Tunnel** using **TLS 1.3** end-to-end encryption.
- The Android app enforces **cleartext traffic rejection** — it will not connect to plain HTTP endpoints in production mode.
- MQTT WebSocket connections use **WSS (WebSocket Secure)** over port 443.

### 19.3 Credential Management

- Database credentials are stored exclusively in `.env` files, never hardcoded in application code.
- Docker containers receive credentials as environment variables at runtime.
- The Windows installer manages credentials in the local application data directory, not in system-wide locations.

### 19.4 Minimal PII Principle

The system is deliberately designed to store the minimum personally identifiable information:
- Only `owner_email` and approximate `latitude/longitude` are stored in the device registry.
- Sensor telemetry is tagged only by `device_id` (a hardware serial number) — not by occupant name, age, or any other personal attribute.
- There is no user account system — device ownership is determined by knowledge of the device ID, not by authenticated login credentials.

---

## 20. REST API Reference

The FastAPI backend exposes a comprehensive REST API, fully documented via an interactive Swagger UI at `http://localhost:8000/docs`.

### 20.1 Device Management

| Method | Endpoint | Description |
|--------|---------|-------------|
| GET | `/api/homes/` | List all registered devices |
| POST | `/api/homes/` | Register a new device |
| GET | `/api/homes/{device_id}` | Get details of a specific device |
| PUT | `/api/homes/{device_id}` | Update device details (name, location, GPS) |
| DELETE | `/api/homes/{device_id}` | Delete device and all its data |

### 20.2 Sensor Data

| Method | Endpoint | Description |
|--------|---------|-------------|
| POST | `/api/readings/` | Submit a single sensor reading |
| POST | `/api/readings/bulk` | Submit up to 10,000 readings at once |
| GET | `/api/readings/{device_id}` | Query raw readings with date/limit filters |
| GET | `/api/readings/{device_id}/hourly` | Get hourly summary data |
| GET | `/api/readings/{device_id}/daily` | Get daily summary data |

### 20.3 Analysis

| Method | Endpoint | Description |
|--------|---------|-------------|
| POST | `/api/analysis/{device_id}/mould-risk` | Trigger on-demand mould risk assessment |
| GET | `/api/analysis/{device_id}/mould-history` | Retrieve historical assessment results |

### 20.4 Admin / Owner Portal

| Method | Endpoint | Description |
|--------|---------|-------------|
| GET | `/api/owner/dashboard` | Fleet KPIs: total, active, online, risk distribution |
| GET | `/api/owner/devices` | Filtered, sorted, paginated device list with risk levels |
| GET | `/api/owner/map-data` | GPS markers and risk levels for map view |
| GET | `/api/owner/report` | Generate reports (single device or full fleet) |
| PATCH | `/api/owner/devices/{id}/toggle` | Toggle device active/inactive |
| GET | `/api/owner/alerts` | All fleet alerts with filters |
| POST | `/api/owner/notifications/manual` | Send custom admin notification |
| GET | `/api/owner/advanced-analytics` | Statistical analysis, anomaly detection, correlations |

### 20.5 Notifications and Rankings

| Method | Endpoint | Description |
|--------|---------|-------------|
| GET | `/api/notifications/{device_id}` | Get all notifications for a device |
| PATCH | `/api/notifications/{id}/read` | Mark a notification as read |
| GET | `/api/rankings/{period_type}` | Get leaderboard (DAILY / WEEKLY / MONTHLY) |
| GET | `/api/rankings/device/{device_id}` | Get a specific device's rank and full leaderboard |

---

## 21. Deployment Options and Topologies

The IAA system supports multiple deployment configurations to suit different organisational scales and technical capabilities.

### 21.1 Option A — Windows Server Manager (Recommended for Small to Medium Deployments)

The **all-in-one Windows executable** packages all five services in a single installer. This is the simplest deployment option:

- No Docker knowledge required.
- All services start and stop from a single graphical interface.
- Embedded MariaDB and Mosquitto binaries — no separate database installation.
- Suitable for managing 1 to ~500 sensor devices from a dedicated Windows machine.
- Can be exposed to the internet via Cloudflare Tunnel for remote user access.

**Requirements:** Windows 10/11 (64-bit), 4 GB RAM minimum (8 GB recommended), 500 MB disk space.

### 21.2 Option B — Docker Compose (Recommended for Cloud and Large-Scale Deployments)

The `docker-compose.yml` orchestrates all five services as independent containers on any Docker-capable platform (Linux, macOS, Windows with WSL2):

```bash
cd "Server Side/"
docker-compose up -d --build
```

| Container | Image | Internal Role |
|-----------|-------|--------------|
| `iaa-mosquitto` | eclipse-mosquitto:2 | MQTT broker + WebSocket |
| `iaa-mysql` | mysql:8.0 | Primary database with automatic schema initialisation |
| `iaa-backend` | Custom (FastAPI) | API, analysis, scheduled jobs |
| `iaa-owner-frontend` | Custom (NGINX) | Admin Portal |
| `iaa-mobile-app` | Custom (NGINX) | User Portal |

**Advantages:** Production-grade isolation, automatic restart on failure, persistent volume data, cross-platform portability, straightforward horizontal scaling.

### 21.3 Deployment Topologies

#### Topology A — Cloud Production (Recommended for Remote Access)
```
Sensor Pis ──HTTPS:443──► talk2futurebuildings.systems ──► localhost:8000 (FastAPI)
Android App ──HTTPS:443──► talk2futurebuildings.systems ──► localhost:3001 (User Portal)
RPI Apps ──HTTPS:443──► talk2futurebuildings.systems ──► localhost:3001 (User Portal)
Admin ──HTTP:3000──► localhost:3000 (Admin Portal, local)
```
Best for: Organisations managing homes across different locations; users not on the same LAN.

#### Topology B — Local Network Only
```
Sensor Pis ──HTTP:8000──► 192.168.1.100:8000 (FastAPI)
Android/RPI Apps ──HTTP:3001──► 192.168.1.100:3001 (User Portal)
Admin ──HTTP:3000──► localhost:3000 (Admin Portal)
```
Best for: Building-level deployments where all devices are on a single managed LAN.

#### Topology C — Hybrid (Local Admin + Remote Users)
```
Admin ──localhost──► Admin Portal (Windows app)
Sensors + User Apps ──HTTPS:443──► Cloudflare Tunnel ──► localhost:8000 / :3001
```
Best for: Admin has fastest local access; tenants in different locations access via internet.

---

## 22. End-to-End Data Flow — From Sensor to User Alert

This section traces the complete journey of a single sensor reading through every layer of the system, from physical measurement to user notification.

```
STEP 1 — SENSOR HARDWARE
│  SDS011 measures:  PM2.5 = 28 µg/m³ (above WHO 25 µg/m³ guideline)
│  SCD41 measures:   CO2 = 820 ppm, Temperature = 19.2°C, Humidity = 68%
│
STEP 2 — SENSOR SCRIPT (Pi_PM_CO2_TRH.py on Raspberry Pi)
│  Packages all values into JSON payload with device_id and UTC timestamp
│  Sends HTTP POST to https://talk2futurebuildings.systems/api/readings/
│
STEP 3 — FASTAPI BACKEND (Port 8000)
│  (a) Validates payload against ReadingCreate Pydantic schema
│  (b) Looks up device_id in the homes registry table
│  (c) Checks/creates per-device table: readings_00000000db5b17e9
│  (d) Inserts reading as a new row in the device's table
│  (e) Runs synchronous threshold checks:
│       PM2.5 = 28 > 25 threshold ──► CREATE PM_ALERT notification
│       Humidity = 68% < 75% ──► no humidity alert
│       CO2 = 820 < 1500 ──► no CO2 alert
│       Temperature = 19.2 > 16 ──► no temperature alert
│  (f) Inserts PM_ALERT into notifications table
│  (g) Returns HTTP 201 Created to the Raspberry Pi
│
STEP 4 — ADMIN PORTAL (Port 3000)
│  Admin's Dashboard refreshes:
│       Unread Alerts count increases by 1
│       Device shows as "Online" with latest reading timestamp
│  Admin navigates to Alerts page and sees:
│       [PM_ALERT] [ALERT] "PM2.5 = 28.0 exceeded threshold (25 µg/m³)"
│
STEP 5 — USER APP (Android / Raspberry Pi Desktop)
│  User's Home tab auto-refreshes:
│       PM2.5 card shows 28.0 in orange/red
│       Mould Risk mini-card may update
│  User checks Alerts tab:
│       New PM_ALERT notification with ALERT severity badge visible
│
STEP 6 — BACKGROUND SCHEDULER (Runs Hourly and Daily)
│  (a) Hourly aggregation: averages readings from the last hour
│  (b) Daily aggregation: computes full-day statistics
│  (c) Mould assessment: calculates 5-component risk score using 24h data
│  (d) Rankings: updates daily leaderboard positions across all active devices
│
STEP 7 — ADMIN REVIEWS ANALYTICS
│  Admin checks Analytics page next morning:
│       PM2.5 anomaly count increased for this device
│       System generates automated recommendation: "PM2.5 associated with risk"
│  Admin decides to send targeted guidance to this tenant:
│       Composes manual notification: "PM2.5 levels elevated — check cooking
│       extraction or consider HEPA air purifier"
│
STEP 8 — USER RECEIVES ADMIN NOTIFICATION
│  User's Alerts tab shows new entry:
│       [INFO] [WARNING] "PM2.5 levels elevated — check cooking extraction..."
│  User acts: installs a cooker hood extractor filter
│  Next day's readings: PM2.5 returns to 9 µg/m³. Risk score drops 12 points.
```

---

## 23. Admin Operational Workflow

### 23.1 System Setup — Four Phases

**Phase 1: Server Installation**
1. Install IAA Server Manager (`IAA-v3.1.0.exe`) on the Windows server machine.
2. Launch the application and verify all five services show green status.
3. Open Admin Portal tab and confirm Dashboard loads.
4. (Optional) Configure Cloudflare Tunnel for remote user access.

**Phase 2: Sensor Deployment**
1. Flash Raspberry Pi OS to SD card for each sensor unit.
2. Connect sensor hardware (SDS011, SCD41, DHT22) per the hardware guide.
3. Install the sensor data collection Python script.
4. Note the Pi's device ID (16-character hex serial number from `cat /proc/cpuinfo`).
5. Register each device via API: `POST /api/homes/` with device_id, name, email, GPS.
6. Start the sensor script and verify data appears in Admin Portal > Devices.
7. Deploy the sensor unit to the target home.

**Phase 3: End-User Onboarding**
- **Android users:** Admin builds and distributes APK. User installs, launches, enters Device ID.
- **Raspberry Pi display users:** Admin deploys RPI App. User launches from desktop menu.
- **Web browser users:** Admin shares User Portal URL. User registers device in browser.

**Phase 4: Daily Operations**

| Frequency | Admin Action | Location |
|-----------|-------------|---------|
| Daily (morning) | Check Dashboard KPIs (online count, risk distribution) | Admin Portal > Dashboard |
| Daily (morning) | Review overnight alerts, prioritise CRITICAL | Admin Portal > Alerts |
| Daily (morning) | Check Analytics for anomalies | Admin Portal > Analytics |
| As needed | Send targeted guidance to affected users | Admin Portal > Alerts > Manual |
| Weekly | Generate 7-day compliance reports | Admin Portal > Reports |
| Weekly | Review Rankings for persistent underperformers | Admin Portal > Rankings |
| Monthly | Generate 30-day reports for regulatory submissions | Admin Portal > Reports |
| Monthly | Analyse trend slopes for seasonal effects | Admin Portal > Analytics |

---

## 24. Current Limitations of Rule-Based Decision Making

The current system uses a **rule-based evaluation engine** founded on UK and international building standards. While this approach is robust and auditable, it has inherent limitations that motivate the AI transition:

### 24.1 What Rule-Based Systems Cannot Do

| Limitation | Explanation |
|-----------|-------------|
| **No personalisation** | Rules apply uniformly to all homes. A Victorian stone terrace and a modern flat have different thermal dynamics but receive the same thresholds. |
| **Reactive, not predictive** | Alerts fire after a threshold is breached, not before. By the time a HIGH_HUMIDITY alert fires, conditions for mould germination may already have existed for hours. |
| **Binary decisions** | A home at 74% humidity receives no alert; at 75% it receives WARNING. Real mould risk is a continuous gradient, not a step function. |
| **No temporal memory** | The rule engine evaluates each reading in isolation. It cannot recognise that a home has been at 68% humidity for three consecutive days — which is genuinely more dangerous than one spike to 75%. |
| **No local calibration** | Rules use generalised population-level standards. A specific home's thermal mass, construction type, and occupancy patterns all affect when conditions become genuinely dangerous. |
| **Missed subtle correlations** | A gradual night-time temperature drop combined with a slow humidity rise following cooking may precede mould growth by 48 hours — a pattern invisible to threshold checkers but detectable by machine learning. |
| **Cannot handle complex co-dependencies** | The relationship between CO2 accumulation rate, subsequent humidity rise, and mould risk depends on room volume, number of occupants, and ventilation — factors that rules treat independently. |

### 24.2 Survey Data — The Training Foundation

The project has collected and is collecting **labelled survey data** from real smart homes. For each home, data records:
- Continuous time-series readings of all six parameters.
- Known ground-truth: **mould present** or **mould absent** at the time of survey.
- Structural information: building age, construction type, number of occupants.

This labelled dataset is the raw material for training the future AI decision-making engine. The current system continues to collect this data automatically through its normal operation, meaning the training dataset grows in size and quality with every passing day the system runs.

---

## 25. Future Vision — AI-Driven Predictive Engine

### 25.1 The Strategic Transition

The long-term roadmap replaces the rule-based threshold checker with an **AI/ML predictive engine** that operates on the same time-series data pipeline already in place — no hardware changes required. Only the decision-making logic changes.

```
CURRENT ARCHITECTURE:
Sensor Data ──► FastAPI ──► Rule-Based Threshold Checker ──► Alert

FUTURE ARCHITECTURE:
Sensor Data ──► FastAPI ──► Trained ML Model ──► Predictive Risk Score ──► Alert
                              ▲
                    Historical labelled survey data
                    (mould present / mould absent)
```

### 25.2 Machine Learning Model Selection

Two model architectures are candidates for the predictive engine:

#### Long Short-Term Memory (LSTM) Networks — Time-Series Forecasting
LSTMs are a class of recurrent neural network specifically designed for temporal sequences. They maintain internal memory states that capture patterns spanning hours, days, or weeks — precisely the kind of temporal dependency that rule-based systems miss.

**Application:** An LSTM trained on the survey dataset will learn, for example, that a pattern of gradually rising overnight humidity over three consecutive nights combined with below-18°C temperatures predicts visible mould germination within 5–7 days with measurable confidence — and issue a predictive alert days before the risk materialises.

#### Random Forest / Gradient Boosting — Feature Importance and Interpretability
Tree-based ensemble models offer a complement to LSTMs: they are highly interpretable (which features most influenced the prediction?) and handle non-linear interactions between variables without requiring temporal sequencing.

**Application:** A Random Forest trained on daily summary aggregates can classify each home's risk level with explanations: "The 72% probability of mould this week is driven primarily by the 4.2% increase in average night-time humidity observed over the past 10 days, combined with a 1.3°C decrease in minimum daily temperature."

#### Hybrid Architecture — Two-Stage Prediction
The production AI engine may combine both approaches:
- **Stage 1 (LSTM):** Real-time streaming model processes 10-second sensor data to detect emerging temporal patterns.
- **Stage 2 (Random Forest):** Daily model processes aggregated features to classify risk level with interpretable feature importances for tenant-facing explanations.

### 25.3 Training Methodology

The training pipeline will follow a rigorous machine learning methodology:

1. **Feature Engineering:** Extract temporal features from raw time-series data — rolling means, rate-of-change metrics, peak duration metrics, dew point margin trends.
2. **Label Preparation:** Binary classification (mould / no mould) from survey ground truth, cross-referenced with the time-series data preceding each survey visit.
3. **Train-Test Split:** Temporal split (train on data before a cutoff date, test on data after) to prevent temporal data leakage.
4. **Cross-Validation:** Leave-one-home-out cross-validation to test generalisation across different homes.
5. **Hyperparameter Optimisation:** Bayesian optimisation for LSTM architecture and Random Forest depth.
6. **Calibration:** Isotonic regression on predicted probabilities to ensure stated confidence levels (e.g., "72% probability") are statistically accurate.

### 25.4 Predictive Alert Design

The transition from reactive to predictive changes the nature of every alert sent:

| Current Alert (Rule-Based) | Future Alert (AI Predictive) |
|---------------------------|------------------------------|
| "Humidity is 78% — above threshold" | "Based on 72 hours of thermal drift patterns, mould formation probability is 87% within 3 days" |
| "CO2 reached 1,600 ppm" | "Ventilation score declining. Combined with humidity trend, risk of condensation mould starting Thursday" |
| "Temperature dropped to 15°C" | "Night-time temperature profile is consistent with the thermal pattern seen in 94% of surveyed homes that developed mould within 2 weeks" |
| "Risk score: HIGH (61)" | "Risk trajectory: if current conditions persist, CRITICAL threshold likely reached within 36 hours. Suggested action: increase heating to 20°C for 2 days" |

### 25.5 Personalised Home Profiles

Each home, after accumulating sufficient historical data, will receive a **personalised thermal and humidity profile** that contextualises the AI's predictions:

- **Baseline calibration:** The model learns each home's typical behaviour patterns — the usual weekend humidity spike from cooking, the characteristic overnight temperature drop.
- **Anomaly detection against personal baseline:** An alert fires when conditions deviate from *this home's normal pattern*, not from a generic population standard.
- **Seasonal adaptation:** Models automatically adjust for winter vs. summer patterns, recognising that the same absolute humidity may represent different risk levels depending on season.

### 25.6 Automated Smart Home Integration

The complete future vision closes the intervention loop entirely:

```
IAA AI Model
     │
     ▼ prediction: "mould risk 89% within 48 hours"
     │
     ▼ automated action
     │
 ┌───┴───────────────────────────────────┐
 │  Smart Home API                       │
 │                                       │
 │  ► Set thermostat to 20°C for 24h    │
 │  ► Activate dehumidifier (if paired)  │
 │  ► Open MVHR ventilation to 80%      │
 │  ► Schedule reminder in 48h to check │
 └───────────────────────────────────────┘
```

Instead of alerting the user to take manual action, the AI will interface with compatible smart home devices (HVAC systems, smart thermostats, mechanical ventilation with heat recovery, connected dehumidifiers) to implement corrective actions automatically — achieving a fully autonomous healthy indoor environment without requiring occupant intervention.

---

## 26. Production Roadmap and Scalability

### 26.1 Current State — Experimental Proof of Concept

The current deployment operates as a **proof-of-concept and research platform**. The live domain (`talk2futurebuildings.systems`) runs through a Cloudflare Tunnel on a dedicated Windows machine — demonstrating the complete system end-to-end but not at commercial production scale.

The current system has been validated with **14 sensor devices** deployed across multiple properties, generating continuous time-series data that both demonstrates the system's capability and builds the training dataset for future AI models.

### 26.2 Production Cloud Migration

Transitioning to commercial production requires the following infrastructure changes:

| Requirement | Current | Production Target |
|------------|---------|------------------|
| Hosting | Local Windows PC + Cloudflare Tunnel | Dedicated cloud VM (AWS EC2 / Azure / DigitalOcean) |
| Database | Local MariaDB | Managed database service with automated backups and replication |
| SSL/TLS | Cloudflare Tunnel automated | Production certificates via Let's Encrypt + NGINX reverse proxy |
| Domain | Temporary experimental domain | Production domain (e.g., `api.iaa-monitoring.com`) |
| Authentication | Device ID based | JWT token authentication + role-based access control |
| Monitoring | Manual log review | Prometheus + Grafana for service health monitoring |
| Backups | Manual | Automated daily database backups with point-in-time recovery |
| Firewall | Windows Firewall | Cloud security groups restricting ports to required traffic only |
| Scaling | Single server | Load-balanced API tier + read replicas for database |

### 26.3 AI Model Deployment Architecture

When the predictive engine is ready, it will be integrated as an additional microservice:

```
PRODUCTION AI ARCHITECTURE:

readings ──► FastAPI ──► Model Inference Service
                │             │
                ▼             ▼
            MariaDB       Risk Score + Confidence + Reason
                              │
                              ▼
                         Notification Engine
                         (predictive alerts)
```

The model inference service will:
- Load pre-trained models into memory on startup.
- Accept feature vectors computed from recent time-series windows.
- Return risk predictions with confidence intervals.
- Trigger predictive notifications when confidence exceeds configurable thresholds.
- Log all predictions for model performance monitoring and retraining triggers.

### 26.4 Scalability Projections

| Scale | Devices | Data Volume | Infrastructure |
|-------|---------|------------|----------------|
| Pilot | 14 sensors | ~120K rows/day | Current Windows setup |
| Small deployment | 100 sensors | ~864K rows/day | Single cloud VM (4 vCPU, 8 GB RAM) |
| Medium deployment | 1,000 sensors | ~8.6M rows/day | Load-balanced API + read replica DB |
| Large deployment (council) | 10,000 sensors | ~86M rows/day | Microservices on Kubernetes, TimescaleDB, streaming analytics |

---

## 27. Summary and Conclusion

### 27.1 What Has Been Built

The IAA Indoor Air Quality Monitoring System is a complete, production-capable IoT platform that:

1. **Monitors** indoor air quality continuously across multiple properties using Raspberry Pi sensor nodes.
2. **Analyses** collected data against evidence-based UK building and health standards to compute multi-component mould risk scores.
3. **Alerts** both administrators and tenants automatically when hazardous conditions arise — and enables admins to send targeted manual guidance.
4. **Visualises** complex environmental data through intuitive web dashboards and mobile/desktop applications.
5. **Empowers** property managers with fleet-wide analytics, geographic risk mapping, gamified rankings, and compliance documentation.
6. **Protects** tenant data through per-device database isolation, encrypted transmission, and minimal PII storage.

### 27.2 Current System Strengths

- **Standards-grounded:** Every threshold and scoring parameter is traceable to a published UK or international standard.
- **Multi-platform:** Accessible via Windows server application, Android phone, Raspberry Pi desktop, and any web browser.
- **Automated:** Background schedulers handle all data aggregation, risk scoring, and ranking computation without manual intervention.
- **Scalable architecture:** Microservices design allows individual components to scale or be replaced independently.
- **Data-generating:** Every day the system runs, it builds a richer dataset for future AI model training.

### 27.3 The Transformative Future

The transition from rule-based to AI-driven decision making represents a paradigm shift in residential health monitoring:

- From **reactive alerts** ("your humidity is too high") to **predictive interventions** ("mould will develop in this room within 3 days — here is why and what to do").
- From **generalised standards** applied uniformly to all homes, to **personalised home profiles** that understand each building's unique thermal and moisture dynamics.
- From **manual remediation** where humans must interpret alerts and take action, to **autonomous correction** where the AI interfaces with smart home systems to maintain healthy conditions without occupant involvement.

### 27.4 The Bigger Picture

The IAA system addresses a problem at the intersection of **public health**, **housing quality**, **energy efficiency**, and **climate adaptation**. As UK buildings become increasingly airtight, and as climate change drives more extreme humidity and temperature patterns, the gap between generalist guidelines and individual home reality will only widen.

The IAA platform — combining continuous monitoring, scientifically grounded analytics, and a future AI predictive engine — is positioned to become essential infrastructure for any organisation responsible for the health and safety of residential occupants in the 21st century.

---

*IAA Indoor Air Quality Monitoring System v3.1.0*
*Developed by Mr. Suhas Devmane, COMSC, Cardiff University, UK*
*March 2026*

---

*This report is authored for PowerPoint presentation generation, NotebookLM video production, and academic submission. All system descriptions reflect the actual implemented and operational IAA platform as of March 2026.*
