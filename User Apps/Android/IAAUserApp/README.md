# IAA Air Quality — Android App

Native Android application for the IAA Air Quality Monitoring platform. Loads the full web UI (registration, dashboard, charts, risk assessment, alerts, ranking, settings) in an enhanced WebView with native Android features.

## Default Server

**Production:** `https://www.talk2futurebuildings.systems` (port 443, standard HTTPS)
**Local dev:** `http://<server-ip>:3001` (the mobile-app Nginx container that proxies `/api/` to the backend)

Change anytime via the ⚙ Settings button.

## All Features (from the web app)

| Tab | What it does |
|-----|-------------|
| **Register** | New device registration (device ID, home name, email, GPS location) + connect existing device |
| **Home** | Live stats (Temperature, Humidity, CO₂, PM2.5), mould risk mini card, sensor trend chart (24h/1W/1M/1Y), last reading card |
| **Data** | 3 charts: Temp+Humidity, CO₂, Particulate Matter, with range picker (24h/7d/30d) |
| **Risk** | Mould & damp risk gauge, component scores, recommendations, assessment history, run new assessment |
| **Alerts** | Notifications with severity indicators (CRITICAL/ALERT/WARNING/INFO), unread badge |
| **Ranking** | Your position, component scores (Air Quality/Humidity/Ventilation/Temperature), full leaderboard |
| **Settings** | Edit device info, GPS location, server connection info, disconnect |

## Native Android Enhancements

- **Network detection** — Automatically uses WiFi or Mobile Data; shows connection type
- **Branded splash screen** — 1.8s branded loading screen with network status
- **Loading overlay** — Shows spinner while server page loads
- **Offline error page** — Retry + Edit Server + Open WiFi buttons when no connection
- **GPS permissions** — Handles runtime location permission for the registration GPS button
- **SSL certificate dialog** — Prompts user for self-signed certs during local dev
- **Pull-to-refresh** — Swipe down to reload
- **Double-back to exit** — First back navigates WebView history, second back exits
- **External links** — Opens non-app URLs in system browser

## Build in Android Studio

1. Open `User Apps/Android/IAAUserApp` in Android Studio
2. Wait for **Gradle sync** to complete (bottom progress bar)
3. **Build** → **Build Bundle(s) / APK(s)** → **Build APK(s)**
4. Click **"locate"** in the notification to find `app-debug.apk`
5. Transfer APK to phone and install, or run directly on emulator

## Permissions Required

| Permission | Why |
|-----------|-----|
| INTERNET | Connect to the IAA server |
| ACCESS_NETWORK_STATE | Detect WiFi vs Mobile Data vs offline |
| ACCESS_WIFI_STATE | Show WiFi connection details |
| ACCESS_FINE_LOCATION | GPS for device registration page |

## Requirements

- Android 8.0+ (API 26)
- Android Studio for building
- Kotlin 1.9.24 / Gradle 8.5.2
