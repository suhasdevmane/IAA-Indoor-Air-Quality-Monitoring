#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────
#  IAA Air Quality — Raspberry Pi Desktop App Installer
#  Version 3.0.0
# ─────────────────────────────────────────────────────────
set -euo pipefail

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$APP_DIR"

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  🌿  IAA Air Quality — Installer v3.0.0"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# Create virtual environment
echo ""
echo "▸ Creating Python virtual environment…"
python3 -m venv .venv
source .venv/bin/activate

echo "▸ Upgrading pip…"
pip install --upgrade pip

echo "▸ Installing dependencies…"
pip install -r requirements.txt

# Desktop entry
echo ""
echo "▸ Creating desktop launcher…"
mkdir -p "$HOME/.local/share/applications"

ICON_PATH="$APP_DIR/assets/logo.png"

cat > "$HOME/.local/share/applications/iaa-air-quality.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=IAA Air Quality
Comment=Indoor Air Quality Monitoring — Raspberry Pi App
Exec=$APP_DIR/.venv/bin/python $APP_DIR/src/main.py
Icon=$ICON_PATH
Terminal=false
Categories=Network;Monitor;Science;
Keywords=air;quality;sensor;monitoring;iaa;
StartupNotify=true
EOF

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  ✅  Installation complete!"
echo ""
echo "  Launch from:"
echo "    • App menu: IAA Air Quality"
echo "    • Terminal: cd $APP_DIR && .venv/bin/python src/main.py"
echo ""
echo "  Default server: https://www.talk2futurebuildings.systems"
echo "  Change via: Server Settings in the app menu bar"
echo ""
echo "  Developed By - Dr. Suhas Devmane, COMSC, Cardiff University, UK"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
