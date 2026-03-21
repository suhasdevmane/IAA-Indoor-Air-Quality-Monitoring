# IAA Air Quality — Raspberry Pi Desktop App

Python + PySide6 desktop application that wraps the IAA Air Quality web interface in a native window with additional Raspberry Pi-specific features.

**Version 3.0.0**
**Developed By - Dr. Suhas Devmane, COMSC, Cardiff University, UK**

## Features

- **WebView UI** — Renders the full IAA Air Quality web app (registration, dashboard, charts, risk, alerts, ranking, settings)
- **Configurable Server** — Separate URL + Port fields, default: `https://www.talk2futurebuildings.systems` (Port 443)
- **Connection Testing** — Test connection before saving, with live status indicator
- **Splash Screen** — Branded loading screen with IAA logo
- **Auto-Reconnect** — Retries connection every 30s on failure, with informative error page
- **Menu Bar** — File menu with Settings, Refresh, About, and Quit
- **App Logo** — Custom IAA branding on splash, header bar, and window icon

## Installation

```bash
cd "User Apps/RPI App"
chmod +x install.sh
./install.sh
```

This creates a Python virtual environment, installs dependencies, and adds a desktop launcher with the IAA icon.

## Manual Run

```bash
cd "User Apps/RPI App"
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python src/main.py
```

## Server Configuration

| Setting    | Default                                    | Description                     |
| ---------- | ------------------------------------------ | ------------------------------- |
| Server URL | `https://www.talk2futurebuildings.systems` | Base URL of the IAA platform    |
| Port       | `443`                                      | Port number (default for HTTPS) |
| Timeout    | `20s`                                      | HTTP connection timeout         |

Change via: **File → Server Settings** or press `Ctrl+,`

## Requirements

- Raspberry Pi OS (Bookworm or newer)
- Python 3.9+ (Python 3.13 supported)
- PySide6 6.8.2+
