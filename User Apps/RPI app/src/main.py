"""
IAA User App — Raspberry Pi Desktop Application
Professional WebView-based client for the IAA Air Quality Monitoring platform.

Version 3.0.0
Developed By - Dr. Suhas Devmane, COMSC, Cardiff University, UK
"""
import json
import os
import sys
import urllib.request
import urllib.error
from pathlib import Path

from PySide6.QtCore import Qt, QUrl, QTimer, QSize
from PySide6.QtGui import QAction, QIcon, QFont, QColor, QPalette, QKeySequence, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QSplashScreen,
    QStatusBar,
    QVBoxLayout,
    QWidget,
    QMenuBar,
    QMenu,
    QProgressBar,
    QGroupBox,
)
from PySide6.QtWebEngineWidgets import QWebEngineView

# ─── Version ──────────────────────────────────────────────
APP_VERSION = "3.0.0"
APP_NAME = "IAA Air Quality"
DEVELOPER = "Dr. Suhas Devmane, COMSC, Cardiff University, UK"
PROJECT_NAME = "IAA Project Mar2026"

# ─── Paths ────────────────────────────────────────────────
SCRIPT_DIR = Path(__file__).resolve().parent
ASSETS_DIR = SCRIPT_DIR.parent / "assets"
LOGO_PATH = ASSETS_DIR / "logo.png"

# ─── Config ───────────────────────────────────────────────
CONFIG_PATH = Path.home() / ".iaa_user_app_config.json"
DEFAULT_CONFIG = {
    "server_url": "https://www.talk2futurebuildings.systems",
    "server_port": 443,
    "request_timeout_seconds": 20,
}


def load_config() -> dict:
    if not CONFIG_PATH.exists():
        return DEFAULT_CONFIG.copy()
    try:
        cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        return {
            "server_url": cfg.get("server_url", DEFAULT_CONFIG["server_url"]),
            "server_port": int(cfg.get("server_port", DEFAULT_CONFIG["server_port"])),
            "request_timeout_seconds": int(
                cfg.get("request_timeout_seconds", DEFAULT_CONFIG["request_timeout_seconds"])
            ),
        }
    except Exception:
        return DEFAULT_CONFIG.copy()


def save_config(config: dict) -> None:
    CONFIG_PATH.write_text(json.dumps(config, indent=2), encoding="utf-8")


def build_full_url(server_url: str, port: int) -> str:
    """Build the full URL from base URL and port, omitting port for standard 443/80."""
    url = server_url.rstrip("/")
    if port in (443, 80):
        return url
    return f"{url}:{port}"


# ─── Stylesheets ──────────────────────────────────────────
STYLESHEET = """
QMainWindow {
    background-color: #f0f2f5;
}
QMenuBar {
    background-color: #1d4ed8;
    color: white;
    font-size: 13px;
    font-weight: 500;
    padding: 2px 4px;
    border: none;
}
QMenuBar::item {
    padding: 6px 14px;
    border-radius: 4px;
}
QMenuBar::item:selected {
    background-color: #2563eb;
}
QMenu {
    background-color: white;
    border: 1px solid #e5e7eb;
    border-radius: 6px;
    padding: 4px 0;
}
QMenu::item {
    padding: 8px 24px;
    font-size: 13px;
}
QMenu::item:selected {
    background-color: #dbeafe;
    color: #1d4ed8;
}
QPushButton {
    background-color: #2563eb;
    color: white;
    border: none;
    border-radius: 6px;
    padding: 8px 18px;
    font-size: 13px;
    font-weight: 600;
    font-family: 'Inter', 'Segoe UI', sans-serif;
}
QPushButton:hover {
    background-color: #1d4ed8;
}
QPushButton:pressed {
    background-color: #1e40af;
}
QPushButton#btnSecondary {
    background-color: white;
    color: #374151;
    border: 1.5px solid #d1d5db;
}
QPushButton#btnSecondary:hover {
    border-color: #2563eb;
    color: #2563eb;
}
QPushButton#btnDanger {
    background-color: white;
    color: #dc2626;
    border: 1.5px solid #dc2626;
}
QPushButton#btnDanger:hover {
    background-color: #fee2e2;
}
QPushButton#btnSuccess {
    background-color: #16a34a;
}
QPushButton#btnSuccess:hover {
    background-color: #15803d;
}
QLabel {
    font-family: 'Inter', 'Segoe UI', sans-serif;
    color: #111827;
}
QLabel#titleLabel {
    font-size: 15px;
    font-weight: 700;
    color: white;
}
QLabel#statusLabel {
    font-size: 12px;
    color: #6b7280;
}
QLineEdit, QSpinBox {
    border: 1.5px solid #d1d5db;
    border-radius: 6px;
    padding: 8px 12px;
    font-size: 13px;
    font-family: 'Inter', 'Segoe UI', sans-serif;
    background: white;
}
QLineEdit:focus, QSpinBox:focus {
    border-color: #2563eb;
}
QGroupBox {
    font-size: 13px;
    font-weight: 600;
    color: #374151;
    border: 1.5px solid #e5e7eb;
    border-radius: 8px;
    margin-top: 12px;
    padding-top: 20px;
    background: white;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: #6b7280;
}
QStatusBar {
    background-color: #f9fafb;
    border-top: 1px solid #e5e7eb;
    font-size: 12px;
    color: #6b7280;
}
QProgressBar {
    border: none;
    background: #e5e7eb;
    height: 3px;
    border-radius: 0;
}
QProgressBar::chunk {
    background: #2563eb;
    border-radius: 0;
}
QListWidget {
    border: 1.5px solid #d1d5db;
    border-radius: 6px;
    background: white;
    font-size: 13px;
    padding: 4px;
}
QListWidget::item {
    padding: 6px 8px;
    border-radius: 4px;
}
QListWidget::item:selected {
    background: #dbeafe;
    color: #1d4ed8;
}
"""

ERROR_HTML = """
<!DOCTYPE html>
<html>
<head>
<style>
    body {{
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        display: flex; align-items: center; justify-content: center;
        min-height: 100vh; margin: 0; background: #f0f2f5;
        color: #111827;
    }}
    .container {{
        text-align: center; max-width: 420px; padding: 40px;
        background: white; border-radius: 16px;
        box-shadow: 0 4px 12px rgba(0,0,0,0.08);
    }}
    .icon {{ font-size: 64px; margin-bottom: 16px; }}
    h2 {{ margin: 0 0 8px; font-size: 22px; color: #111827; }}
    p {{ color: #6b7280; line-height: 1.5; margin: 0 0 24px; font-size: 14px; }}
    .url {{ font-family: monospace; font-size: 13px; color: #2563eb;
            background: #dbeafe; padding: 6px 12px; border-radius: 6px;
            display: inline-block; margin-bottom: 20px; word-break: break-all; }}
    .btn {{
        display: inline-block; padding: 10px 24px; border-radius: 8px;
        font-size: 14px; font-weight: 600; cursor: pointer;
        text-decoration: none; margin: 4px;
        border: 2px solid #2563eb; color: #2563eb; background: white;
    }}
    .btn-primary {{ background: #2563eb; color: white; }}
</style>
</head>
<body>
<div class="container">
    <div class="icon">⚠️</div>
    <h2>Connection Failed</h2>
    <div class="url">{url}</div>
    <p>{message}</p>
    <p style="font-size:12px;color:#9ca3af">Use <b>Server Settings</b> from the menu bar to change the server address.</p>
</div>
</body>
</html>
"""


# ─── Test Connection ──────────────────────────────────────
def test_connection(url: str, timeout: int = 10) -> tuple[bool, str]:
    """Test HTTP(S) connection. Returns (success, message)."""
    try:
        req = urllib.request.Request(url, method="HEAD")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return True, f"Connected — HTTP {resp.status}"
    except urllib.error.HTTPError as e:
        return True, f"Server responded — HTTP {e.code}"
    except urllib.error.URLError as e:
        return False, f"Cannot reach server: {e.reason}"
    except Exception as e:
        return False, f"Connection error: {e}"


def get_app_icon() -> QIcon:
    """Load app icon from assets, fallback to empty icon."""
    if LOGO_PATH.exists():
        return QIcon(str(LOGO_PATH))
    return QIcon()


# ═══════════════════════════════════════════════════════════
#  Server Settings Dialog
# ═══════════════════════════════════════════════════════════
class ServerSettingsDialog(QDialog):
    def __init__(self, config: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Server Connection Settings")
        self.setMinimumWidth(480)
        self.setStyleSheet(STYLESHEET)
        self.setWindowIcon(get_app_icon())

        layout = QVBoxLayout()

        # ── Server Group ──
        server_group = QGroupBox("Server Address")
        form = QFormLayout()

        self.url_input = QLineEdit(config["server_url"])
        self.url_input.setPlaceholderText("https://www.talk2futurebuildings.systems")
        form.addRow("Server URL", self.url_input)

        self.port_input = QSpinBox()
        self.port_input.setRange(1, 65535)
        self.port_input.setValue(config["server_port"])
        form.addRow("Port", self.port_input)

        self.timeout_input = QSpinBox()
        self.timeout_input.setRange(3, 120)
        self.timeout_input.setSuffix(" seconds")
        self.timeout_input.setValue(config["request_timeout_seconds"])
        form.addRow("Timeout", self.timeout_input)

        server_group.setLayout(form)
        layout.addWidget(server_group)

        # ── Preview ──
        self.preview_label = QLabel()
        self.preview_label.setObjectName("statusLabel")
        self.preview_label.setWordWrap(True)
        layout.addWidget(self.preview_label)
        self._update_preview()
        self.url_input.textChanged.connect(self._update_preview)
        self.port_input.valueChanged.connect(self._update_preview)

        # ── Test Connection ──
        test_row = QHBoxLayout()
        test_btn = QPushButton("⚡  Test Connection")
        test_btn.setObjectName("btnSuccess")
        test_btn.clicked.connect(self._test_connection)
        self.test_result = QLabel("")
        self.test_result.setObjectName("statusLabel")
        self.test_result.setWordWrap(True)
        test_row.addWidget(test_btn)
        test_row.addWidget(self.test_result, 1)
        layout.addLayout(test_row)

        # ── Action Buttons ──
        btn_row = QHBoxLayout()

        reset_btn = QPushButton("Reset to Defaults")
        reset_btn.setObjectName("btnDanger")
        reset_btn.clicked.connect(self._reset_defaults)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setObjectName("btnSecondary")
        cancel_btn.clicked.connect(self.reject)

        save_btn = QPushButton("💾  Save")
        save_btn.clicked.connect(self.accept)

        btn_row.addWidget(reset_btn)
        btn_row.addStretch()
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(save_btn)
        layout.addLayout(btn_row)

        self.setLayout(layout)

    def _update_preview(self):
        url = build_full_url(self.url_input.text().strip(), self.port_input.value())
        self.preview_label.setText(f"🔗  Full URL: {url}")

    def _test_connection(self):
        url = build_full_url(self.url_input.text().strip(), self.port_input.value())
        self.test_result.setText("Testing…")
        self.test_result.repaint()
        QApplication.processEvents()

        ok, msg = test_connection(url, timeout=8)
        if ok:
            self.test_result.setText(f"✅  {msg}")
            self.test_result.setStyleSheet("color: #16a34a;")
        else:
            self.test_result.setText(f"❌  {msg}")
            self.test_result.setStyleSheet("color: #dc2626;")

    def _reset_defaults(self):
        self.url_input.setText(DEFAULT_CONFIG["server_url"])
        self.port_input.setValue(DEFAULT_CONFIG["server_port"])
        self.timeout_input.setValue(DEFAULT_CONFIG["request_timeout_seconds"])
        self.test_result.setText("")

    def values(self) -> dict:
        return {
            "server_url": self.url_input.text().strip(),
            "server_port": self.port_input.value(),
            "request_timeout_seconds": self.timeout_input.value(),
        }


# ═══════════════════════════════════════════════════════════


# ═══════════════════════════════════════════════════════════
#  About Dialog
# ═══════════════════════════════════════════════════════════
class AboutDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("About IAA Air Quality")
        self.setFixedSize(440, 400)
        self.setStyleSheet(STYLESHEET)
        self.setWindowIcon(get_app_icon())

        layout = QVBoxLayout()
        layout.setAlignment(Qt.AlignCenter)

        # ── Logo ──
        if LOGO_PATH.exists():
            logo_pixmap = QPixmap(str(LOGO_PATH)).scaled(
                80, 80, Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
            logo_label = QLabel()
            logo_label.setPixmap(logo_pixmap)
            logo_label.setAlignment(Qt.AlignCenter)
            layout.addWidget(logo_label)
        else:
            icon_label = QLabel("🌿")
            icon_label.setAlignment(Qt.AlignCenter)
            icon_label.setStyleSheet("font-size: 48px;")
            layout.addWidget(icon_label)

        # ── App Name ──
        name_label = QLabel(APP_NAME)
        name_label.setAlignment(Qt.AlignCenter)
        name_label.setStyleSheet("font-size: 20px; font-weight: 700; color: #2563eb;")
        layout.addWidget(name_label)

        # ── Version ──
        version_label = QLabel(f"Version {APP_VERSION}")
        version_label.setAlignment(Qt.AlignCenter)
        version_label.setObjectName("statusLabel")
        layout.addWidget(version_label)

        # ── Description ──
        desc_label = QLabel("Indoor Air Quality Monitoring System\nRaspberry Pi Desktop Application")
        desc_label.setAlignment(Qt.AlignCenter)
        desc_label.setStyleSheet("color: #6b7280; margin-top: 8px; line-height: 1.4;")
        layout.addWidget(desc_label)

        layout.addSpacing(16)

        # ── Developer Attribution ──
        dev_label = QLabel(f"Developed By - {DEVELOPER}")
        dev_label.setAlignment(Qt.AlignCenter)
        dev_label.setWordWrap(True)
        dev_label.setStyleSheet("font-size: 13px; font-weight: 600; color: #111827;")
        layout.addWidget(dev_label)

        project_label = QLabel(f"Project: {PROJECT_NAME}")
        project_label.setAlignment(Qt.AlignCenter)
        project_label.setStyleSheet("font-size: 12px; color: #6b7280;")
        layout.addWidget(project_label)

        layout.addSpacing(8)

        url_label = QLabel("🌐 talk2futurebuildings.systems")
        url_label.setAlignment(Qt.AlignCenter)
        url_label.setStyleSheet("color: #2563eb; font-weight: 500;")
        layout.addWidget(url_label)

        layout.addSpacing(16)

        close_btn = QPushButton("Close")
        close_btn.setObjectName("btnSecondary")
        close_btn.setFixedWidth(100)
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn, alignment=Qt.AlignCenter)

        self.setLayout(layout)


# ═══════════════════════════════════════════════════════════
#  Main Window
# ═══════════════════════════════════════════════════════════
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.config = load_config()
        self._connection_ok = False

        self.setWindowTitle(f"{APP_NAME} — Raspberry Pi")
        self.setWindowIcon(get_app_icon())
        self.resize(1200, 820)
        self.setStyleSheet(STYLESHEET)

        # ── Menu Bar ──
        menu_bar = self.menuBar()

        file_menu = menu_bar.addMenu("&File")

        refresh_action = QAction("&Refresh", self)
        refresh_action.setShortcut(QKeySequence("F5"))
        refresh_action.triggered.connect(self.load_server)
        file_menu.addAction(refresh_action)

        file_menu.addSeparator()

        settings_action = QAction("⚙  &Server Settings…", self)
        settings_action.setShortcut(QKeySequence("Ctrl+,"))
        settings_action.triggered.connect(self.open_server_settings)
        file_menu.addAction(settings_action)


        file_menu.addSeparator()

        quit_action = QAction("&Quit", self)
        quit_action.setShortcut(QKeySequence("Ctrl+Q"))
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)

        help_menu = menu_bar.addMenu("&Help")
        about_action = QAction("&About", self)
        about_action.triggered.connect(self.open_about)
        help_menu.addAction(about_action)

        # ── Central Widget ──
        container = QWidget()
        root = QVBoxLayout()
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Header Toolbar ──
        header = QWidget()
        header.setStyleSheet("background-color: #2563eb; padding: 0;")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(16, 8, 16, 8)

        # Logo in header
        if LOGO_PATH.exists():
            header_logo = QLabel()
            header_pixmap = QPixmap(str(LOGO_PATH)).scaled(
                28, 28, Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
            header_logo.setPixmap(header_pixmap)
            header_layout.addWidget(header_logo)
            header_layout.addSpacing(8)

        app_title = QLabel(APP_NAME)
        app_title.setObjectName("titleLabel")
        header_layout.addWidget(app_title)

        header_layout.addStretch()

        # Connection indicator
        self.conn_dot = QLabel("●")
        self.conn_dot.setStyleSheet("color: #9ca3af; font-size: 14px;")
        header_layout.addWidget(self.conn_dot)

        self.url_label = QLabel()
        self.url_label.setStyleSheet("color: rgba(255,255,255,0.85); font-size: 12px;")
        self.url_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        header_layout.addWidget(self.url_label)


        settings_btn = QPushButton("⚙  Server")
        settings_btn.setStyleSheet(
            "background: rgba(255,255,255,0.15); color: white; border: 1px solid rgba(255,255,255,0.3); "
            "border-radius: 6px; padding: 6px 14px; font-size: 12px;"
        )
        settings_btn.clicked.connect(self.open_server_settings)
        header_layout.addWidget(settings_btn)

        refresh_btn = QPushButton("🔄  Refresh")
        refresh_btn.setStyleSheet(
            "background: rgba(255,255,255,0.15); color: white; border: 1px solid rgba(255,255,255,0.3); "
            "border-radius: 6px; padding: 6px 14px; font-size: 12px;"
        )
        refresh_btn.clicked.connect(self.load_server)
        header_layout.addWidget(refresh_btn)

        root.addWidget(header)

        # ── Progress Bar ──
        self.progress = QProgressBar()
        self.progress.setFixedHeight(3)
        self.progress.setTextVisible(False)
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.hide()
        root.addWidget(self.progress)

        # ── WebView ──
        self.web = QWebEngineView()
        self.web.loadStarted.connect(self._on_load_started)
        self.web.loadProgress.connect(self._on_load_progress)
        self.web.loadFinished.connect(self._on_load_finished)
        root.addWidget(self.web)

        container.setLayout(root)
        self.setCentralWidget(container)

        # ── Status Bar ──
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage(f"IAA Air Quality v{APP_VERSION} — Ready")

        # ── Auto-reconnect timer ──
        self.reconnect_timer = QTimer(self)
        self.reconnect_timer.setInterval(30000)  # 30s
        self.reconnect_timer.timeout.connect(self._auto_reconnect)

        # ── Load ──
        self.load_server()

    def _get_full_url(self) -> str:
        return build_full_url(self.config["server_url"], self.config["server_port"])

    def _on_load_started(self):
        self.progress.setValue(0)
        self.progress.show()
        self.status_bar.showMessage("Loading…")

    def _on_load_progress(self, val):
        self.progress.setValue(val)

    def _on_load_finished(self, ok):
        self.progress.hide()
        if ok:
            self._connection_ok = True
            self.conn_dot.setStyleSheet("color: #4ade80; font-size: 14px;")
            self.status_bar.showMessage("Connected")
            self.reconnect_timer.stop()
        else:
            self._connection_ok = False
            self.conn_dot.setStyleSheet("color: #f87171; font-size: 14px;")
            self.status_bar.showMessage("Connection failed")
            url = self._get_full_url()
            error_page = ERROR_HTML.format(
                url=url,
                message="Could not connect to the IAA server. Please check your network connection and server settings.",
            )
            self.web.setHtml(error_page, QUrl(url))
            self.reconnect_timer.start()

    def _auto_reconnect(self):
        """Silent reconnect attempt — only loads if connection test succeeds."""
        url = self._get_full_url()
        ok, _ = test_connection(url, timeout=5)
        if ok:
            self.reconnect_timer.stop()
            self.web.setUrl(QUrl(url))

    def load_server(self):
        url = self._get_full_url()
        self.url_label.setText(url)
        self.conn_dot.setStyleSheet("color: #fbbf24; font-size: 14px;")  # yellow = connecting
        self.web.setUrl(QUrl(url))

    def open_server_settings(self):
        dlg = ServerSettingsDialog(self.config, self)
        if dlg.exec() == QDialog.Accepted:
            values = dlg.values()
            url = values["server_url"]
            if not url.startswith(("http://", "https://")):
                QMessageBox.warning(
                    self,
                    "Invalid URL",
                    "Server URL must start with http:// or https://",
                )
                return
            self.config.update(values)
            save_config(self.config)
            self.load_server()


    def open_about(self):
        AboutDialog(self).exec()


# ═══════════════════════════════════════════════════════════
#  Splash Screen
# ═══════════════════════════════════════════════════════════
def create_splash() -> QSplashScreen:
    """Create a branded splash screen with the IAA logo."""
    from PySide6.QtGui import QPainter, QLinearGradient
    from PySide6.QtCore import QRect

    width, height = 520, 380
    pixmap = QPixmap(width, height)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)

    # Gradient background
    gradient = QLinearGradient(0, 0, 0, height)
    gradient.setColorAt(0, QColor("#1d4ed8"))
    gradient.setColorAt(1, QColor("#6366f1"))
    painter.fillRect(0, 0, width, height, gradient)

    # ── Logo ──
    if LOGO_PATH.exists():
        logo = QPixmap(str(LOGO_PATH)).scaled(
            96, 96, Qt.KeepAspectRatio, Qt.SmoothTransformation
        )
        logo_x = (width - logo.width()) // 2
        painter.drawPixmap(logo_x, 40, logo)
        text_y_start = 150
    else:
        painter.setPen(QColor("white"))
        painter.setFont(QFont("Inter", 40))
        painter.drawText(QRect(0, 40, width, 60), Qt.AlignCenter, "🌿")
        text_y_start = 110

    # App name
    painter.setPen(QColor("white"))
    painter.setFont(QFont("Inter", 26, QFont.Bold))
    painter.drawText(QRect(0, text_y_start, width, 40), Qt.AlignCenter, APP_NAME)

    # Subtitle
    painter.setFont(QFont("Inter", 12))
    painter.setPen(QColor(255, 255, 255, 180))
    painter.drawText(
        QRect(0, text_y_start + 45, width, 25), Qt.AlignCenter, "Indoor Air Quality Monitoring"
    )

    # Version
    painter.setFont(QFont("Inter", 10))
    painter.setPen(QColor(255, 255, 255, 130))
    painter.drawText(
        QRect(0, text_y_start + 80, width, 20),
        Qt.AlignCenter,
        f"Raspberry Pi Desktop App — v{APP_VERSION}",
    )

    # Developer
    painter.setFont(QFont("Inter", 9))
    painter.setPen(QColor(255, 255, 255, 120))
    painter.drawText(
        QRect(0, height - 55, width, 18), Qt.AlignCenter, f"Developed By - {DEVELOPER}"
    )

    # Bottom tagline
    painter.setPen(QColor(255, 255, 255, 100))
    painter.drawText(
        QRect(0, height - 30, width, 18), Qt.AlignCenter, "talk2futurebuildings.systems"
    )

    painter.end()

    splash = QSplashScreen(pixmap)
    splash.setWindowFlags(Qt.WindowStaysOnTopHint | Qt.SplashScreen)
    return splash


# ═══════════════════════════════════════════════════════════
#  Entry Point
# ═══════════════════════════════════════════════════════════
def main():
    os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setWindowIcon(get_app_icon())

    # Show splash
    splash = create_splash()
    splash.show()
    splash.showMessage(
        "  Loading application…",
        Qt.AlignBottom | Qt.AlignLeft,
        QColor(255, 255, 255, 160),
    )
    app.processEvents()

    # Create window while splash visible
    win = MainWindow()

    # Display after brief splash
    QTimer.singleShot(1800, lambda: (splash.finish(win), win.showMaximized()))

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
