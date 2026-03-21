"""
IAA Server Manager - Post-Installation Script
===============================================
Runs once after Inno Setup installation (with admin privileges).
  0. Downloads & sets up embedded Python 3.10 + pip + backend packages
  1. Initializes MariaDB data directory if empty
  2. Creates the database, user, and imports the schema
  3. Adds Windows Firewall rules for the required ports

This is compiled to post_install.exe via PyInstaller (console mode).

Developed By - Mr. Suhas Devmane, COMSC, Cardiff University, UK
"""

import os
import subprocess
import sys
import time
import zipfile
from pathlib import Path


def get_app_dir() -> Path:
    """Get the application install directory."""
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


APP_DIR = get_app_dir()
RUNTIME = APP_DIR / "runtime"
DATA = APP_DIR / "data"
LOGS = APP_DIR / "logs"

MARIADB_BIN = RUNTIME / "mariadb" / "bin"
MARIADB_DATA = DATA / "mysql"
SCHEMA_SQL = APP_DIR / "mysql" / "init" / "01-schema.sql"

# Database credentials (must match .env)
DB_ROOT_PASS = "changeme_root_2026"
DB_NAME = "iaa_sensor_db"
DB_USER = "iaa_app"
DB_USER_PASS = "changeme_app_2026"


def log(msg: str):
    print(f"  [IAA Setup] {msg}")


def run_cmd(cmd: list, timeout: int = 60, **kwargs) -> subprocess.CompletedProcess:
    """Run a command and return result."""
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout,
        creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        **kwargs,
    )


# ---------------------------------------------------------------
#  Step 0: Download & Setup Embedded Python
# ---------------------------------------------------------------
PYTHON_ZIP_URL = "https://www.python.org/ftp/python/3.10.11/python-3.10.11-embed-amd64.zip"
GET_PIP_URL = "https://bootstrap.pypa.io/get-pip.py"
PYTHON_DIR = RUNTIME / "python"


def _download_file(url: str, dest: Path, description: str = "") -> bool:
    """Download a file using PowerShell (works in frozen PyInstaller exe)."""
    log(f"Downloading {description or url}...")
    try:
        result = run_cmd([
            "powershell", "-NoProfile", "-Command",
            "[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; "
            f"Invoke-WebRequest -Uri '{url}' -OutFile '{dest}' -UseBasicParsing"
        ], timeout=180)
        if result.returncode != 0:
            err = result.stderr[:300] if result.stderr else "unknown"
            log(f"ERROR: Download failed: {err}")
            return False
        return dest.exists()
    except Exception as e:
        log(f"ERROR: Download exception: {e}")
        return False


def setup_embedded_python():
    """Download embeddable Python, install pip, and install backend requirements."""
    python_exe = PYTHON_DIR / "python.exe"

    if python_exe.exists():
        log("Embedded Python already present. Checking packages...")
        _install_backend_packages(python_exe)
        return True

    PYTHON_DIR.mkdir(parents=True, exist_ok=True)

    # Download embeddable Python zip via PowerShell
    zip_dest = PYTHON_DIR / "python-embed.zip"
    if not _download_file(PYTHON_ZIP_URL, zip_dest, "Python 3.10 embeddable (~8 MB)"):
        return False

    try:
        with zipfile.ZipFile(str(zip_dest), 'r') as zf:
            zf.extractall(PYTHON_DIR)
        zip_dest.unlink(missing_ok=True)
        log("Python 3.10 extracted successfully.")
    except Exception as e:
        log(f"ERROR: Failed to extract Python zip: {e}")
        return False

    if not python_exe.exists():
        log("ERROR: python.exe not found after extraction.")
        return False

    # Enable pip: uncomment 'import site' in python310._pth
    pth_file = PYTHON_DIR / "python310._pth"
    if pth_file.exists():
        content = pth_file.read_text(encoding='utf-8')
        content = content.replace('#import site', 'import site')
        if 'site-packages' not in content:
            content += '\nLib\\site-packages\n'
        pth_file.write_text(content, encoding='utf-8')
        log("Enabled site-packages in python310._pth")

    # Download and run get-pip.py via PowerShell
    pip_script = PYTHON_DIR / "get-pip.py"
    if not _download_file(GET_PIP_URL, pip_script, "pip installer"):
        return False

    log("Installing pip...")
    result = run_cmd([str(python_exe), str(pip_script), "--no-warn-script-location"], timeout=180)
    if result.returncode != 0:
        log(f"WARNING: get-pip returned code {result.returncode}")
        if result.stderr:
            log(f"  {result.stderr[:300]}")
    else:
        log("pip installed successfully.")
    pip_script.unlink(missing_ok=True)

    # Install backend requirements
    _install_backend_packages(python_exe)
    return True


def _install_backend_packages(python_exe: Path):
    """Install backend Python packages using embedded pip."""
    req_file = APP_DIR / "backend" / "requirements.txt"
    if not req_file.exists():
        log(f"WARNING: {req_file} not found. Skipping pip install.")
        return

    log("Installing backend Python packages (fastapi, uvicorn, sqlalchemy, etc.)...")
    log("This may take 1-2 minutes on first install...")
    result = run_cmd([
        str(python_exe), "-m", "pip", "install",
        "-r", str(req_file),
        "--no-warn-script-location",
        "--quiet",
    ], timeout=300)

    if result.returncode != 0:
        log(f"WARNING: pip install returned code {result.returncode}")
        if result.stderr:
            log(f"  {result.stderr[:500]}")
    else:
        log("All backend packages installed successfully.")


# ---------------------------------------------------------------
#  Step 1: Initialize MariaDB Data Directory
# ---------------------------------------------------------------
def init_mariadb():
    """Initialize the MariaDB data directory if it's empty."""
    install_db = MARIADB_BIN / "mariadb-install-db.exe"
    mysql_dir = MARIADB_DATA / "mysql"

    if mysql_dir.exists():
        log("MariaDB data directory already initialized. Skipping.")
        return True

    if not install_db.exists():
        # Try mysql_install_db as fallback
        install_db = MARIADB_BIN / "mysql_install_db.exe"
        if not install_db.exists():
            log("ERROR: mariadb-install-db.exe not found. Skipping DB init.")
            return False

    log("Initializing MariaDB data directory...")
    MARIADB_DATA.mkdir(parents=True, exist_ok=True)

    result = run_cmd([
        str(install_db),
        f"--datadir={MARIADB_DATA}",
        f"--password={DB_ROOT_PASS}",
    ], timeout=120)

    if result.returncode != 0:
        log(f"WARNING: mariadb-install-db returned code {result.returncode}")
        if result.stderr:
            log(f"  stderr: {result.stderr[:500]}")
        return False

    log("MariaDB data directory initialized successfully.")
    return True


# ---------------------------------------------------------------
#  Step 2: Create Database and Import Schema
# ---------------------------------------------------------------
def setup_database():
    """Start MariaDB temporarily, create DB + user, import schema."""
    mariadbd = MARIADB_BIN / "mariadbd.exe"
    mariadb_client = MARIADB_BIN / "mariadb.exe"

    # Fall back to mysql.exe if mariadb.exe client not found
    if not mariadb_client.exists():
        mariadb_client = MARIADB_BIN / "mysql.exe"

    if not mariadbd.exists():
        log("ERROR: mariadbd.exe not found. Cannot setup database.")
        return False

    if not mariadb_client.exists():
        log("ERROR: mariadb client not found. Cannot setup database.")
        return False

    log("Starting MariaDB for initial setup...")

    # Start MariaDB in background
    server_proc = subprocess.Popen(
        [str(mariadbd), f"--datadir={MARIADB_DATA}", "--port=3307", "--console"],
        cwd=str(MARIADB_BIN.parent),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
        text=True,
        creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
    )

    # Wait for MariaDB to be ready
    log("Waiting for MariaDB to start...")
    admin_exe = str(MARIADB_BIN / "mariadb-admin.exe") \
        if (MARIADB_BIN / "mariadb-admin.exe").exists() \
        else str(MARIADB_BIN / "mysqladmin.exe")

    for i in range(30):
        time.sleep(1)
        ping = run_cmd([
            admin_exe,
            "-u", "root",
            f"-p{DB_ROOT_PASS}",
            "--port=3307",
            "ping",
        ], timeout=5)
        if ping.returncode == 0:
            log(f"MariaDB ready after {i+1}s.")
            break
    else:
        log("WARNING: MariaDB did not respond to ping within 30s. Attempting setup anyway...")

    # Create database and user
    setup_sql = (
        f"CREATE DATABASE IF NOT EXISTS `{DB_NAME}`; "
        f"CREATE USER IF NOT EXISTS '{DB_USER}'@'localhost' IDENTIFIED BY '{DB_USER_PASS}'; "
        f"GRANT ALL PRIVILEGES ON `{DB_NAME}`.* TO '{DB_USER}'@'localhost'; "
        f"FLUSH PRIVILEGES;"
    )
    log("Creating database and user...")
    result = run_cmd([
        str(mariadb_client),
        "-u", "root",
        f"-p{DB_ROOT_PASS}",
        "--port=3307",
        "-e", setup_sql,
    ], timeout=30)

    if result.returncode != 0:
        log(f"WARNING: Database/user creation returned code {result.returncode}")
        if result.stderr:
            log(f"  stderr: {result.stderr[:500]}")

    # Import schema
    if SCHEMA_SQL.exists():
        log(f"Importing schema from {SCHEMA_SQL.name}...")
        with open(SCHEMA_SQL, "r", encoding="utf-8") as f:
            schema_content = f.read()

        result = run_cmd([
            str(mariadb_client),
            "-u", "root",
            f"-p{DB_ROOT_PASS}",
            "--port=3307",
            DB_NAME,
            "-e", schema_content,
        ], timeout=60)

        if result.returncode == 0:
            log("Schema imported successfully.")
        else:
            log(f"WARNING: Schema import returned code {result.returncode}")
            if result.stderr:
                log(f"  stderr: {result.stderr[:500]}")
    else:
        log(f"WARNING: Schema file not found at {SCHEMA_SQL}")

    # Stop MariaDB
    log("Stopping temporary MariaDB instance...")
    try:
        run_cmd([
            admin_exe,
            "-u", "root",
            f"-p{DB_ROOT_PASS}",
            "--port=3307",
            "shutdown",
        ], timeout=30)
    except Exception:
        pass

    try:
        server_proc.wait(timeout=15)
    except subprocess.TimeoutExpired:
        server_proc.kill()

    log("Database setup complete.")
    return True


# ---------------------------------------------------------------
#  Step 3: Windows Firewall Rules
# ---------------------------------------------------------------
def add_firewall_rules():
    """Add Windows Firewall inbound rules for IAA services."""
    rules = [
        ("IAA - MQTT Broker (1883)", "1883", "TCP"),
        ("IAA - MQTT WebSocket (9001)", "9001", "TCP"),
        ("IAA - FastAPI Backend (8000)", "8000", "TCP"),
        ("IAA - User Dashboard (3001)", "3001", "TCP"),
        ("IAA - Owner Dashboard (3000)", "3000", "TCP"),
        ("IAA - MariaDB (3307)", "3307", "TCP"),
    ]

    for name, port, protocol in rules:
        # Check if rule already exists
        check = run_cmd([
            "netsh", "advfirewall", "firewall", "show", "rule",
            f"name={name}",
        ], timeout=10)

        if check.returncode == 0 and name in check.stdout:
            log(f"Firewall rule already exists: {name}")
            continue

        log(f"Adding firewall rule: {name} (port {port}/{protocol})")
        result = run_cmd([
            "netsh", "advfirewall", "firewall", "add", "rule",
            f"name={name}",
            "dir=in",
            "action=allow",
            f"protocol={protocol}",
            f"localport={port}",
            "profile=any",
        ], timeout=10)

        if result.returncode != 0:
            log(f"WARNING: Failed to add rule {name}: {result.stderr}")


def remove_firewall_rules():
    """Remove IAA firewall rules (called during uninstall)."""
    rule_names = [
        "IAA - MQTT Broker (1883)",
        "IAA - MQTT WebSocket (9001)",
        "IAA - FastAPI Backend (8000)",
        "IAA - User Dashboard (3001)",
        "IAA - Owner Dashboard (3000)",
        "IAA - MariaDB (3307)",
    ]

    for name in rule_names:
        run_cmd([
            "netsh", "advfirewall", "firewall", "delete", "rule",
            f"name={name}",
        ], timeout=10)
        log(f"Removed firewall rule: {name}")


# ---------------------------------------------------------------
#  Main
# ---------------------------------------------------------------
def main():
    print()
    print("  ===================================================")
    print("  IAA Server Manager - Post-Installation Setup")
    print("  ===================================================")
    print()

    # Parse arguments
    if len(sys.argv) > 1 and sys.argv[1] == "--uninstall":
        log("Running uninstall cleanup...")
        remove_firewall_rules()
        log("Uninstall cleanup complete.")
        return

    # Ensure directories exist
    MARIADB_DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "mosquitto").mkdir(parents=True, exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)

    # Step 0: Python runtime
    log("Step 0/3: Setting up embedded Python runtime...")
    setup_embedded_python()

    # Step 1: Init MariaDB
    log("Step 1/3: Initializing MariaDB...")
    init_mariadb()

    # Step 2: Setup database
    log("Step 2/3: Setting up database...")
    setup_database()

    # Step 3: Firewall
    log("Step 3/3: Configuring Windows Firewall...")
    add_firewall_rules()

    print()
    print("  ===================================================")
    print("  Post-installation setup complete!")
    print("  Python runtime, database, and firewall configured.")
    print()
    print("  Developed By - Mr. Suhas Devmane, COMSC, Cardiff University, UK")
    print("  ===================================================")
    print()

    # Keep window open briefly so user can see output
    time.sleep(5)


if __name__ == "__main__":
    main()
