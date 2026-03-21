# IAA Server Manager — Windows Desktop Application

Windows 64-bit desktop application that manages all IAA Indoor Air Quality server-side services without Docker.

**Version 3.0.0**
**Developed By - Mr. Suhas Devmane, COMSC, Cardiff University, UK**

## Architecture

Replaces the Docker stack with portable Windows services managed by a single PySide6 GUI:

| Service | Port | Source |
|---------|------|--------|
| MariaDB (Portable) | 3307 | `runtime/mariadb/` |
| Mosquitto MQTT | 1883, 9001 | `runtime/mosquitto/` |
| FastAPI Backend | 8000 | `../backend/app/` (editable) |
| User Dashboard | 3001 | `../mobile-app/static/` |
| Owner Dashboard | 3000 | `../owner-frontend/static/` |

## Quick Start

### 1. Run Setup
```cmd
setup.bat
```
This installs Python dependencies and guides you through downloading MariaDB and Mosquitto portables.

### 2. Launch
```cmd
start.bat
```
Or: `python launcher.py`

### 3. Use the Dashboard
- Click **▶ Start All** to launch all services
- Monitor status with green/red indicators
- View logs in the **Logs** tab
- Edit `.env` config in the **Configuration** tab

## Editing Backend Code

The FastAPI backend runs from `Server Side/backend/app/`. You can edit:
- `mould_analysis.py` — Risk analysis algorithms
- `scheduler.py` — Scheduled jobs (aggregation, rankings)
- `routers/*.py` — API endpoints

After editing, click **↻ Restart** on the backend service to apply changes.

## Requirements

- Windows 10/11 (64-bit)
- Python 3.9+
- MariaDB 10.11+ (portable ZIP)
- Mosquitto 2.x (Windows binary)

## Folder Structure

```
windows-app/
├── launcher.py           ← Main GUI application
├── service_manager.py    ← Process lifecycle manager
├── .env                  ← Configuration (localhost)
├── setup.bat             ← Initial setup
├── start.bat             ← Quick launcher
├── runtime/              ← Portable binaries
│   ├── mariadb/          ← MariaDB ZIP extract
│   └── mosquitto/        ← Mosquitto binary
├── data/
│   ├── mysql/            ← Database files
│   └── mosquitto/        ← MQTT persistence
└── logs/                 ← Service log files
```
