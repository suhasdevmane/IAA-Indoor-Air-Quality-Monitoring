# 🌿 IAA Indoor Air Quality Monitoring System

**Developed By:** Mr. Suhas Devmane, COMSC, Cardiff University, UK  
**Version:** v3.1.0  
**Website:** [talk2futurebuildings.systems](https://www.talk2futurebuildings.systems)

![System Architecture](https://via.placeholder.com/800x400?text=IAA+System+Architecture) <!-- Placeholder for actual architecture image -->

## 📖 Introduction & Purpose
The **IAA (Indoor Air Analysis) System** is a modern, end-to-end IoT platform designed to combat the growing issue of poor indoor air quality, mould, and dampness. By leveraging real-time sensor data across multiple homes, the system calculates complex environmental risks and delivers actionable insights to both property owners and tenants.

### Why Indoor Air Quality Matters:
- **Mould & Damp:** Sustained humidity (>70%) combined with low temperature forms condensation. Mould colonies release spores that trigger asthma and respiratory issues.
- **CO2 Ventilation:** CO2 above 1000 ppm indicates poor ventilation, leading to fatigue and trapped internal moisture.
- **Particulate Matter (PM):** Micro-particles from cooking, smoke, or outdoor air irritate the lungs.
- **Temperature:** Sustained low temperatures (<16°C) accelerate condensation and present a recognized health hazard (HHSRS).

## ✨ Key Features
- **Real-Time Telemetry:** Collects PM1, PM2.5, PM10, CO2, Temperature, and Humidity every 10 seconds.
- **Advanced Mould Risk Engine:** Calculates a 0-100 risk score based on UK building standards (CIBSE, BS 5250, BRE).
- **Automated Alerts:** Triggers instant notifications for health-hazardous conditions based on configurable thresholds.
- **Dynamic Database Partitioning:** Employs auto-saving isolated per-device tables (`readings_device_id`) for scalable querying.
- **Cross-Platform Access:** Includes a Web Dashboard for Admins, a Kotlin Android App for end-users, and a local Raspberry Pi touchscreen interface.
- **Home Rankings:** A gamified leaderboard promoting positive ventilation habits among residents.

## 🏗 System Architecture
The platform is orchestrated through a highly decoupled monolithic structure, combining MQTT streams, REST APIs, and modern Web frameworks:

- **IoT Devices (Raspberry Pi):** Reads physical I2C/Serial sensors and broadcasts JSON over MQTT or HTTP POST.
- **MariaDB (Port 3307):** Relational database with dynamic per-device tables, daily/hourly aggregations, notifications, and rankings.
- **Mosquitto (Port 1883/9001):** High-speed MQTT Broker enabling low-latency IoT ingestion and WebSocket browser streaming.
- **FastAPI Backend (Port 8000):** Python data ingestion API, Mould Assessment background scheduler, and real-time threshold evaluator.
- **Admin Portal (Port 3000):** React/HTML5 Owner dashboard illustrating fleet analytics, maps, and device management.
- **User Portal (Port 3001):** End-user view detailing daily scores and active mould alerts.

## 📂 Project Directory Structure
```text
IAA-Indoor-Air-Quality-Monitoring/
├── Server Side/
│   ├── backend/                # FastAPI application, SQLAlchemy models, Analysis Engine
│   ├── owner-frontend/         # Admin Portal web app (React/HTML/JS)
│   ├── mobile-app/             # End-User web app static files
│   └── docker-compose.yml      # Primary production deployment stack
│
├── windows-app/                # Windows Server Manager UI (PySide6)
│   ├── launcher.py             # Entry point for the Windows system tray manager
│   ├── build.bat               # Pipeline to compile `.exe` via PyInstaller & Inno Setup
│   └── installer.iss           # Installer compiler script
│
├── User Apps/
│   ├── Android/                # Native Kotlin Jetpack Compose mobile application
│   └── RPI App/                # Raspberry Pi desktop touchscreen viewer
│
└── RPI Data Collection/        # Hardware telemetry logic
    └── Pi_PM_CO2_data.py       # Interacts securely with I2C and Serial bus to read sensors
```

## 🚀 Deployment

### Option A: Docker Compose (Primary / Production)
Designed for cloud servers (e.g. AWS, DigitalOcean) using `docker-compose`. 
1. Navigate to the `Server Side/` directory.
2. Configure `.env` with a secure `MYSQL_ROOT_PASSWORD` and `MYSQL_PASSWORD`.
3. Run the orchestration stack:
```bash
docker-compose up -d --build
```
This boots MariaDB, Mosquitto, FastAPI, and the Nginx proxies for the Admin/User portals automatically.

### Option B: Windows Server Manager (Local Deploy)
A custom-built `IAA-Server-Manager-Setup-v3.1.0.exe` installer is provided to run everything natively on a Windows desktop.
1. Run the installer (requires Admin rights).
2. The installation automatically downloads an embedded Python 3.10 runtime, instantiates the MariaDB portable database, and generates Windows Firewall inbound rules.
3. Use the system tray icon to Start/Stop all services (Backend, Mosquitto, MariaDB, Web Servers) effortlessly.

## 🔒 Security & Privacy
The system enforces strict data isolation and privacy protocols:
- **Telemetric Isolation:** Every home's sensor data is written to isolated SQL tables (e.g. `readings_homeA`) to prevent cross-pollination of sensitive environments.
- **E2E Encryption:** In production, network transit should be tunneled via HTTPS/WSS (e.g. Cloudflare Tunnels). The Android App enforces cleartext rejection policies.
- **Zero PII Outside Registry:** Historical telemetry is entirely anonymous, mapped via a hashed `device_id`.
