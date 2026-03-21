![IAA Logo](files/IIA%20logo.png)

# IAA Indoor Air Quality Monitoring System

# Administrator Guide v3.1.0

**Developed by Mr. Suhas Devmane, COMSC, Cardiff University, UK**

---

## Table of Contents

1. [Introduction & Purpose](#1-introduction-purpose)
2. [System Architecture](#2-system-architecture)
3. [Project Directory Structure](#3-project-directory-structure)
4. [Primary Deployment: Docker Compose](#4-primary-deployment-docker-compose)
5. [App 1 — Windows Server Manager (Admin App)](#5-app-1-windows-server-manager-admin-app)
6. [App 2 — Android User App](#6-app-2-android-user-app)
7. [App 3 — Raspberry Pi Desktop User App](#7-app-3-raspberry-pi-desktop-user-app)
8. [Admin Portal - Dashboard](#8-admin-portal---dashboard)
9. [Admin Portal - Devices](#9-admin-portal---devices)
10. [Admin Portal - Device Map](#10-admin-portal---device-map)
11. [Admin Portal - Analytics](#11-admin-portal---analytics)
12. [Admin Portal - Rankings](#12-admin-portal---rankings)
13. [Admin Portal - Alerts & Notifications](#13-admin-portal---alerts-notifications)
14. [Admin Portal - Reports](#14-admin-portal---reports)
15. [User Portal (End-User View)](#15-user-portal-end-user-view)
16. [Mould & Damp Risk Analysis Engine](#16-mould-damp-risk-analysis-engine)
17. [Health Guidance & Thresholds](#17-health-guidance-thresholds)
18. [Sensor Data Ingestion & Auto-Saving](#18-sensor-data-ingestion-auto-saving)
19. [Database Schema Reference](#19-database-schema-reference)
20. [Background Scheduler & Automated Tasks](#20-background-scheduler-automated-tasks)
21. [Security & Privacy Considerations](#21-security-privacy-considerations)
22. [API Reference](#22-api-reference)
23. [Troubleshooting](#23-troubleshooting)
24. [End-to-End Connectivity Architecture](#24-end-to-end-connectivity-architecture)
25. [Admin-to-End-User Workflow Guide](#25-admin-to-end-user-workflow-guide)
26. [Deployment Checklist](#26-deployment-checklist)
27. [Future Implementation & Production Transition Note](#27-future-implementation--production-transition-note)
---


## 1. Introduction & Purpose

The **IAA (Indoor Air Analysis) Server Manager** is a self-contained Windows application that monitors indoor air quality across multiple homes and buildings. It collects real-time sensor data from Raspberry Pi devices, analyses conditions that promote mould growth, damp, and health hazards, and provides actionable insights through an integrated admin dashboard & end-user portal.

### Why Indoor Air Quality Matters

Indoor air quality (IAQ) directly impacts health, comfort, and building integrity:

- **Mould & Damp**: Sustained humidity above 70% combined with low temperatures creates conditions for mould germination. Mould spores trigger respiratory issues (asthma, allergies), damage furnishings, and reduce property value.
- **CO2 Buildup**: CO2 above 1,000 ppm indicates poor ventilation. Above 1,500 ppm, occupants experience fatigue, headaches, and reduced cognitive function. Poor ventilation also traps moisture, accelerating mould growth.
- **Particulate Matter (PM2.5/PM10)**: Fine particles from cooking, combustion, or existing mould spore release irritate lungs. The WHO guideline for PM2.5 is 15 ug/m3 (24-hour mean).
- **Temperature**: The NHS recommends a minimum of 18 degC for living areas. Below 16 degC, condensation risk increases dramatically. Below 12 degC is a severe health hazard under the Housing Health and Safety Rating System (HHSRS).
- **Condensation**: When room temperature approaches the dew point (calculated from temperature and humidity), moisture condenses on cold surfaces - windows, external walls, behind furniture - creating the perfect environment for mould colonies.

### What This System Does

| Capability               | Description                                                                                 |
| ------------------------ | ------------------------------------------------------------------------------------------- |
| **Real-time monitoring** | Collects temperature, humidity, CO2, PM1, PM2.5, and PM10 every 10 seconds from each sensor |
| **Mould risk scoring**   | Calculates a 0-100 risk score based on UK building standards (CIBSE, BS 5250, BRE)          |
| **Automated alerts**     | Triggers notifications when thresholds are breached (high CO2, low temp, high humidity, PM) |
| **Historical analysis**  | Hourly and daily aggregations with trend detection                                          |
| **Fleet management**     | Manage dozens of sensor devices from a single dashboard                                     |
| **Home rankings**        | Gamified leaderboard comparing indoor environment quality across homes                      |
| **Advanced analytics**   | Statistical anomaly detection, trend slopes, volatility analysis, cross-device correlations |

---

---


## 2. System Architecture

The application bundles five backend services into a single Windows executable:

```
+--------------------+       +-------------------+       +-------------------+
|  Raspberry Pi      |       |  IAA Server       |       |  Admin/User       |
|  Sensor Devices    | ----> |  Manager (Win)    | ----> |  Web Portals      |
|  (PM, CO2, T, RH)  |       |  Port 8000        |       |  Port 3000/3001   |
+--------------------+       +------- |-----------+       +-------------------+
                                      |
                             +--------v----------+
                             |  MariaDB 3307     |
                             |  (Sensor Data)    |
                             +-------------------+
                             |  Mosquitto 1883   |
                             |  (MQTT Broker)    |
                             +-------------------+
```

### Services

| Service             | Port | Purpose                                                                                                    |
| ------------------- | ---- | ---------------------------------------------------------------------------------------------------------- |
| **MariaDB**         | 3307 | Relational database storing all sensor readings, device registry, assessments, notifications, and rankings |
| **Mosquitto**       | 1883 | MQTT message broker for real-time sensor data from Raspberry Pi devices                                    |
| **FastAPI Backend** | 8000 | REST API handling data ingestion, analysis, and serving JSON to frontends                                  |
| **Admin Portal**    | 3000 | Owner/administrator web dashboard with fleet overview, analytics, alerts, reports                          |
| **User Portal**     | 3001 | End-user web dashboard showing individual device readings, mould risk, and notifications                   |

### Data Flow

1. **Sensor devices** (Raspberry Pi) send JSON payloads via HTTP POST to `/api/readings/` or via MQTT to `iaa/+/data`
2. **FastAPI backend** validates, stores readings in per-device tables (`readings_<device_id>`), and checks thresholds
3. **Threshold checker** automatically generates notifications for HIGH_CO2, LOW_TEMP, HIGH_HUMIDITY, or PM_ALERT conditions
4. **Background scheduler** runs hourly/daily aggregation, mould risk assessments, and ranking computations
5. **Admin Portal** (port 3000) displays fleet-wide data; **User Portal** (port 3001) shows individual device data
6. **Static server** proxies `/api/*` requests to the FastAPI backend on port 8000

---

---


## 3. Project Directory Structure

To assist with project handover and evaluation, the repository uses a decoupled monorepo structure:

```text
IAA-Indoor-Air-Quality-Monitoring/
├── Server Side/
│   ├── backend/                # FastAPI application, SQLAlchemy models, Analysis Engine
│   ├── windows-app/            # Windows Server Manager UI (PySide6)
│   ├── owner-frontend/         # Admin Portal web app (React/HTML/JS)
│   ├── user-app-frontend/      # End-User web app
│   ├── patch_guide.py          # Utilities
│   └── docker-compose.yml      # Primary production deployment stack
│
├── User Apps/
│   ├── Android/                # Native Kotlin Jetpack Compose application
│   │   └── IAAUserApp/         # Source code and Gradle build scripts
│   ├── RPI App/                # Raspberry Pi desktop viewer (PySide6)
│   │   └── src/                # Python GUI for the touchscreen display
│
└── RPI Data Collection/        # Hardware logic
    ├── Pi_PM_CO2_data.py       # Interacts securely with I2C and Serial bus to read sensors
    └── requirements.txt        # Pi-specific dependencies (pyserial, smbus2)
```

---


## 4. Primary Deployment: Docker Compose

For production environments, the recommended deployment method is using Docker and Docker Compose. This ensures perfect isolation, cross-platform compatibility (Linux, macOS, Windows with WSL2), and easy scaling.

### Docker Architecture

The project contains a primary `docker-compose.yml` file in the `Server Side/` directory that orchestrates the entire backend and frontend stack:

| Container            | Image / Build         | Port       | Internal Role                                                            |
| -------------------- | --------------------- | ---------- | ------------------------------------------------------------------------ |
| `iaa-mosquitto`      | `eclipse-mosquitto:2` | 1883, 9001 | MQTT broker for sensor ingestion & WebSockets                            |
| `iaa-mysql`          | `mysql:8.0`           | 3307       | Primary database, initialized with specific `iaa_sensor_db` schemas      |
| `iaa-backend`        | Custom (FastAPI)      | 8000       | Central API resolving data rules, thresholds, and running scheduled jobs |
| `iaa-owner-frontend` | Custom (NGINX)        | 3000       | The Admin Portal (Dashboard, Devices, Maps, Analytics, Reports)          |
| `iaa-mobile-app`     | Custom (NGINX)        | 3001       | The User Portal (Home, Data, Risk, Alerts, Rankings)                     |

All 5 containers communicate securely over a dedicated internal Docker bridge network (`iaa-network`).

### Pre-requisites

- A host machine running Docker Engine and Docker Compose (e.g., Ubuntu server, or Docker Desktop for Windows/Mac)
- Git (if pulling from a repository)
- At least 4GB RAM (MySQL and FastAPI can be demanding on startup)
- Ports 1883, 3000, 3001, 3307, and 8000 must be available (not bound by other local services)

### Deployment Steps

1. **Navigate to the Server Side directory**:
   Open a terminal and ensure you are in the `Server Side/` directory where the `docker-compose.yml` is located.
2. **Configure Environment Variables**:
   Ensure the `.env` file exists in the `Server Side/backend/` directory with the following minimum database credentials:

   ```env
   MYSQL_ROOT_PASSWORD=your_root_password
   MYSQL_DATABASE=iaa_sensor_db
   MYSQL_USER=iaa_app
   MYSQL_PASSWORD=your_app_password
   MYSQL_HOST=mysql
   MYSQL_PORT=3306
   ```

3. **Start the Stack**:
   Run the following command to build the custom images and start the services in detached mode:

   ```bash
   docker-compose up -d --build
   ```

4. **Verify Container Status**:

   ```bash
   docker-compose ps
   ```

   _Expect to see all 5 containers with a status of "Up". Note that `iaa-mysql` has a health check that FastAPI waits for before starting._

5. **Access the Portals**:
   - Admin Portal: `http://localhost:3000`
   - User Portal: `http://localhost:3001`
   - FastAPI Interactive Docs (Swagger): `http://localhost:8000/docs`

6. **Viewing Logs**:
   To monitor the backend processes (e.g., background scheduler tasks, incoming sensor data):
   ```bash
   docker-compose logs -f backend
   ```

### Data Persistence

The `docker-compose.yml` mounts several local volumes to ensure data is never lost when containers are stopped or removed:

- `mysql_data`: Preserves all MariaDB databases, tables, and sensor readings.
- `mosquitto_data` & `mosquitto_log`: Preserves MQTT broker state and logs.
- `./mysql/init:/docker-entrypoint-initdb.d`: Ensures that if the database is created from scratch, it automatically imports the necessary table schemas on boot.

---

---


## 5. App 1 — Windows Server Manager (Admin App)

**Type**: Desktop Application (Windows 10/11) | **Technology**: Python + PySide6 + Qt WebEngine | **Path**: `Server Side/windows-app/`

The Windows Server Manager is the **admin-only** application. It is the central hub that runs all backend services and provides the admin with a single-pane-of-glass view of the entire IAA platform. End-users never install this application — only the system administrator does.

### What This App Does — The Complete Picture

This application is **not** just a dashboard viewer. It is the **entire server infrastructure** packaged into a single Windows installer. When you run it, you are running:

```
┌─────────────────────────────────────────────────────────────────┐
│                    IAA Server Manager v3.1.0                    │
│                        (launcher.exe)                           │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│   ┌──────────────┐  ┌──────────────┐  ┌──────────────────────┐  │
│   │  MariaDB     │  │  Mosquitto   │  │  FastAPI Backend     │  │
│   │  Port 3307   │  │  Port 1883   │  │  Port 8000           │  │
│   │  (Database)  │  │  (MQTT)      │  │  (REST API + Jobs)   │  │
│   └──────────────┘  └──────────────┘  └──────────────────────┘  │
│                                                                 │
│   ┌──────────────────────┐  ┌──────────────────────────────┐    │
│   │  Admin Portal        │  │  User Portal                 │    │
│   │  Port 3000           │  │  Port 3001                   │    │
│   │  (Owner Dashboard)   │  │  (Tenant Dashboard)          │    │
│   └──────────────────────┘  └──────────────────────────────┘    │
│                                                                 │
│   ┌─────────────────────────────────────────────────────────┐   │
│   │  Embedded Python 3.10 Runtime                           │   │
│   │  + uvicorn, fastapi, sqlalchemy, paho-mqtt, etc.        │   │
│   └─────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

### Installation — Step-by-Step

#### Pre-requisites

- Windows 10 version 1903 or later, or Windows 11 (64-bit only)
- At least 4 GB RAM (8 GB recommended for smooth operation with many devices)
- 500 MB free disk space (grows as sensor data accumulates)
- Internet connection during first installation (downloads Python 3.10 runtime)
- Administrator privileges (required for firewall rule configuration)

#### Installation Procedure

1. **Obtain the installer**: `IAA-v3.1.0.exe` (~176 MB)
2. **Run as Administrator**: Right-click the installer and select "Run as administrator"
   
   ![Windows App Installation - Run Installer](files/INSTALL-1.png)

3. **Accept the licence agreement**: Read and accept the terms
   
   ![Windows App Installation - Accept Licence](files/INSTALL-2.png)

4. **Choose installation directory**: Default is `C:\Program Files\IAA Server Manager\`

   > **Important**: The application creates additional data directories at `C:\Users\<username>\AppData\Local\IAA Server Manager\` for the database, logs, and Python runtime.
   
   ![Windows App Installation - Choose Directory](files/INSTALL-3.png)

5. **Wait for post-installation**: The installer automatically runs `post_install.exe` which performs:

   | Step | Action                 | Duration | What It Does                                                                                                              |
   | ---- | ---------------------- | -------- | ------------------------------------------------------------------------------------------------------------------------- |
   | 0    | Python Runtime Setup   | 30-60s   | Downloads Python 3.10 embeddable (~8 MB), installs pip, installs 13 backend packages (FastAPI, Uvicorn, SQLAlchemy, etc.) |
   | 1    | MariaDB Initialization | 10-20s   | Initializes the database data directory (`data\mysql\`)                                                                   |
   | 2    | Database Schema Import | 5-10s    | Creates `iaa_sensor_db` database, `iaa_app` user, imports all table schemas                                               |
   | 3    | Firewall Configuration | 5s       | Adds Windows Firewall inbound rules for ports 1883, 3000, 3001, 3307, 8000, 9001                                          |
   
   ![Windows App Installation - Post Install 1](files/INSTALL-4.png)
   ![Windows App Installation - Post Install 2](files/INSTALL-5.png)

6. **Launch**: Start "IAA Server Manager" from the Start Menu or Desktop shortcut

   ![Windows App Installation - Final Setup](files/INSTALL-6.png)

#### What Gets Installed Where

```
C:\Program Files\IAA Server Manager\
├── launcher.exe              # Main application executable
├── service_manager.py        # Service orchestration logic
├── static_server.py          # HTTP proxy for admin/user portals
├── backend\                  # FastAPI application code
│   ├── app\                  # API routers, models, schemas, analysis engine
│   ├── requirements.txt      # Python package dependencies
│   └── .env                  # Database connection configuration
├── owner-frontend\           # Admin portal HTML/CSS/JS
│   └── static\               # Dashboard, devices, map, analytics, etc.
├── user-app-frontend\        # User portal HTML/CSS/JS
│   └── static\               # Home, data, risk, alerts, ranking, settings
├── runtime\
│   ├── python\               # Embedded Python 3.10 + pip + packages
│   ├── mariadb\              # MariaDB server binaries
│   └── mosquitto\            # Mosquitto MQTT broker
├── data\
│   └── mysql\                # MariaDB data files (sensor data lives here)
└── logs\                     # Service log files
```

### Daily Admin Operations

#### Starting the Application

1. Launch from Start Menu or Desktop shortcut
2. The application opens with the **Services** tab active
3. All 5 services automatically start in sequence (MariaDB first, then Mosquitto, FastAPI, Admin Portal, User Portal)
4. Wait for all status indicators to turn **green** (~15-30 seconds)
5. Click the **Admin Portal** tab to access the full fleet dashboard

#### Monitoring Service Health

The Services tab provides real-time health monitoring:

| Status   | Indicator               | Meaning                 | Action Required                     |
| -------- | ----------------------- | ----------------------- | ----------------------------------- |
| Running  | Green dot               | Service is operational  | None                                |
| Starting | Yellow dot              | Service is booting up   | Wait 10-15 seconds                  |
| Error    | Red dot + error message | Service failed to start | Check Logs tab, see Troubleshooting |
| Stopped  | Grey dot                | Service is not running  | Click Start or Start All            |

#### Managing Services Individually

Each service card has three buttons:

- **Start** (green): Launch this specific service
- **Stop** (red): Gracefully shut down this service
- **Restart** (orange): Stop then immediately start this service

> **When to restart a service**: If the FastAPI backend stops responding to API calls, or if the Admin/User portals show stale data, restart the affected service. You do not need to restart all services — each operates independently once MariaDB is running.

#### Viewing Logs

The **Logs** tab provides real-time console output for troubleshooting:

1. Select a service from the dropdown (MariaDB, Mosquitto, FastAPI, Port 3000, Port 3001)
2. The log viewer shows the most recent output
3. Look for ERROR or WARNING lines to diagnose issues
4. Logs persist across service restarts within the same application session

#### System Tray & Background Operation

The application runs in the background via the Windows system tray:

- **Minimize**: Click the window close button (X) — application minimizes to tray, services keep running
- **Restore**: Double-click the tray icon
- **Quick controls**: Right-click tray icon for Start All / Stop All / Quit
- **Full shutdown**: Use "Quit" from tray menu or File > Quit — this stops all services and exits completely

> **Tip**: Set the application to start automatically with Windows using Task Scheduler. Create a basic task that runs `launcher.exe` at logon.

#### Menu Bar Options

| Menu | Item               | Shortcut | Description                                    |
| ---- | ------------------ | -------- | ---------------------------------------------- |
| File | Start All Services | —        | Starts all 5 services in order                 |
| File | Stop All Services  | —        | Stops all services gracefully                  |
| File | Open in Browser    | —        | Opens Admin Portal in your default web browser |
| File | Quit               | Ctrl+Q   | Stops all services and exits                   |
| Help | About              | —        | Shows version, developer credits               |

### Embedded Portals (Admin & User)

The Admin Portal and User Portal are embedded directly inside the Windows application using Qt WebEngine:

- **Admin Portal tab**: Loads `http://localhost:3000` — shows the full owner dashboard (Sections 8-14 of this guide)
- **User Portal tab**: Loads `http://localhost:3001` — shows what end-users see (Section 15 of this guide)
- **Auto-refresh**: If the portal service hasn't started yet, the tab polls every 5 seconds and automatically loads when ready
- **Seamless integration**: The portals work identically to opening them in a web browser

> **Pro tip**: You can also access the portals from any web browser on the same machine by navigating to `http://localhost:3000` (admin) or `http://localhost:3001` (user). This is useful for multi-monitor setups.

### Single Instance Lock

The application enforces a single-instance lock. If you try to launch a second instance while one is already running, it will detect the conflict (via TCP port 47199) and exit gracefully. This prevents database corruption from multiple MariaDB instances.

---

---


## 6. App 2 — Android User App

**Type**: Mobile Application (Android 8.0+) | **Technology**: Native Kotlin + Jetpack Compose + WebView | **Path**: `User Apps/Android/IAAUserApp/`

The Android app is designed for **end-users** — tenants, homeowners, or building occupants who want to monitor the air quality in their specific home or room. The admin distributes this app to users by sharing the APK file directly or publishing it to a private distribution channel.

### App Overview & Architecture

```
┌──────────────────────────────────────────────────────┐
│                  Android Device                       │
│                                                       │
│   ┌───────────────────────────────────────────────┐   │
│   │           IAA Air Quality App                 │   │
│   │                                               │   │
│   │   ┌──────────────┐  ┌──────────────────────┐  │   │
│   │   │ Splash Screen│  │ Server Settings      │  │   │
│   │   │ (1.8s)       │  │ (URL, Port, Timeout) │  │   │
│   │   └──────┬───────┘  └──────────┬───────────┘  │   │
│   │          v                     v              │   │
│   │   ┌────────────────────────────────────────┐  │   │
│   │   │               WebView                  │  │   │
│   │   │   ┌──────────────────────────────────┐ │  │   │
│   │   │   │   User Portal Web Interface      │ │  │   │
│   │   │   │   (7 tabs loaded from server)     │ │  │   │
│   │   │   └──────────────────────────────────┘ │  │   │
│   │   └────────────────────────────────────────┘  │   │
│   │                                               │   │
│   │   Native Features:                            │   │
│   │   - Pull-to-refresh                           │   │
│   │   - GPS permission handling                   │   │
│   │   - Network detection (WiFi/Mobile)           │   │
│   │   - Connection status bar                     │   │
│   │   - Error page with Retry                     │   │
│   │   - Double-back to exit                       │   │
│   └───────────────────────────────────────────────┘   │
│                         │                             │
│                         │ HTTPS (port 443)            │
│                         v                             │
│              talk2futurebuildings.systems              │
│              (or LAN IP:3001 for local)               │
└──────────────────────────────────────────────────────┘
```

### Building the APK (Admin Responsibility)

As the admin, you are responsible for building the Android APK and distributing it to end-users.

#### Requirements for Building

| Requirement    | Version                                   |
| -------------- | ----------------------------------------- |
| Android Studio | Latest stable (2024.x or newer)           |
| JDK            | 17 or newer (bundled with Android Studio) |
| Kotlin         | 1.9.24 (configured in project)            |
| Gradle         | 8.5.2 (configured in project)             |
| Android SDK    | API 26 minimum, API 34 target             |
| Build machine  | Windows, macOS, or Linux with 8 GB+ RAM   |

#### Build Steps

1. **Open Android Studio**
2. **Open the project**: File > Open > navigate to `User Apps/Android/IAAUserApp/`
3. **Wait for Gradle sync**: Watch the bottom progress bar — this downloads all dependencies (first time takes 2-5 minutes)
4. **Build the APK**:
   - Menu: Build > Build Bundle(s) / APK(s) > Build APK(s)
   - Wait for "BUILD SUCCESSFUL" message
   - Click **"locate"** in the notification popup to find the APK file
   - APK location: `app/build/outputs/apk/debug/app-debug.apk`
5. **For release builds** (optional, recommended for production):
   - Build > Generate Signed Bundle / APK > APK
   - Create or select a signing keystore
   - Choose "release" build variant
   - Output: `app/build/outputs/apk/release/app-release.apk`

#### Distributing the APK to End Users

Since this is a private/enterprise application, distribute via:

- **Direct file transfer**: Email, cloud storage link (Google Drive, OneDrive), or USB
- **QR code**: Generate a QR code linking to the APK download URL
- **MDM**: If your organization uses Mobile Device Management, push to managed devices

> **Important**: Users must enable "Install from unknown sources" in their Android settings to install the APK, since it is not distributed via Google Play Store.

### End-User Installation on Android

Provide these instructions to your end-users:

1. **Receive the APK file** from your administrator (via email, cloud link, or direct transfer)
2. **Enable unknown sources**:
   - Android 8+: Settings > Apps > Special app access > Install unknown apps > allow your file manager or browser
3. **Open the APK file** and tap "Install"
4. **Grant permissions when prompted**:

   | Permission     | Why It's Needed                                               | When It Appears                                        |
   | -------------- | ------------------------------------------------------------- | ------------------------------------------------------ |
   | Internet       | Connect to the IAA server                                     | Automatically granted (no prompt)                      |
   | Location (GPS) | Record your home's GPS coordinates during device registration | First time you tap the GPS button on the Register page |
   | Notifications  | Receive air quality alerts                                    | On first launch (Android 13+)                          |

5. **Launch the app** — the IAA Air Quality icon appears in your app drawer

### First-Time Setup & Server Connection

When the app launches for the first time:

1. **Splash screen** appears (1.8 seconds) with the IAA branding while the app initializes
2. **Automatic connection attempt** to the default server: `https://www.talk2futurebuildings.systems` (port 443)
3. If connection succeeds, the **User Portal** loads in the WebView
4. If connection fails, an **error screen** appears with:
   - "Connection Failed" headline
   - The server URL being attempted
   - Network type (WiFi / Mobile Data / None)
   - **Retry Connection** button
   - **Edit Server Settings** button

#### Configuring the Server (if needed)

1. Tap the **Settings gear icon** (top-right of the app bar)
2. The Settings screen shows three fields:

   | Field      | Default                                    | Description                                                   |
   | ---------- | ------------------------------------------ | ------------------------------------------------------------- |
   | Server URL | `https://www.talk2futurebuildings.systems` | Full URL of your IAA server. Include `http://` or `https://`  |
   | Port       | 443                                        | Port number. Use 443 for HTTPS production, 3001 for local dev |
   | Timeout    | 20 seconds                                 | How long to wait before declaring connection failure          |

3. **Test Connection**: Tap the green "Test Connection" button
   - Success: Shows "Connected — HTTP 200" in green
   - Failure: Shows the specific error (DNS failure, timeout, etc.) in red
4. **Network status indicator**: Shows whether connected via WiFi, Mobile Data, or offline
5. **Save**: Tap "Save" to apply. The app immediately reloads with the new server.
6. **Reset to Defaults**: Reverts all settings to the production server defaults.

#### Server URL Examples for Different Setups

| Scenario                  | Server URL                                 | Port | Notes                                                     |
| ------------------------- | ------------------------------------------ | ---- | --------------------------------------------------------- |
| Production (cloud)        | `https://www.talk2futurebuildings.systems` | 443  | Default — routes through Cloudflare tunnel                |
| Local network (same WiFi) | `http://192.168.1.100`                     | 3001 | Use the Windows server machine's LAN IP address           |
| Android Emulator          | `http://10.0.2.2`                          | 3001 | Special emulator IP that maps to host machine's localhost |
| VPN connection            | `http://10.8.0.1`                          | 3001 | Use the VPN server's IP address                           |

### Using the Android App — All 7 Tabs

Once connected, the app displays the full User Portal web interface with 7 tabs:

#### Tab 1: Register

New users start here to register their sensor device:

1. **Enter Device ID**: The 16-character hex ID from the Raspberry Pi sensor (e.g., `00000000db5b17e9`). This is printed on a label on the sensor unit.
2. **Enter Home Name**: A friendly name (e.g., "My Living Room", "Bedroom - 2nd Floor")
3. **Enter Email**: Contact email for notifications
4. **Set GPS Location**: Tap the GPS button to auto-detect location (requires location permission). This is used for the admin's Device Map view.
5. **Register**: Tap to register the device with the server. The app then navigates to the Home tab.

Alternatively, users can **connect to an existing device** if it's already registered (e.g., handed over from admin).

#### Tab 2: Home

The main dashboard showing live sensor readings:

| Widget                   | What It Shows                                                                                    |
| ------------------------ | ------------------------------------------------------------------------------------------------ |
| **Temperature card**     | Current temperature in degC with colour indicator (green = safe, orange = warning, red = danger) |
| **Humidity card**        | Current relative humidity (%) with colour indicator                                              |
| **CO2 card**             | Current CO2 in ppm with colour indicator                                                         |
| **PM2.5 card**           | Current particulate matter with colour indicator                                                 |
| **Mould Risk mini card** | Current risk level (LOW/MODERATE/HIGH/CRITICAL) with score                                       |
| **Trend chart**          | 24-hour sensor trend line with selectable range (24h / 1W / 1M / 1Y)                             |
| **Last reading card**    | Exact timestamp and values of the most recent sensor reading                                     |

#### Tab 3: Data

Detailed historical charts:

| Chart                  | Variables                       | Range Options               |
| ---------------------- | ------------------------------- | --------------------------- |
| Temperature & Humidity | Both overlaid on the same chart | 24 hours / 7 days / 30 days |
| CO2                    | CO2 concentration over time     | 24 hours / 7 days / 30 days |
| Particulate Matter     | PM1, PM2.5, PM10 overlaid       | 24 hours / 7 days / 30 days |

#### Tab 4: Risk

Mould and damp risk assessment:

| Feature                 | Description                                                                     |
| ----------------------- | ------------------------------------------------------------------------------- |
| **Risk gauge**          | Visual gauge showing overall risk score (0-100) with colour zones               |
| **Component breakdown** | Individual scores for Humidity, Temperature, Ventilation, PM, Duration          |
| **Recommendations**     | Actionable text advice based on current risk factors                            |
| **Assessment history**  | Table of past assessments with dates and scores                                 |
| **Run new assessment**  | Button to trigger an on-demand mould risk calculation using the latest 24h data |

#### Tab 5: Alerts

Notifications from the system and the admin:

| Feature             | Description                                                   |
| ------------------- | ------------------------------------------------------------- |
| **Alert list**      | All notifications sorted by date (newest first)               |
| **Severity badges** | CRITICAL (red), ALERT (orange), WARNING (yellow), INFO (blue) |
| **Unread badge**    | Number of unread notifications on the tab icon                |
| **Mark as read**    | Tap a notification to mark it as read                         |

Alerts include:

- Automated threshold breaches (HIGH_CO2, LOW_TEMP, HIGH_HUMIDITY, PM_ALERT)
- Mould risk notifications (when risk reaches HIGH or CRITICAL)
- Manual notifications sent by the administrator

#### Tab 6: Ranking

Gamified leaderboard:

| Feature              | Description                                                        |
| -------------------- | ------------------------------------------------------------------ |
| **Your position**    | "#3 out of 14 homes" with prominently displayed rank               |
| **Component scores** | Bar charts for Air Quality, Humidity, Ventilation, Temperature     |
| **Full leaderboard** | Scrollable list of all homes with scores (anonymized by home name) |
| **Period selector**  | Daily / Weekly / Monthly rankings                                  |

#### Tab 7: Settings

Device management:

| Feature               | Description                             |
| --------------------- | --------------------------------------- |
| **Edit device info**  | Change home name, location description  |
| **Update GPS**        | Re-capture current location             |
| **Server connection** | View/change current server URL and port |
| **Disconnect device** | Unlink this app from the sensor device  |

### Native Android Features

| Feature                 | How It Works                                                                                             |
| ----------------------- | -------------------------------------------------------------------------------------------------------- |
| **Pull-to-refresh**     | Swipe down from the top of the screen to reload the current page                                         |
| **Connection status**   | Top bar shows green (connected), yellow (connecting), red (error)                                        |
| **Network detection**   | Automatically detects WiFi vs Mobile Data and displays the connection type                               |
| **Double-back to exit** | First press of the back button navigates WebView history; second press exits the app                     |
| **Loading overlay**     | Shows a branded spinner with "Connecting to server..." while the page loads                              |
| **Error page**          | Full-screen error with Retry and Edit Server Settings buttons when connection fails                      |
| **SSL handling**        | Accepts self-signed certificates for local development environments                                      |
| **External links**      | Any URL that is not part of the IAA platform opens in the system browser                                 |
| **GPS auto-grant**      | When the web app requests geolocation, the Android app auto-grants if the manifest permission is allowed |

### Permissions Reference

| Permission      | Android Name             | Purpose                                          | User Prompt                  |
| --------------- | ------------------------ | ------------------------------------------------ | ---------------------------- |
| Internet        | `INTERNET`               | Connect to IAA server                            | No prompt (auto-granted)     |
| Network state   | `ACCESS_NETWORK_STATE`   | Detect online/offline status and connection type | No prompt (auto-granted)     |
| WiFi state      | `ACCESS_WIFI_STATE`      | Show WiFi network name                           | No prompt (auto-granted)     |
| Fine location   | `ACCESS_FINE_LOCATION`   | GPS for device registration                      | Runtime prompt on first use  |
| Coarse location | `ACCESS_COARSE_LOCATION` | Approximate location fallback                    | Runtime prompt on first use  |
| Notifications   | `POST_NOTIFICATIONS`     | Push notification alerts                         | Runtime prompt (Android 13+) |
| Vibrate         | `VIBRATE`                | Vibrate on notification                          | No prompt (auto-granted)     |

### Android App Screens and User Walkthrough

**1. Permissions and Access**

Android install application and wait 5-10 seconds and allow access to get notifications.

![App Setup and Notifications](files/Android%20USER-1.png)

**2. Server Connection**

Allow the app to connect to the server, wait for it to load.

![Server Connection](files/Android%20USER-2.png)

**3. Welcome Display & Registration**

Welcome display and register your sensor device to see the details.

![Register Device](files/Android%20USER-3.png)

**4. Login (Existing Devices)**

If already registered, login using device id.

![Login Device](files/Android%20USER-4.png)

**5. Device Homepage & Current Status**

Device homepage, current averages, and sensor trends.

![Device Homepage](files/Android%20USER-5.png)

**6. Recent Readings**

Last readings from your sensor.

![Sensor Readings](files/Android%20USER-6.png)

**7. Sensor Data Visualization (Climate)**

Visualize sensor data for 24h, 7days, 30 days for temperature, humidity, and CO2 levels.

![Climate Visualization](files/Android%20USER-7.png)

**8. Sensor Data Visualization (Particulates)**

Track and visualize the PM values graph.

![PM Visualization](files/Android%20USER-8.png)

**9. Mould and Damp Risk**

Mould and damp risk assessment.

![Risk Setup](files/Android%20USER-9.png)

**10. Admin Notifications & Alerts**

Notifications from the authors and admins of your device.

![User Notifications](files/Android%20USER-10.png)

**11. Rankings and Performance**

Your rankings and performance with respect to others.

![Ranking & Performance](files/Android%20USER-11.png)

**12. Settings**

Settings for connecting your device if required, if and when alerted by admins.

![Device Settings](files/Android%20USER-12.png)

**13. Server Info & Diagnostics**

Server connection tests with wifi or any internet to the ports, about, and developer information.

![Server Diagnostics](files/Android%20USER-13.png)

---

---


## 7. App 3 — Raspberry Pi Desktop User App

**Type**: Desktop Application (Raspberry Pi OS) | **Technology**: Python + PySide6 + Qt WebEngine | **Path**: `User Apps/RPI App/`

The Raspberry Pi app provides the **same end-user experience** as the Android app, but on a Raspberry Pi with a connected display. This is ideal for:

- Raspberry Pi units with a touchscreen or monitor acting as a permanent wall-mounted display
- Kiosk-mode installations where the sensor device doubles as a display device
- Users who prefer a desktop rather than mobile experience

### App Overview & Architecture

```
┌──────────────────────────────────────────────────────┐
│              Raspberry Pi (Sensor Device)             │
│                                                       │
│   ┌───────────────────────────┐                       │
│   │  Sensor Data Collection   │    (separate process) │
│   │  Pi_PM_CO2_data.py        │──> sends to server    │
│   └───────────────────────────┘                       │
│                                                       │
│   ┌───────────────────────────────────────────────┐   │
│   │           IAA Air Quality App                 │   │
│   │           (PySide6 + Qt WebEngine)             │   │
│   │                                               │   │
│   │   ┌──────────────────────────────────────┐    │   │
│   │   │         Header Bar                   │    │   │
│   │   │  [Logo] IAA Air Quality  [●] [⚙] [🔄]│    │   │
│   │   ├──────────────────────────────────────┤    │   │
│   │   │                                      │    │   │
│   │   │         Qt WebEngine View             │    │   │
│   │   │    (User Portal loaded from server)   │    │   │
│   │   │                                      │    │   │
│   │   │  Register | Home | Data | Risk |     │    │   │
│   │   │  Alerts | Ranking | Settings         │    │   │
│   │   │                                      │    │   │
│   │   ├──────────────────────────────────────┤    │   │
│   │   │    Status Bar: Connected | v3.0.0    │    │   │
│   │   └──────────────────────────────────────┘    │   │
│   │                                               │   │
│   │   Features:                                   │   │
│   │   - Branded splash screen                     │   │
│   │   - Auto-reconnect every 30 seconds           │   │
│   │   - Server settings dialog                    │   │
│   │   - Connection test button                    │   │
│   │   - Progress bar during page load             │   │
│   │   - Error page with retry guidance            │   │
│   │   - Menu bar (File > Settings, Refresh, Quit) │   │
│   └───────────────────────────────────────────────┘   │
│                         │                             │
│                         │ HTTPS (port 443)            │
│                         v                             │
│              talk2futurebuildings.systems              │
│              (or LAN IP:3001 for local)               │
└──────────────────────────────────────────────────────┘
```

### Installation on Raspberry Pi

#### System Requirements

| Requirement      | Minimum                                            |
| ---------------- | -------------------------------------------------- |
| Raspberry Pi     | Pi 3B+, Pi 4, Pi 5 (any model with display output) |
| Operating System | Raspberry Pi OS (Bookworm or newer, Debian 12+)    |
| Python           | 3.9 or newer (Python 3.13 supported)               |
| Display          | HDMI monitor, DSI touchscreen, or VNC              |
| Memory           | 1 GB+ RAM                                          |
| Storage          | 200 MB free space                                  |
| Network          | WiFi or Ethernet connection                        |

#### Automated Installation

SSH into the Raspberry Pi or open a terminal, then run:

```bash
# Navigate to the app directory
cd "User Apps/RPI App"

# Make the installer executable
chmod +x install.sh

# Run the installer
./install.sh
```

The installer performs the following steps:

| Step | Action                     | What It Does                                                                                                                     |
| ---- | -------------------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| 1    | Create virtual environment | `python3 -m venv .venv` — isolated Python environment                                                                            |
| 2    | Upgrade pip                | Ensures latest pip for package installation                                                                                      |
| 3    | Install dependencies       | `pip install PySide6>=6.8.2 requests>=2.31.0` (Qt framework + HTTP client)                                                       |
| 4    | Create desktop launcher    | Adds "IAA Air Quality" to the Raspberry Pi OS application menu (under Network/Monitor/Science categories) with the IAA logo icon |

After installation:

- **Launch from app menu**: Look for "IAA Air Quality" in the application menu
- **Launch from terminal**: `cd "User Apps/RPI App" && .venv/bin/python src/main.py`

#### Manual Installation

If the automated installer doesn't work (e.g., different Linux distribution):

```bash
cd "User Apps/RPI App"

# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run the app
python src/main.py
```

### First-Time Setup & Server Connection

When launched for the first time:

1. **Branded splash screen** appears for 1.8 seconds showing:
   - IAA logo
   - "IAA Air Quality" title
   - "Indoor Air Quality Monitoring" subtitle
   - "Raspberry Pi Desktop App — v3.0.0"
   - Developer credit

2. **Main window opens maximized** with the header bar showing:
   - IAA logo + app name (left)
   - Connection status dot (right) — yellow during connection, green on success, red on failure
   - Current server URL
   - **Server** and **Refresh** buttons

3. **Automatic connection** to the default server: `https://www.talk2futurebuildings.systems` (port 443)

4. If connection fails:
   - Status dot turns **red**
   - Status bar shows "Connection failed"
   - WebView displays a **styled error page** with:
     - The attempted URL
     - "Could not connect to the IAA server" message
     - Guidance to use Server Settings
   - **Auto-reconnect** activates: silently retries every 30 seconds
   - When the server becomes available, the page automatically loads

#### Configuring the Server

Two ways to open Server Settings:

| Method            | How                         |
| ----------------- | --------------------------- |
| Menu bar          | File > Server Settings      |
| Keyboard shortcut | Ctrl+, (comma)              |
| Header button     | Click the "⚙ Server" button |

The Server Settings dialog contains:

| Field      | Default                                    | Range/Validation                        |
| ---------- | ------------------------------------------ | --------------------------------------- |
| Server URL | `https://www.talk2futurebuildings.systems` | Must start with `http://` or `https://` |
| Port       | 443                                        | 1-65535                                 |
| Timeout    | 20 seconds                                 | 3-120 seconds                           |

Actions in the dialog:

- **Test Connection**: Tests HTTP/HTTPS connectivity to the specified server. Shows green checkmark on success or red X with error details on failure.
- **Save**: Saves settings to `~/.iaa_user_app_config.json` and immediately reloads the web page.
- **Reset to Defaults**: Reverts all fields to production defaults.
- **Cancel**: Closes without saving.

**URL preview** updates in real-time as you type, showing the full URL that will be used (e.g., `https://www.talk2futurebuildings.systems` or `http://192.168.1.100:3001`).

> **Note on standard ports**: When port is 443 (HTTPS) or 80 (HTTP), the port number is omitted from the URL since these are standard ports.

### Using the Raspberry Pi App

The app loads the same User Portal web interface as the Android app (all 7 tabs — see Section 21.5 above). The key differences are:

| Feature            | Android App          | Raspberry Pi App                               |
| ------------------ | -------------------- | ---------------------------------------------- |
| Pull-to-refresh    | Swipe down gesture   | Press F5 or click "Refresh" button             |
| Navigation         | Android back button  | Menu bar                                       |
| Server settings    | Gear icon in app bar | File > Server Settings or Ctrl+,               |
| Error recovery     | Retry/Edit buttons   | Auto-reconnect every 30 seconds                |
| Window sizing      | Full-screen mobile   | Resizable desktop window (default: 1200x820)   |
| Keyboard shortcuts | N/A                  | F5 = Refresh, Ctrl+, = Settings, Ctrl+Q = Quit |

### Menu Bar Reference

| Menu     | Item            | Shortcut | Action                                                |
| -------- | --------------- | -------- | ----------------------------------------------------- |
| **File** | Refresh         | F5       | Reloads the current web page                          |
| **File** | Server Settings | Ctrl+,   | Opens the server configuration dialog                 |
| **File** | Quit            | Ctrl+Q   | Closes the application                                |
| **Help** | About           | —        | Shows app version, developer credit, and project info |

### Connection Status Indicators

The header bar dot shows real-time connection state:

| Dot Colour | State      | Meaning                                                        |
| ---------- | ---------- | -------------------------------------------------------------- |
| Yellow     | Connecting | Page is loading or reconnecting                                |
| Green      | Connected  | Server response received, page loaded successfully             |
| Red        | Failed     | Server unreachable — auto-reconnect active (retries every 30s) |
| Grey       | Initial    | App just launched, no connection attempt yet                   |

The status bar at the bottom shows additional detail:

- "IAA Air Quality v3.0.0 — Ready" (initial state)
- "Loading..." (during page load)
- "Connected" (successful connection)
- "Connection failed" (error state)

### Configuration File

Settings are stored in a JSON file at: `~/.iaa_user_app_config.json`

```json
{
  "server_url": "https://www.talk2futurebuildings.systems",
  "server_port": 443,
  "request_timeout_seconds": 20
}
```

This file is created automatically when you first save settings. Delete it to reset to defaults.

### Running Alongside Sensor Data Collection

On a Raspberry Pi that also runs the sensor data collection script (`Pi_PM_CO2_data.py`), both processes run simultaneously:

- **Sensor script**: Runs in the background, collecting PM, CO2, temperature, and humidity data from connected sensors (SDS011, SCD41) and sending it to the server
- **IAA Air Quality app**: Runs in the foreground, displaying the data from the server in a graphical interface

These are independent processes — the app displays data from the server, not directly from the sensors. This means:

- The app works even on a Pi without sensors (display-only kiosk)
- The sensor script works without the app (headless data collection)
- Both can run together on the same Pi (sensor + display)

### Raspberry Pi Field Details & Hardware Setup

Here are reference photographs from real physical testing of the Raspberry Pi units running the sensor scripts and application interface:

![Raspberry Pi Hardware Setup 1](files/RaspberryPI-1.jpeg)
![Raspberry Pi Hardware Setup 2](files/RaspberryPI-2.jpeg)
![Raspberry Pi Hardware Setup 3](files/RaspberryPI-3.jpeg)
![Raspberry Pi Hardware Setup 4](files/RaspberryPI-4.jpeg)

---

---


## 8. Admin Portal - Dashboard

**URL**: `http://localhost:3000` | **Navigation**: Sidebar > Dashboard

![Admin Dashboard](files/ADMIN-1.png)

The Dashboard provides a high-level fleet overview through KPI cards and quick-glance metrics.

### KPI Cards

| Card              | What It Shows                                      | How to Read It                                                                     |
| ----------------- | -------------------------------------------------- | ---------------------------------------------------------------------------------- |
| **Total Devices** | Number of registered sensor devices                | All devices that have been registered via the API, whether active or not           |
| **Online Now**    | Devices that sent data within the last 5 minutes   | If this number is lower than expected, some sensors may be offline or disconnected |
| **Offline**       | Active devices that haven't reported in 5+ minutes | Click to see which specific device IDs are offline                                 |
| **Unread Alerts** | Number of unread notifications across all devices  | Includes both automated threshold alerts and manual admin notifications            |

### Risk Distribution

A visual summary showing how many devices fall into each mould risk category:

| Risk Level   | Score Range | Colour | Meaning                                                         |
| ------------ | ----------- | ------ | --------------------------------------------------------------- |
| **LOW**      | 0-25        | Green  | Good conditions. No action needed.                              |
| **MODERATE** | 26-50       | Yellow | Some concern. Monitor humidity and temperature.                 |
| **HIGH**     | 51-75       | Orange | Action recommended. Improve ventilation, consider dehumidifier. |
| **CRITICAL** | 76-100      | Red    | Immediate action required. Risk of active mould growth.         |

### How to Use the Dashboard

1. **Check daily**: Open the Dashboard each morning to see fleet health at a glance
2. **Investigate offline devices**: If "Offline" count is non-zero, check if sensors need battery replacement or network reconnection
3. **Monitor risk distribution**: If HIGH or CRITICAL counts increase, drill down into affected devices via the Devices page
4. **Track unread alerts**: Click on the alert count to navigate to the Alerts page and review notifications

---

---


## 9. Admin Portal - Devices

**URL**: `http://localhost:3000` | **Navigation**: Sidebar > Devices

![Admin Devices](files/ADMIN-2.png)

The Devices page is your central device management hub. It provides a searchable, filterable, sortable table of all registered sensor devices.

### Device Table Columns

| Column          | Description                                                                               |
| --------------- | ----------------------------------------------------------------------------------------- |
| **Device ID**   | Unique 16-character hex identifier (Raspberry Pi serial number, e.g., `00000000db5b17e9`) |
| **Home Name**   | Human-friendly name (e.g., "Home02Device02", "Living Room - Cardiff")                     |
| **Location**    | Physical description (e.g., "Living room, Cardiff")                                       |
| **Owner Email** | Contact email for the device owner                                                        |
| **Status**      | Online (green dot) or Offline (grey dot), based on 5-minute heartbeat                     |
| **Risk Level**  | Latest mould risk assessment (LOW/MODERATE/HIGH/CRITICAL)                                 |
| **Last Seen**   | Timestamp of the most recent sensor reading                                               |
| **Registered**  | When the device was first added to the system                                             |

### Filtering & Search

- **Search bar**: Type any text to filter by device ID, home name, or location description
- **Status filter**: `All | Online | Offline | Active | Inactive`
- **Risk filter**: `All | LOW | MODERATE | HIGH | CRITICAL`
- **Sort by**: `Registered At | Last Seen | Home Name | Device ID` (ascending or descending)
- **Pagination**: Navigate through pages of 25 devices at a time (configurable up to 200)

### Device Actions

#### Registering a New Device

Before a Raspberry Pi sensor can send data, it must be registered:

```json
POST /api/homes/
{
  "device_id": "00000000db5b17e9",
  "home_name": "Home02 - Living Room",
  "owner_email": "tenant@example.com",
  "location_desc": "Living room, first floor, Cardiff",
  "latitude": 51.4816,
  "longitude": -3.1791
}
```

This creates the device entry and automatically generates a per-device readings table (`readings_00000000db5b17e9`).

#### Renaming a Device

To change a device's name, location, or other metadata:

```json
PUT /api/homes/{device_id}
{
  "home_name": "Apartment B - Bedroom",
  "location_desc": "Bedroom, second floor, Cardiff",
  "latitude": 51.4820,
  "longitude": -3.1785
}
```

You can also change the `device_id` itself (e.g., when replacing a Raspberry Pi). The system will automatically rename the underlying readings table.

#### Toggling Active/Inactive

Devices can be marked as inactive without deleting their data:

- **Active**: Device is included in aggregations, rankings, and assessments
- **Inactive**: Device is excluded from all background processing but historical data is preserved

Toggle via: `PATCH /api/owner/devices/{device_id}/toggle`

> **Use case**: Mark a device inactive when a tenant moves out, or when a sensor is temporarily removed for maintenance.

#### Deleting a Device

**Warning**: Deleting a device permanently removes all its historical sensor data.

```
DELETE /api/homes/{device_id}
```

This drops the per-device readings table and removes the device from the homes registry.

---

---


## 10. Admin Portal - Device Map

**URL**: `http://localhost:3000` | **Navigation**: Sidebar > Device Map

![Admin Device Map](files/ADMIN-3.png)

An interactive Leaflet map showing all devices that have GPS coordinates (latitude/longitude). Each device appears as a coloured marker:

| Marker Colour | Meaning               |
| ------------- | --------------------- |
| Green         | Online, LOW risk      |
| Yellow        | Online, MODERATE risk |
| Orange        | Online, HIGH risk     |
| Red           | Online, CRITICAL risk |
| Grey          | Offline               |

### How to Use the Map

1. **Zoom and pan** to see device clusters
2. **Click any marker** to see a popup with device name, ID, online status, risk score, and last seen timestamp
3. **Identify geographic patterns**: Are devices near certain areas consistently showing higher risk? This could indicate regional climate factors, building construction quality, or neighbourhood ventilation characteristics.

### Adding GPS Coordinates to Devices

When registering or updating a device, include latitude and longitude:

```json
PUT /api/homes/{device_id}
{
  "latitude": 51.4816,
  "longitude": -3.1791
}
```

> **Tip**: Use Google Maps to find coordinates - right-click any location and copy the coordinates.

---

---


## 11. Admin Portal - Analytics

**URL**: `http://localhost:3000` | **Navigation**: Sidebar > Analytics

![Admin Analytics Part 1](files/ADMIN-4.png)
![Admin Analytics Part 2](files/ADMIN-5.png)

The Analytics page provides statistical analysis beyond basic averages. This is the most powerful diagnostic tool in the admin's arsenal.

### Advanced Analytics Features

The system computes the following for each device over a configurable lookback window (6 to 720 hours):

#### Per-Device Statistics

For each of Temperature, Humidity, CO2, and PM2.5:

| Metric                       | What It Means                                                                                                                      |
| ---------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| **Count**                    | Number of readings in the period                                                                                                   |
| **Mean**                     | Average value                                                                                                                      |
| **Std (Standard Deviation)** | How much values fluctuate. Higher std = more variable conditions                                                                   |
| **Min / Max**                | Extreme values in the period                                                                                                       |
| **Trend Slope**              | Direction of change. Positive = increasing, Negative = decreasing. A rising humidity slope of >0.03 indicates worsening conditions |
| **Anomaly Count**            | Number of readings with z-score > 2.2 (statistical outliers)                                                                       |
| **Volatility (%)**           | Coefficient of variation. High volatility (>35% for PM) indicates unstable conditions                                              |

#### Anomaly Detection

The system computes a **Composite Anomaly Index** (0-100) per device based on:

- CO2 anomaly count (weight: 8 points each)
- Humidity anomaly count (weight: 6 points each)
- PM anomaly count (weight: 7 points each)
- CO2 volatility above 10% (weight: 0.35x)
- PM volatility above 20% (weight: 0.25x)
- Risk score above 35 (weight: 0.4x)

Anomaly levels:

- **LOW** (0-29): Normal operating conditions
- **MODERATE** (30-49): Unusual patterns detected
- **HIGH** (50-69): Clear anomalies requiring investigation
- **CRITICAL** (70-100): Severe environmental issues detected

When a device reaches HIGH or CRITICAL anomaly level, the system can automatically create admin alerts.

#### Cross-Device Correlations

The analytics engine computes Pearson correlations across all devices:

| Correlation          | What It Reveals                                                                                               |
| -------------------- | ------------------------------------------------------------------------------------------------------------- |
| **Humidity vs Risk** | How strongly humidity drives mould risk across your fleet. Values > 0.35 suggest humidity is a primary driver |
| **CO2 vs Risk**      | Whether poor ventilation correlates with higher risk                                                          |
| **PM2.5 vs Risk**    | Whether particulate matter is associated with risk                                                            |

#### Automated Recommendations

Based on the correlation analysis, the system generates fleet-wide recommendations such as:

- "Humidity has a strong positive correlation with mould risk; prioritize ventilation/dehumidification in high RH homes."
- "CO2 is strongly linked to elevated risk; improve airflow in homes with poor ventilation signatures."
- "PM2.5 excursions are associated with higher risk; investigate cooking/combustion and filtration opportunities."

### How to Use Analytics

1. **Default view**: Start with 48 hours, all devices
2. **Investigate specific devices**: Use the device_id filter to zoom into a problematic home
3. **Extend the window**: For seasonal patterns, use 168 hours (1 week) or 720 hours (30 days)
4. **Focus on anomalies**: Devices are sorted by anomaly index (highest first) so the most concerning appear at the top
5. **Enable auto_alerts**: When ON (default), the system creates notifications for HIGH/CRITICAL anomalies

---

---


## 12. Admin Portal - Rankings

**URL**: `http://localhost:3000` | **Navigation**: Sidebar > Rankings

![Admin Customer Rankings](files/ADMIN-6.png)

The Rankings page displays a gamified leaderboard comparing indoor environment quality across all monitored homes.

### Scoring System

Rankings invert the mould risk score: **100 = perfect environment, 0 = worst conditions**.

Each home receives four sub-scores:

| Sub-Score       | What It Measures                             | Perfect Score Means                           |
| --------------- | -------------------------------------------- | --------------------------------------------- |
| **Air Quality** | PM2.5 concentration                          | Clean air, low particulate matter             |
| **Humidity**    | Distance from ideal 40-60% RH                | Relative humidity well within safe range      |
| **Ventilation** | CO2 levels as a proxy for fresh air exchange | Good airflow, CO2 well below 1000 ppm         |
| **Temperature** | Proximity to ideal 18-21 degC range          | Comfortable temperature, no condensation risk |

### Ranking Periods

| Period      | Computation               | Use Case                                  |
| ----------- | ------------------------- | ----------------------------------------- |
| **DAILY**   | Based on yesterday's data | Day-to-day monitoring, immediate feedback |
| **WEEKLY**  | Aggregated over 7 days    | Smooths out daily fluctuations            |
| **MONTHLY** | Aggregated over 30 days   | Long-term trends and seasonal patterns    |

### How to Use Rankings

1. **Identify underperformers**: Homes consistently ranking at the bottom need investigation
2. **Motivate improvements**: Share rankings with tenants to encourage better ventilation habits
3. **Track improvements over time**: After installing a dehumidifier or improving ventilation, watch the ranking improve
4. **Compare similar properties**: Homes in similar buildings should have similar rankings - large differences indicate localized issues

---

---


## 13. Admin Portal - Alerts & Notifications

**URL**: `http://localhost:3000` | **Navigation**: Sidebar > Alerts

![Admin Alerts](files/ADMIN-7.png)

The Alerts page shows all notifications generated across the fleet, with the most recent first.

### Notification Types

The system generates six types of notifications:

| Type              | Trigger                                   | Threshold        | Severity       |
| ----------------- | ----------------------------------------- | ---------------- | -------------- |
| **HIGH_CO2**      | CO2 reading exceeds safe level            | > 1,500 ppm      | WARNING        |
| **LOW_TEMP**      | Temperature drops below NHS minimum       | < 16 degC        | WARNING        |
| **HIGH_HUMIDITY** | Humidity enters mould-risk zone           | > 75% RH         | WARNING        |
| **PM_ALERT**      | Particulate matter exceeds WHO guideline  | PM2.5 > 25 ug/m3 | ALERT          |
| **MOULD_RISK**    | Mould assessment returns HIGH or CRITICAL | Risk score > 50  | ALERT/CRITICAL |
| **INFO**          | Manual admin notification or system info  | N/A              | INFO           |

### Severity Levels

| Severity     | Meaning                             | Recommended Action                                       |
| ------------ | ----------------------------------- | -------------------------------------------------------- |
| **INFO**     | Informational update                | Read and acknowledge                                     |
| **WARNING**  | Threshold breached but not critical | Monitor and investigate within 24 hours                  |
| **ALERT**    | Significant environmental issue     | Take corrective action within a few hours                |
| **CRITICAL** | Immediate health or property risk   | Respond immediately - contact tenant, deploy remediation |

### Alert Rate Limiting

To prevent notification spam, the system enforces rate limiting:

- **Threshold alerts** (CO2, temp, humidity, PM): Maximum one notification per type per device per hour
- **Mould risk alerts**: One per assessment cycle (configurable, default 24 hours)
- **Analytics anomaly alerts**: Deduplicated within a 6-hour window

### Sending Manual Notifications

Administrators can send custom alerts to individual devices or broadcast to all devices:

```json
POST /api/owner/notifications/manual
{
  "device_id": "00000000db5b17e9",
  "send_to_all": false,
  "only_active": true,
  "notification_type": "INFO",
  "severity": "WARNING",
  "title": "Scheduled Maintenance",
  "message": "Sensor firmware update will be pushed tonight at 2 AM. No action needed."
}
```

### Managing Alerts

- **Mark as read**: Click on an alert to mark it as read. This updates the unread badge on the Dashboard.
- **Filter**: View only unread alerts or all alerts
- **Limit**: Configure how many alerts to display (up to 500)

### How to Use Alerts Effectively

1. **Daily check**: Review unread alerts at least once per day
2. **Prioritize CRITICAL**: Always address CRITICAL alerts immediately
3. **Pattern recognition**: If the same device generates repeated HIGH_HUMIDITY alerts, investigate insulation, ventilation, or tenant behaviour (drying clothes indoors, etc.)
4. **Use manual notifications**: When you identify an issue, send a targeted notification to the affected tenant with specific remediation steps

---

---


## 14. Admin Portal - Reports

**URL**: `http://localhost:3000` | **Navigation**: Sidebar > Reports

![Admin Reports](files/ADMIN-8.png)

The Reports page generates structured JSON reports for one or all devices over a configurable period.

### Report Contents

Each device report includes:

| Section             | Details                                                  |
| ------------------- | -------------------------------------------------------- |
| **Device Info**     | Device ID, home name, location, GPS coordinates          |
| **Period**          | Number of days covered                                   |
| **Reading Count**   | Total sensor readings in the period                      |
| **Averages**        | Mean temperature, humidity, CO2, PM2.5                   |
| **Latest Risk**     | Most recent mould assessment score, level, and timestamp |
| **Daily Breakdown** | Day-by-day averages and reading counts                   |

### Generating Reports

- **All devices**: `GET /api/owner/report?days=7`
- **Single device**: `GET /api/owner/report?device_id=00000000db5b17e9&days=30`
- **Custom period**: Adjust `days` parameter (1-90)

### How to Use Reports

1. **Weekly reports**: Generate 7-day reports every Monday to track week-over-week trends
2. **Tenant communication**: Use report data to provide evidence-based advice to tenants
3. **Compliance documentation**: For property managers, reports serve as documented proof of environmental monitoring
4. **Seasonal comparisons**: Compare 30-day reports across seasons to understand how weather affects indoor conditions

---

---


## 15. User Portal (End-User View)

**URL**: `http://localhost:3001` | **Navigation**: Launcher > User Portal tab

The User Portal is designed for individual homeowners and tenants. It shows data for a specific device in a simplified, non-technical format.

### What End Users See

| Feature                 | Description                                                             |
| ----------------------- | ----------------------------------------------------------------------- |
| **Current Readings**    | Latest temperature, humidity, CO2, and PM values with visual indicators |
| **Mould Risk Gauge**    | Simple gauge showing current risk level (LOW/MODERATE/HIGH/CRITICAL)    |
| **Readings History**    | Charts of sensor data over time with zoom/pan controls                  |
| **Notifications**       | Alerts and recommendations specific to their device                     |
| **Air Quality Ranking** | Where their home ranks compared to other properties                     |
| **Recommendations**     | Actionable advice generated by the mould risk engine                    |

### How the User Portal Differs from Admin Portal

| Feature              | Admin Portal     | User Portal             |
| -------------------- | ---------------- | ----------------------- |
| See all devices      | Yes              | No (single device only) |
| Fleet analytics      | Yes              | No                      |
| Device management    | Yes              | No                      |
| Manual notifications | Yes (send)       | No (receive only)       |
| Reports              | All devices      | Own device only         |
| Complexity           | High (technical) | Low (user-friendly)     |

---

---


## 16. Mould & Damp Risk Analysis Engine

The heart of the system is a scientifically grounded mould risk analysis engine based on UK building standards.

### Standards & References

| Standard                  | Relevance                                                                |
| ------------------------- | ------------------------------------------------------------------------ |
| **CIBSE Guide A**         | Recommended indoor RH 40-70%, temperature >= 18 degC                     |
| **BS 5250:2021**          | Management of moisture in buildings                                      |
| **BS EN ISO 13788**       | Hygrothermal performance, surface temperature to avoid critical humidity |
| **BRE Report BR 262**     | Thermal insulation: avoiding risks                                       |
| **WHO Guidelines (2009)** | Indoor Air Quality: Dampness and Mould                                   |
| **HHSRS**                 | Housing Health and Safety Rating System - damp and mould growth hazard   |

### Scoring Model (0-100)

The risk score is composed of five weighted components:

| Component              | Max Points | What is Measured                         |
| ---------------------- | ---------- | ---------------------------------------- |
| **Humidity**           | 35         | Average RH, peak RH, duration above 70%  |
| **Temperature**        | 25         | Average temperature, minimum temperature |
| **Ventilation (CO2)**  | 20         | Average CO2, peak CO2                    |
| **Particulate Matter** | 10         | Average PM2.5, average PM10              |
| **Duration**           | 10         | How long bad conditions persist          |

#### Humidity Scoring (0-35 points)

| Condition              | Points   |
| ---------------------- | -------- |
| Average RH >= 85%      | 20       |
| Average RH >= 75%      | 15       |
| Average RH >= 65%      | 8        |
| Average RH >= 55%      | 3        |
| Peak RH >= 90%         | +8       |
| Peak RH >= 80%         | +5       |
| Peak RH >= 70%         | +2       |
| % of time above 70% RH | Up to +7 |

#### Temperature Scoring (0-25 points)

| Condition              | Points |
| ---------------------- | ------ |
| Average temp < 12 degC | 18     |
| Average temp < 14 degC | 14     |
| Average temp < 16 degC | 10     |
| Average temp < 18 degC | 5      |
| Average temp < 20 degC | 2      |
| Minimum temp < 10 degC | +7     |
| Minimum temp < 14 degC | +5     |
| Minimum temp < 16 degC | +3     |

#### Ventilation/CO2 Scoring (0-20 points)

| Condition               | Points |
| ----------------------- | ------ |
| Average CO2 >= 2000 ppm | 14     |
| Average CO2 >= 1500 ppm | 10     |
| Average CO2 >= 1000 ppm | 5      |
| Average CO2 >= 800 ppm  | 2      |
| Peak CO2 >= 2500 ppm    | +6     |
| Peak CO2 >= 1500 ppm    | +4     |
| Peak CO2 >= 1000 ppm    | +2     |

#### PM Scoring (0-10 points)

| Condition                 | Points |
| ------------------------- | ------ |
| Average PM2.5 >= 25 ug/m3 | 6      |
| Average PM2.5 >= 15 ug/m3 | 4      |
| Average PM2.5 >= 10 ug/m3 | 2      |
| Average PM10 >= 50 ug/m3  | +4     |
| Average PM10 >= 25 ug/m3  | +2     |
| Average PM10 >= 15 ug/m3  | +1     |

#### Duration Scoring (0-10 points)

Calculated from the fraction of time spent in bad conditions:

- 70% weight on hours with RH > 70%
- 30% weight on hours with temp < 16 degC

Mould needs sustained conditions (>6 hours per day) to germinate, which is why duration is a separate scoring component.

### Dew Point Calculation

The engine also computes the **dew point** using the Magnus formula:

```
Dew Point = (237.7 x alpha) / (17.27 - alpha)
where alpha = (17.27 x T) / (237.7 + T) + ln(RH / 100)
```

When the difference between room temperature and dew point is less than 3 degC, condensation on cold surfaces is very likely. The system generates a specific recommendation when this condition is detected.

### Automated Recommendations

Based on the risk breakdown, the engine generates actionable text recommendations:

- **Humidity critical**: "Use dehumidifiers immediately and check for water leaks"
- **Humidity elevated**: "Open windows or use a dehumidifier to bring RH below 60%"
- **Temperature too low**: "NHS recommends heating to at least 18 degC. Consider improving insulation"
- **Poor ventilation**: "Open windows regularly or install trickle vents / mechanical ventilation"
- **High PM**: "Could indicate existing mould spores. Consider HEPA air purifier"
- **Dew point close**: "Condensation very likely. Wipe windows daily and improve ventilation"

---

---


## 17. Health Guidance & Thresholds

### Safe Indoor Environment Parameters

| Parameter       | Safe Range | Warning Level | Danger Level |
| --------------- | ---------- | ------------- | ------------ |
| **Temperature** | 18-24 degC | < 16 degC     | < 12 degC    |
| **Humidity**    | 40-60% RH  | > 65% RH      | > 80% RH     |
| **CO2**         | < 800 ppm  | > 1000 ppm    | > 1500 ppm   |
| **PM2.5**       | < 10 ug/m3 | > 15 ug/m3    | > 25 ug/m3   |
| **PM10**        | < 20 ug/m3 | > 25 ug/m3    | > 50 ug/m3   |

### Why These Thresholds?

- **18 degC minimum**: Below this, cold surfaces create condensation points. The NHS identifies this as the minimum safe temperature, especially for elderly, children, and those with respiratory conditions.
- **60% RH maximum**: Above this, dust mites thrive. Above 70%, mould spores begin to germinate within 24-48 hours on susceptible surfaces.
- **1000 ppm CO2**: ASHRAE Standard 62.1 and CIBSE Guide A identify this as the threshold for well-ventilated spaces.
- **25 ug/m3 PM2.5**: WHO 24-hour guideline. Chronic exposure above this level increases cardiovascular and respiratory disease risk.

### Practical Actions for Building Managers

| Problem                    | Root Cause                                                            | Solution                                                                                                               |
| -------------------------- | --------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| High humidity (>70%)       | Poor ventilation, drying clothes indoors, no extractor fans           | Install extractor fans in kitchens/bathrooms, ensure trickle vents are open, advise tenants not to dry clothes indoors |
| Low temperature (<16 degC) | Poor insulation, heating off, fuel poverty                            | Improve insulation (cavity walls, loft), check heating system, refer tenant to energy support schemes                  |
| High CO2 (>1500 ppm)       | No ventilation, sealed windows, overcrowding                          | Install mechanical ventilation with heat recovery (MVHR), open windows 15 min daily, check window trickle vents        |
| High PM2.5 (>25 ug/m3)     | Cooking without extraction, smoking, external pollution, mould spores | Use cooker hoods, ban indoor smoking, install HEPA air purifiers, address mould source                                 |
| Condensation on windows    | Temp near dew point, cold bridges at window frames                    | Double glazing, thermal breaks, wipe daily, improve ventilation                                                        |

---

---


## 18. Sensor Data Ingestion & Auto-Saving

### HTTP REST API (Primary method)

Raspberry Pi devices send data via HTTP POST:

```json
POST /api/readings/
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

#### Bulk Ingestion (CSV imports)

For importing historical data or batch uploads (up to 10,000 rows per request):

```json
POST /api/readings/bulk
[
  {"device_id": "...", "recorded_at": "...", "pm1": 5.0, "pm25": 8.0, "pm10": 12.0, "co2": 650, "temperature": 21.5, "humidity": 55.0},
  {"device_id": "...", "recorded_at": "...", "pm1": 5.1, "pm25": 8.2, "pm10": 12.1, "co2": 660, "temperature": 21.3, "humidity": 55.5}
]
```

### MQTT (Alternative method)

Devices can also publish to the Mosquitto broker:

- **Topic**: `iaa/{device_id}/data`
- **Payload**: Same JSON format as the HTTP body
- **QoS**: 1 (at least once delivery)

The FastAPI backend subscribes to `iaa/+/data` and processes incoming MQTT messages identically to HTTP POST.

### Testing with Dummy Data

Use the provided script to send simulated sensor data:

```bash
python send_live_data_all_devices.py --interval 5 --url http://localhost:3000
```

This script discovers all device data files in the project, sends readings from 14 simulated household devices, and rotates through data every 5 seconds per device. Can also target the external tunnel: `--url https://www.talk2futurebuildings.systems`

---

### Dynamic Database Saving (Auto-Saving)

The backend system implements an intelligent auto-saving architecture when processing sensor payloads from any of the devices:

1. **Payload Reception**: The FastAPI `POST /api/readings/` endpoint or the Mosquitto MQTT broker receives the JSON payload containing the `device_id`, timestamp, and raw sensor values.
2. **Table Existence Check**: The database engine instantly checks if a specific table for this device (e.g., `readings_00000000db5b17e9`) exists.
3. **Dynamic Table Creation**: If the table does not exist (i.e., this is the first time the device is sending data), the backend uses SQLAlchemy to automatically generate a brand new SQL table strictly for this `device_id`.
4. **Data Insertion**: The payload is securely parsed, validated, and inserted as a new row in the device's dedicated table.
5. **Threshold Evaluation**: Immediately after saving, the backend cross-references the new row against the Health Guidance Thresholds, automatically firing an alert if conditions are dangerous.

This isolated table design ensures that queries for the Admin or User portals are lightning-fast because the database doesn't have to sift through one giant table containing millions of rows from all devices combined.

---


## 19. Database Schema Reference

The system uses a highly relational MariaDB configuration utilizing dynamic partitions for telemetry data.

| Table Name | Purpose & Primary Keys | Important Columns |
|------------|------------------------|-------------------|
| `homes` | Device Registry (Metadata regarding physical locations) | `device_id` (PK), `home_name`, `owner_email`, `latitude`, `longitude`, `is_active` |
| `readings_<device_id>` | dynamically generated per-device table. Stores raw 10s intervals. | `id` (PK), `recorded_at`, `pm1`, `pm25`, `pm10`, `co2`, `temperature`, `humidity` |
| `hourly_summary` | Aggregated hourly extremes and averages | `id` (PK), `device_id`, `hour_timestamp`, `avg_temp`, `max_co2` |
| `daily_summary` | Aggregated daily rollups used for charting | `id` (PK), `device_id`, `date`, `avg_risk_score` |
| `mould_assessments` | Deep risk computation results for an interval | `id` (PK), `device_id`, `total_score`, `humidity_score`, `duration_score` |
| `notifications` | System alerts assigned to devices and admins | `id` (PK), `device_id`, `severity`, `title`, `message`, `is_read` |
| `home_rankings` | Gamified leaderboard entries | `id` (PK), `device_id`, `period_type`, `rank`, `air_quality_score` |

---


## 20. Background Scheduler & Automated Tasks

The FastAPI backend runs four scheduled background jobs via APScheduler:

| Job                    | Frequency    | What It Does                                                                                           |
| ---------------------- | ------------ | ------------------------------------------------------------------------------------------------------ |
| **Hourly Aggregation** | Every hour   | Computes average, min, max for all sensor values per device per hour. Stores in `hourly_summary` table |
| **Daily Aggregation**  | Once per day | Computes daily averages, extremes, and reading counts. Stores in `daily_summary` table                 |
| **Mould Assessment**   | Once per day | Runs the full 5-component risk assessment for every active device using the last 24 hours of data      |
| **Rankings**           | Once per day | Computes and stores daily leaderboard rankings for all active devices                                  |

### Data Tables

| Table                  | Content                                               | Granularity                     |
| ---------------------- | ----------------------------------------------------- | ------------------------------- |
| `readings_{device_id}` | Raw sensor readings                                   | Per-reading (~10 sec intervals) |
| `hourly_summary`       | Hourly averages and extremes                          | 1 row per device per hour       |
| `daily_summary`        | Daily averages, extremes, mould risk score            | 1 row per device per day        |
| `mould_assessments`    | Full risk assessment results with component breakdown | 1 row per device per assessment |
| `home_rankings`        | Leaderboard scores and positions                      | 1 row per device per period     |
| `notifications`        | All alert and notification history                    | 1 row per notification          |
| `homes`                | Device registry                                       | 1 row per device                |

---

---


## 21. Security & Privacy Considerations

Given the nature of residential monitoring, the platform enforces strict data isolation and secure transmission standards:

*   **Isolated Telemetry Tables**: As detailed in the auto-saving architecture, every home's sensor data is written to a distinct SQL table (e.g. `readings_homeA`). This heavily restricts collateral data exposure; queries strictly interact with isolated tables minimizing the risk of cross-polluting tenant environments.
*   **Encrypted Transmission (HTTPS/WSS)**: In production environments, it is mandated that the traffic connects via Cloudflare Tunnels (e.g. `https://talk2futurebuildings.systems`). This ensures end-to-end TLS 1.3 encryption for both REST endpoints and MQTT WebSockets over port 443. The native Android application enforces cleartext traffic rejection.
*   **Database Credentials**: The Docker-orchestrated MariaDB database abstracts credentials completely using robust `.env` tokenization. The system never hardcodes SQL passwords within the application builds.
*   **No PII Storage Outside Registry**: The system purposefully minimizes Personally Identifiable Information (PII). It only holds an `owner_email` and approximate `latitude/longitude` purely for notification delivery and admin map plotting. Hardware telemetry remains anonymous via `device_id` tagging.

---


## 22. API Reference

### Devices (Homes)

| Method | Endpoint                 | Description                                      |
| ------ | ------------------------ | ------------------------------------------------ |
| GET    | `/api/homes/`            | List all registered devices                      |
| POST   | `/api/homes/`            | Register a new device                            |
| GET    | `/api/homes/{device_id}` | Get details of a specific device                 |
| PUT    | `/api/homes/{device_id}` | Update device details (rename, move, change GPS) |
| DELETE | `/api/homes/{device_id}` | Delete a device and all its data                 |

### Readings

| Method | Endpoint                           | Description                                       |
| ------ | ---------------------------------- | ------------------------------------------------- |
| POST   | `/api/readings/`                   | Submit a single sensor reading                    |
| POST   | `/api/readings/bulk`               | Submit up to 10,000 readings at once              |
| GET    | `/api/readings/{device_id}`        | Query raw readings (with start/end/limit filters) |
| GET    | `/api/readings/{device_id}/hourly` | Get hourly summaries                              |
| GET    | `/api/readings/{device_id}/daily`  | Get daily summaries                               |

### Analysis

| Method | Endpoint                                  | Description                             |
| ------ | ----------------------------------------- | --------------------------------------- |
| POST   | `/api/analysis/{device_id}/mould-risk`    | Trigger on-demand mould risk assessment |
| GET    | `/api/analysis/{device_id}/mould-history` | Get historical mould assessments        |

### Owner/Admin

| Method | Endpoint                          | Description                                           |
| ------ | --------------------------------- | ----------------------------------------------------- |
| GET    | `/api/owner/dashboard`            | Fleet KPIs (total, active, online, risk distribution) |
| GET    | `/api/owner/devices`              | Filtered/sorted/paginated device list with risk       |
| GET    | `/api/owner/map-data`             | GPS markers for the map view                          |
| GET    | `/api/owner/report`               | Generate JSON reports (single or all devices)         |
| PATCH  | `/api/owner/devices/{id}/toggle`  | Toggle device active/inactive                         |
| GET    | `/api/owner/alerts`               | All alerts (filterable, sorted by date)               |
| POST   | `/api/owner/notifications/manual` | Send custom notifications                             |
| GET    | `/api/owner/advanced-analytics`   | Statistical analysis, anomaly detection, correlations |

### Notifications & Rankings

| Method | Endpoint                           | Description                            |
| ------ | ---------------------------------- | -------------------------------------- |
| GET    | `/api/notifications/{device_id}`   | Get notifications for a device         |
| PATCH  | `/api/notifications/{id}/read`     | Mark a notification as read            |
| GET    | `/api/rankings/{period_type}`      | Get leaderboard (DAILY/WEEKLY/MONTHLY) |
| GET    | `/api/rankings/device/{device_id}` | Get a device's rank + full leaderboard |

---

---


## 23. Troubleshooting

### Common Issues

| Symptom                                    | Cause                                         | Fix                                                                                                             |
| ------------------------------------------ | --------------------------------------------- | --------------------------------------------------------------------------------------------------------------- |
| FastAPI shows "Error - Exited immediately" | Missing Python packages                       | Re-run post_install or manually install: `runtime\python\python.exe -m pip install -r backend\requirements.txt` |
| Admin/User Portal shows blank page         | Backend not running on port 8000              | Start FastAPI first, wait 10 seconds, then reload the portal tab                                                |
| "No module named uvicorn"                  | pip packages not installed in embedded Python | Run: `runtime\python\python.exe -m pip install uvicorn fastapi`                                                 |
| MariaDB won't start                        | Port 3307 already in use                      | Close other MySQL/MariaDB instances or change port in `.env`                                                    |
| Sensor data not appearing                  | Device not registered                         | Register the device via `POST /api/homes/` before sending data                                                  |
| "Device not registered" error              | device_id mismatch                            | Ensure the device_id in sensor payload exactly matches the registered device_id (lowercase hex)                 |
| Portals load but show no data              | No sensor data in database                    | Send test data with `send_live_data_all_devices.py`                                                             |
| High risk score unexpectedly               | Sustained bad conditions                      | Check the risk breakdown - which component(s) scored highest? Address the dominant factor first                 |

### Checking Service Health

1. **Services tab**: All 5 services should show green "Running"
2. **Logs tab**: Check each service's log output for errors
3. **Direct URL test**: Open `http://localhost:8000/docs` in a browser for the FastAPI Swagger UI
4. **Database check**: Use `runtime\mariadb\bin\mariadb.exe -u iaa_app -pchangeme_app_2026 --port=3307 iaa_sensor_db` to query the database directly

---

---


## 24. End-to-End Connectivity Architecture

This section explains how all three applications connect together, covering every possible deployment topology.

### 23.1 Complete System Diagram

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        INTERNET / CLOUD                                │
│                                                                         │
│   ┌─────────────────────────────────────────────────────────────────┐   │
│   │          Cloudflare Tunnel (talk2futurebuildings.systems)       │   │
│   │    HTTPS:443 ──── maps to ──── localhost:3000 (Admin)           │   │
│   │    HTTPS:443 ──── maps to ──── localhost:3001 (User)            │   │
│   │    HTTPS:443/api ── maps to ── localhost:8000 (FastAPI)         │   │
│   └──────────────────────────────┬──────────────────────────────────┘   │
│                                  │                                      │
└──────────────────────────────────│──────────────────────────────────────┘
                                   │
                    ┌──────────────v──────────────┐
                    │    ADMIN'S WINDOWS SERVER    │
                    │    (IAA Server Manager)      │
                    │                              │
                    │  ┌────────┐  ┌────────────┐  │
                    │  │MariaDB │  │ Mosquitto   │  │
                    │  │ :3307  │  │ :1883/:9001 │  │
                    │  └────────┘  └────────────┘  │
                    │  ┌────────┐  ┌────────────┐  │
                    │  │FastAPI │  │Admin Portal │  │
                    │  │ :8000  │  │ :3000       │  │
                    │  └────────┘  └────────────┘  │
                    │  ┌────────────┐               │
                    │  │User Portal │               │
                    │  │ :3001      │               │
                    │  └────────────┘               │
                    └──────┬────────┬───────────────┘
                           │        │
               ┌───────────┘        └───────────┐
               │ LAN / WiFi                     │ LAN / WiFi
               v                                v
┌──────────────────────────┐   ┌──────────────────────────┐
│  RASPBERRY PI SENSORS    │   │  END-USER DEVICES        │
│  (Homes / Buildings)     │   │                          │
│                          │   │  ┌──────────────────┐    │
│  ┌─────────────────────┐ │   │  │  Android Phone   │    │
│  │ Sensor Hardware     │ │   │  │  (IAA Android    │    │
│  │ (SDS011, SCD41,     │ │   │  │   App v3.0)      │    │
│  │  DHT22)             │ │   │  └──────────────────┘    │
│  │         │           │ │   │                          │
│  │         v           │ │   │  ┌──────────────────┐    │
│  │ Pi_PM_CO2_data.py   │ │   │  │  Raspberry Pi    │    │
│  │         │           │ │   │  │  with Display     │    │
│  │   HTTP POST :443    │ │   │  │  (IAA RPI App    │    │
│  │   or MQTT :1883     │ │   │  │   v3.0)           │    │
│  └─────────────────────┘ │   │  └──────────────────┘    │
│                          │   │                          │
│  (Optional: IAA RPI App  │   │  ┌──────────────────┐    │
│   for local display)     │   │  │  Any Browser      │    │
└──────────────────────────┘   │  │  (laptop, tablet) │    │
                               │  └──────────────────┘    │
                               └──────────────────────────┘
```

### 23.2 Connection Methods by App

| App                            | Connects To         | Protocol   | Default Address                | Port                                     |
| ------------------------------ | ------------------- | ---------- | ------------------------------ | ---------------------------------------- |
| **Windows Server Manager**     | N/A (is the server) | —          | `localhost`                    | All ports (3307, 1883, 8000, 3000, 3001) |
| **Android App**                | User Portal         | HTTPS/HTTP | `talk2futurebuildings.systems` | 443 (production) / 3001 (local)          |
| **Raspberry Pi App**           | User Portal         | HTTPS/HTTP | `talk2futurebuildings.systems` | 443 (production) / 3001 (local)          |
| **Raspberry Pi Sensor Script** | FastAPI Backend     | HTTPS/HTTP | `talk2futurebuildings.systems` | 443 (production) / 8000 (local)          |
| **Web Browser (Admin)**        | Admin Portal        | HTTP       | `localhost`                    | 3000                                     |
| **Web Browser (User)**         | User Portal         | HTTP       | `localhost`                    | 3001                                     |

### 23.3 Deployment Topologies

#### Topology A: Cloud Production (Recommended)

The Windows Server Manager runs on a machine with a Cloudflare tunnel configured:

```
Sensor Pis ──HTTPS:443──> talk2futurebuildings.systems ──> localhost:8000 (FastAPI)
Android App ──HTTPS:443──> talk2futurebuildings.systems ──> localhost:3001 (User Portal)
RPI App ──HTTPS:443──> talk2futurebuildings.systems ──> localhost:3001 (User Portal)
Admin ──HTTP:3000──> localhost:3000 (Admin Portal, embedded in Windows app)
```

**Advantages**: Works from anywhere with internet. SSL/HTTPS encryption. No port forwarding needed.
**Setup**: Configure Cloudflare Tunnel on the Windows server to expose ports 3000, 3001, and 8000.

#### Topology B: Local Network Only

All devices are on the same LAN (WiFi or wired):

```
Sensor Pis ──HTTP:8000──> 192.168.1.100:8000 (FastAPI)
Android App ──HTTP:3001──> 192.168.1.100:3001 (User Portal)
RPI App ──HTTP:3001──> 192.168.1.100:3001 (User Portal)
Admin ──HTTP:3000──> localhost:3000 (Admin Portal)
```

**Advantages**: No internet required. Lower latency. Simpler setup.
**Setup**: Configure the apps with the server machine's LAN IP address (e.g., `http://192.168.1.100`).
**Important**: Ensure Windows Firewall allows inbound connections on ports 3001 and 8000.

#### Topology C: Hybrid (Admin Local + Users Remote)

Admin uses the Windows app directly; end-users connect via tunnel:

```
Admin ──localhost──> Admin Portal (embedded in Windows app)
Sensor Pis ──HTTPS:443──> talk2futurebuildings.systems ──> localhost:8000
Android/RPI Apps ──HTTPS:443──> talk2futurebuildings.systems ──> localhost:3001
```

**Advantages**: Admin has the fastest possible access; users work from anywhere.

### 23.4 Data Flow: Sensor Reading to User Alert

This is the complete journey of a single sensor reading through the system:

```
Step 1: SENSOR HARDWARE
│  SDS011 measures PM2.5 = 28 ug/m3 (above WHO guideline of 25)
│  SCD41 measures CO2 = 820 ppm, Temperature = 19.2°C, Humidity = 68%
│
Step 2: SENSOR SCRIPT (Pi_PM_CO2_data.py)
│  Packages into JSON:
│  {"device_id": "00000000db5b17e9", "pm25": 28.0, "co2": 820, ...}
│  Sends HTTP POST to https://talk2futurebuildings.systems/api/readings/
│
Step 3: FASTAPI BACKEND (Port 8000)
│  a) Validates the payload against the ReadingCreate schema
│  b) Looks up device_id in the homes table
│  c) Inserts reading into readings_00000000db5b17e9 table
│  d) Runs threshold checks:
│     - PM2.5 = 28 > 25 threshold → CREATE PM_ALERT notification
│     - Humidity = 68% < 75% → no humidity alert
│     - CO2 = 820 < 1500 → no CO2 alert
│     - Temperature = 19.2 > 16 → no temperature alert
│  e) Inserts PM_ALERT notification into notifications table
│
Step 4: ADMIN PORTAL (Port 3000)
│  Admin's Dashboard refreshes:
│  - Unread Alerts count increases by 1
│  - Device shows as "Online" with latest reading
│  Admin navigates to Alerts page and sees:
│  - [PM_ALERT] [ALERT] "PM2.5 = 28.0 exceeded threshold (25)"
│
Step 5: USER APP (Android or RPI)
│  User checks their Alerts tab:
│  - Sees the PM_ALERT notification with severity badge
│  User checks Home tab:
│  - PM2.5 card shows 28.0 in orange/red
│  - Mould risk gauge may have updated
│
Step 6: BACKGROUND SCHEDULER (runs hourly/daily)
│  a) Hourly aggregation: averages last hour's readings
│  b) Daily aggregation: computes daily statistics
│  c) Mould assessment: calculates 5-component risk score
│  d) Rankings: updates leaderboard positions
│
Step 7: ADMIN REVIEWS ANALYTICS
│  Admin checks Analytics page:
│  - Sees PM2.5 anomaly count increased
│  - Receives automated recommendation about PM
│  Admin sends manual notification to the user:
│  "PM2.5 levels are elevated. Check for cooking exhaust or consider HEPA filter."
│
Step 8: USER RECEIVES ADMIN NOTIFICATION
│  User's Android/RPI app Alerts tab shows:
│  - [INFO] [WARNING] "PM2.5 levels are elevated. Check for..."
```

---

---


## 25. Admin-to-End-User Workflow Guide

This section provides a complete workflow for administrators deploying the IAA system from scratch and onboarding end-users.

### 24.1 Phase 1: Server Setup

```
┌──────────────────────────────────────────────────────────────┐
│  PHASE 1: SERVER SETUP  (Admin only, one-time)               │
│                                                              │
│  1. Install IAA-v3.1.0.exe on Windows server                │
│  2. Launch IAA Server Manager                                │
│  3. Verify all 5 services are green (Running)                │
│  4. Open Admin Portal tab                                    │
│  5. Verify Dashboard loads with zero devices                 │
│  6. (Optional) Configure Cloudflare Tunnel for remote access │
└──────────────────────────────────────────────────────────────┘
```

### 24.2 Phase 2: Sensor Deployment

```
┌──────────────────────────────────────────────────────────────┐
│  PHASE 2: SENSOR DEPLOYMENT  (Admin, per sensor)             │
│                                                              │
│  For each Raspberry Pi sensor unit:                          │
│                                                              │
│  1. Flash Raspberry Pi OS to SD card                         │
│  2. Connect sensor hardware (SDS011, SCD41, DHT22)           │
│  3. Install sensor data collection script                    │
│  4. Note the device_id (16-char hex serial number)           │
│  5. Register device via API or Admin Portal:                 │
│     POST /api/homes/ {device_id, home_name, email, GPS}      │
│  6. Start the sensor script:                                 │
│     python Pi_PM_CO2_data.py                                 │
│  7. Verify data appears in Admin Portal > Devices            │
│  8. Deploy sensor to the target home/room                    │
└──────────────────────────────────────────────────────────────┘
```

### 24.3 Phase 3: End-User Onboarding

```
┌──────────────────────────────────────────────────────────────┐
│  PHASE 3: END-USER ONBOARDING  (Admin + User)                │
│                                                              │
│  A) FOR ANDROID USERS:                                       │
│     1. Admin builds APK in Android Studio (Section 21.2)     │
│     2. Admin shares APK with user (email/link/USB)           │
│     3. User installs APK on their phone                      │
│     4. User opens app → connects to server                   │
│     5. User goes to Register tab → enters Device ID          │
│     6. User sees their sensor data on Home tab               │
│                                                              │
│  B) FOR RASPBERRY PI DISPLAY USERS:                          │
│     1. Admin copies RPI App folder to the Pi                 │
│     2. Admin or user runs install.sh (Section 22.2)          │
│     3. User launches from desktop menu or terminal           │
│     4. User configures server URL if not using default       │
│     5. User sees their sensor data via the web interface     │
│                                                              │
│  C) FOR WEB BROWSER USERS:                                   │
│     1. Admin shares the User Portal URL:                     │
│        https://www.talk2futurebuildings.systems              │
│        or http://<server-ip>:3001 (local network)            │
│     2. User opens URL in any modern browser                  │
│     3. User registers/connects their device                  │
│     4. User bookmarks the page for future access             │
└──────────────────────────────────────────────────────────────┘
```

### 24.4 Phase 4: Daily Operations

#### Admin Daily Routine

| Time      | Action                                                 | Where                          |
| --------- | ------------------------------------------------------ | ------------------------------ |
| Morning   | Check Dashboard KPIs (online count, risk distribution) | Admin Portal > Dashboard       |
| Morning   | Review unread alerts, prioritize CRITICAL              | Admin Portal > Alerts          |
| Morning   | Check Analytics for overnight anomalies                | Admin Portal > Analytics       |
| As needed | Send manual notifications to affected users            | Admin Portal > Alerts > Manual |
| Weekly    | Generate 7-day reports for property records            | Admin Portal > Reports         |
| Weekly    | Review Rankings to track improvements                  | Admin Portal > Rankings        |
| Monthly   | Generate 30-day reports for compliance                 | Admin Portal > Reports         |
| Monthly   | Review trend slopes in Analytics (seasonal effects)    | Admin Portal > Analytics       |

#### What End Users See

| Admin Action                    | What User Sees in Their App                                   |
| ------------------------------- | ------------------------------------------------------------- |
| Admin registers their device    | Device becomes available; user can connect via Register tab   |
| Sensor sends data               | Home tab updates with live readings; Data tab charts extend   |
| Threshold breached (automated)  | New alert appears in Alerts tab with severity badge           |
| Mould assessment runs (daily)   | Risk tab gauge updates; new entry in assessment history       |
| Rankings computed (daily)       | Ranking tab position updates; component scores refresh        |
| Admin sends manual notification | New alert appears in Alerts tab immediately                   |
| Admin toggles device inactive   | User's app stops receiving new data (existing data preserved) |
| Admin renames device            | Home name updates across all views                            |

### 24.5 Updating End-User Apps

When you release a new version of the Android or Raspberry Pi app:

#### Android App Update

1. Make code changes in `User Apps/Android/IAAUserApp/`
2. Update version numbers in `build.gradle.kts`
3. Build new APK (Section 21.2)
4. Distribute updated APK to users
5. Users install over the existing app (data is preserved)

#### Raspberry Pi App Update

1. Make code changes in `User Apps/RPI App/src/main.py`
2. Transfer updated files to each Pi (via SSH/SCP, USB, or git pull)
3. Re-run `install.sh` to update dependencies if `requirements.txt` changed
4. Restart the app

#### Windows Server Update

1. Build new installer with updated `launcher.exe` and `post_install.exe`
2. Run the new `IAA-v3.x.x.exe` installer over the existing installation
3. The installer preserves database data (`data\mysql\`) during upgrade
4. Restart the IAA Server Manager

### 24.6 Troubleshooting User Connection Issues

| User Reports                     | Admin Checks                                                                | Resolution                                                                                             |
| -------------------------------- | --------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------ |
| "App shows Connection Failed"    | Is the Windows Server running? Are all services green?                      | Start the services; verify tunnel is active                                                            |
| "Data is not updating"           | Is the sensor Pi online? Check Admin Portal > Devices for last_seen         | SSH into sensor Pi; restart sensor script                                                              |
| "No alerts appearing"            | Are threshold checks configured? Check Admin Portal > Alerts for the device | Verify sensor is sending data above thresholds; check notification rate limiting (1 per hour per type) |
| "Ranking shows N/A"              | Has the daily ranking job run?                                              | Rankings compute once daily — wait for next cycle or trigger manually via API                          |
| "Risk assessment shows old data" | Has the daily assessment job run?                                           | Assessments run daily — trigger on-demand via Risk tab > Run Assessment                                |
| "Can't register device"          | Is the device_id correct? Is it already registered?                         | Check Admin Portal > Devices; provide correct device_id to user                                        |
| "GPS not working on Android"     | Has user granted location permission?                                       | Guide user through Settings > App Permissions > Location                                               |
| "App crashes on Pi"              | Is PySide6 installed correctly? Check Qt WebEngine availability             | Re-run `install.sh`; ensure Raspberry Pi OS is Bookworm or newer                                       |

---

_IAA Indoor Air Quality Monitoring System v3.1.0_
_Developed by Mr. Suhas Devmane, COMSC, Cardiff University, UK_
_March 2026_

---

---


## 26. Deployment Checklist

### Before First Deployment

- [ ] Install IAA-v3.1.0.exe on the target Windows machine
- [ ] Verify all 5 services start and show "Running"
- [ ] Register all Raspberry Pi devices via the API
- [ ] Configure GPS coordinates for the map view
- [ ] Send test data from at least one device
- [ ] Verify data appears in Admin Portal > Devices
- [ ] Trigger a manual mould assessment via the API
- [ ] Review the generated alerts
- [ ] Configure external tunnel (if using talk2futurebuildings.systems)
- [ ] Set up Windows Task Scheduler to auto-start IAA Server Manager on boot

### Ongoing Maintenance

- [ ] Check Dashboard KPIs daily
- [ ] Review and acknowledge alerts
- [ ] Investigate any devices showing CRITICAL risk
- [ ] Generate weekly 7-day reports
- [ ] Verify all sensors remain online
- [ ] Back up the `data\mysql\` directory periodically

### Port Reference

| Port | Service         | Protocol |
| ---- | --------------- | -------- |
| 1883 | MQTT Broker     | TCP      |
| 3000 | Admin Portal    | HTTP     |
| 3001 | User Portal     | HTTP     |
| 3307 | MariaDB         | TCP      |
| 8000 | FastAPI Backend | HTTP     |
| 9001 | MQTT WebSocket  | TCP      |

---

---


## 27. Future Implementation & Production Transition Note

**Important Disclaimer:** This current iteration of the IAA Server Manager and its associated applications is an **experimental project** designed for demonstration and proof-of-concept purposes.

The current server setup utilizes the domain `https://www.talk2futurebuildings.systems/`. This is a **temporary and experimental domain** configured specifically to mimic a local production server and allow remote access to sensor data via a Cloudflare Tunnel.

### Moving to a Production Environment

To deploy this system reliably in a real-world, commercial environment, the following migration steps must be taken:

1. **Dedicated Cloud Server**: Move the backend infrastructure (Docker containers, MariaDB, Mosquitto, FastAPI) from the local testing/Windows environment to a robust cloud hosting provider (e.g., AWS EC2, DigitalOcean, Microsoft Azure, or Google Cloud).
2. **Production Domain Names**: Purchase and configure actual production domain names for the API (e.g., `api.iaa-monitoring.com`) and frontends (e.g., `admin.iaa-monitoring.com`, `user.iaa-monitoring.com`). Update all Android and Raspberry Pi App configurations to point to these new endpoints instead of the temporary `talk2futurebuildings` URL.
3. **SSL/TLS Certificates**: Replace Cloudflare Tunnel's automated SSL with standard production SSL certificates (e.g., via Let's Encrypt or a commercial CA) attached directly to the cloud provider's load balancers or NGINX reverse proxies.
4. **Database Migration & Backups**: Ensure proper production-grade daily backups, replication, and security hardening for the database instance, separating it from the local testing environment.
5. **Authentication & Port Security**: Apply strict firewall rules (UFW/iptables) on the target cloud server, restricting MQTT (1883) and Database (3307) ports to required traffic only, and migrating away from the default demonstration credentials.

---
