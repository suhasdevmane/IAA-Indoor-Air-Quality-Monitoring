"""
IAA Server Manager — Windows Desktop Launcher
===============================================
PySide6 system tray application that manages all IAA server-side services.

Version 3.0.0
Developed By - Mr. Suhas Devmane, COMSC, Cardiff University, UK
"""

import logging
import os
import shutil
import socket
import sys
import threading
import webbrowser
from functools import partial
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl, Signal, QObject
from PySide6.QtGui import QAction, QColor, QFont, QIcon, QPixmap, QPainter, QLinearGradient
from PySide6.QtWidgets import (
    QApplication,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenuBar,
    QPlainTextEdit,
    QPushButton,
    QSplashScreen,
    QStatusBar,
    QSystemTrayIcon,
    QMenu,
    QTabWidget,
    QVBoxLayout,
    QWidget,
    QMessageBox,
)

# WebEngine for embedded browser (Admin/User portals)
try:
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWebEngineCore import QWebEnginePage
    HAS_WEBENGINE = True
except ImportError:
    HAS_WEBENGINE = False

from service_manager import ServiceManager, ServiceConfig, ServiceStatus

# Locate the static_server module
def _find_static_server() -> str:
    """Find static_server.py — works in both frozen and dev mode."""
    if getattr(sys, 'frozen', False):
        meipass = getattr(sys, '_MEIPASS', Path(sys.executable).resolve().parent)
        return str(Path(meipass) / 'static_server.py')
    return str(Path(__file__).resolve().parent / 'static_server.py')


def _is_port_open(port: int) -> bool:
    """Quick check if a TCP port is accepting connections."""
    try:
        with socket.create_connection(('127.0.0.1', port), timeout=0.5):
            return True
    except (ConnectionRefusedError, TimeoutError, OSError):
        return False


# ─── Single Instance Lock ────────────────────────────────
_LOCK_PORT = 47199  # Arbitrary high port for instance lock

def _acquire_instance_lock() -> socket.socket | None:
    """Acquire a TCP port lock — if it fails, another instance is running."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind(('127.0.0.1', _LOCK_PORT))
        s.listen(1)
        return s
    except OSError:
        return None

# ─── Constants ────────────────────────────────────────────
APP_VERSION = "3.1.0"
APP_NAME = "IAA Server Manager"
DEVELOPER = "Mr. Suhas Devmane, COMSC, Cardiff University, UK"

# Detect PyInstaller frozen mode vs development mode
if getattr(sys, 'frozen', False):
    # Running as compiled .exe — paths relative to executable
    BASE_DIR = Path(sys.executable).resolve().parent
    FROZEN = True
else:
    # Running as .py script — development mode
    BASE_DIR = Path(__file__).resolve().parent
    FROZEN = False

SERVER_SIDE = BASE_DIR if FROZEN else BASE_DIR.parent / "Server Side"
PROJECT_ROOT = SERVER_SIDE if FROZEN else SERVER_SIDE.parent

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
)
logger = logging.getLogger("launcher")

# ─── Stylesheet ───────────────────────────────────────────
STYLESHEET = """
QMainWindow {
    background-color: #f8fafc;
}
QMenuBar {
    background-color: #0f172a;
    color: white;
    font-size: 13px;
    padding: 2px 4px;
}
QMenuBar::item { padding: 6px 14px; border-radius: 4px; }
QMenuBar::item:selected { background-color: #1e293b; }
QMenu { background: white; border: 1px solid #e2e8f0; border-radius: 6px; padding: 4px 0; }
QMenu::item { padding: 8px 24px; font-size: 13px; }
QMenu::item:selected { background: #dbeafe; color: #1d4ed8; }

QLabel {
    font-family: 'Inter', 'Segoe UI', sans-serif;
    color: #1e293b;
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
QPushButton:hover { background-color: #1d4ed8; }
QPushButton:pressed { background-color: #1e40af; }
QPushButton:disabled { background-color: #94a3b8; }

QPushButton#btnStart { background-color: #16a34a; }
QPushButton#btnStart:hover { background-color: #15803d; }
QPushButton#btnStop { background-color: #dc2626; }
QPushButton#btnStop:hover { background-color: #b91c1c; }
QPushButton#btnRestart { background-color: #d97706; }
QPushButton#btnRestart:hover { background-color: #b45309; }
QPushButton#btnSecondary {
    background-color: white; color: #475569;
    border: 1.5px solid #cbd5e1;
}
QPushButton#btnSecondary:hover { border-color: #2563eb; color: #2563eb; }

QGroupBox {
    font-size: 13px; font-weight: 600; color: #475569;
    border: 1.5px solid #e2e8f0; border-radius: 8px;
    margin-top: 12px; padding-top: 20px; background: white;
}
QGroupBox::title {
    subcontrol-origin: margin; left: 12px; padding: 0 6px; color: #64748b;
}
QTabWidget::pane { border: 1px solid #e2e8f0; border-radius: 6px; background: white; }
QTabBar::tab {
    padding: 8px 20px; font-size: 13px; font-weight: 500;
    border: none; border-bottom: 2px solid transparent;
    color: #64748b; background: transparent;
}
QTabBar::tab:selected { color: #2563eb; border-bottom-color: #2563eb; }
QTabBar::tab:hover { color: #1e293b; }

QPlainTextEdit {
    font-family: 'Cascadia Code', 'Consolas', 'Courier New', monospace;
    font-size: 12px; background: #0f172a; color: #e2e8f0;
    border: none; border-radius: 6px; padding: 8px;
}

QStatusBar {
    background: #f1f5f9; border-top: 1px solid #e2e8f0;
    font-size: 12px; color: #64748b;
}
"""

STATUS_COLORS = {
    ServiceStatus.STOPPED: "#94a3b8",
    ServiceStatus.STARTING: "#f59e0b",
    ServiceStatus.RUNNING: "#22c55e",
    ServiceStatus.ERROR: "#ef4444",
}

STATUS_LABELS = {
    ServiceStatus.STOPPED: "● Stopped",
    ServiceStatus.STARTING: "● Starting…",
    ServiceStatus.RUNNING: "● Running",
    ServiceStatus.ERROR: "● Error",
}


# ─── Signal Bridge (thread-safe) ─────────────────────────
class StatusSignalBridge(QObject):
    """Bridge from service_manager threads to Qt GUI thread."""
    status_changed = Signal(str, str, str)  # name, status_value, message


# ─── Service Card Widget ─────────────────────────────────
class ServiceCard(QGroupBox):
    """A card showing status and controls for one service."""

    def __init__(self, name: str, display_name: str, manager: ServiceManager, parent=None):
        super().__init__(display_name, parent)
        self.service_name = name
        self.manager = manager

        layout = QHBoxLayout()

        # Status indicator
        self.status_label = QLabel(STATUS_LABELS[ServiceStatus.STOPPED])
        self.status_label.setStyleSheet(f"color: {STATUS_COLORS[ServiceStatus.STOPPED]}; font-weight: 600; font-size: 13px;")
        self.status_label.setMinimumWidth(120)
        layout.addWidget(self.status_label)

        # PID label
        self.pid_label = QLabel("")
        self.pid_label.setStyleSheet("color: #94a3b8; font-size: 11px;")
        layout.addWidget(self.pid_label)

        layout.addStretch()

        # Control buttons
        self.start_btn = QPushButton("▶  Start")
        self.start_btn.setObjectName("btnStart")
        self.start_btn.setFixedWidth(100)
        self.start_btn.clicked.connect(lambda: self._action("start"))

        self.stop_btn = QPushButton("■  Stop")
        self.stop_btn.setObjectName("btnStop")
        self.stop_btn.setFixedWidth(100)
        self.stop_btn.clicked.connect(lambda: self._action("stop"))

        self.restart_btn = QPushButton("↻  Restart")
        self.restart_btn.setObjectName("btnRestart")
        self.restart_btn.setFixedWidth(100)
        self.restart_btn.clicked.connect(lambda: self._action("restart"))

        layout.addWidget(self.start_btn)
        layout.addWidget(self.stop_btn)
        layout.addWidget(self.restart_btn)

        self.setLayout(layout)
        self._update_buttons(ServiceStatus.STOPPED)

    def _action(self, action: str):
        """Run service action in background thread."""
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(False)
        self.restart_btn.setEnabled(False)

        def _run():
            if action == "start":
                self.manager.start_service(self.service_name)
            elif action == "stop":
                self.manager.stop_service(self.service_name)
            elif action == "restart":
                self.manager.restart_service(self.service_name)

        threading.Thread(target=_run, daemon=True).start()

    def update_status(self, status: ServiceStatus, message: str = ""):
        self.status_label.setText(STATUS_LABELS.get(status, "● Unknown"))
        self.status_label.setStyleSheet(
            f"color: {STATUS_COLORS.get(status, '#94a3b8')}; font-weight: 600; font-size: 13px;"
        )
        if message:
            self.pid_label.setText(message)
        else:
            self.pid_label.setText("")
        self._update_buttons(status)

    def _update_buttons(self, status: ServiceStatus):
        is_running = status == ServiceStatus.RUNNING
        is_starting = status == ServiceStatus.STARTING
        self.start_btn.setEnabled(not is_running and not is_starting)
        self.stop_btn.setEnabled(is_running)
        self.restart_btn.setEnabled(is_running)


# ─── Main Window ──────────────────────────────────────────
class MainWindow(QMainWindow):
    def __init__(self, manager: ServiceManager):
        super().__init__()
        self.manager = manager
        self.service_cards: dict[str, ServiceCard] = {}

        self.setWindowTitle(f"{APP_NAME} — v{APP_VERSION}")
        self.resize(1200, 800)
        self.setStyleSheet(STYLESHEET)

        # ── Signal bridge ──
        self.bridge = StatusSignalBridge()
        self.bridge.status_changed.connect(self._on_status_changed)
        manager.set_status_callback(self._thread_safe_status)

        # ── Menu bar ──
        menu_bar = self.menuBar()

        file_menu = menu_bar.addMenu("&Services")
        start_all = QAction("▶  Start All", self)
        start_all.triggered.connect(self._start_all)
        file_menu.addAction(start_all)

        stop_all = QAction("■  Stop All", self)
        stop_all.triggered.connect(self._stop_all)
        file_menu.addAction(stop_all)

        file_menu.addSeparator()

        quit_action = QAction("&Quit", self)
        quit_action.triggered.connect(self._quit)
        file_menu.addAction(quit_action)

        help_menu = menu_bar.addMenu("&Help")
        about_action = QAction("&About", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)

        # ── Central widget with tabs ──
        tabs = QTabWidget()

        # ── Services tab ──
        services_tab = QWidget()
        services_layout = QVBoxLayout()

        # Header
        header = QWidget()
        header.setStyleSheet("background-color: #0f172a; border-radius: 8px;")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(20, 14, 20, 14)

        title = QLabel(f"🌿  {APP_NAME}")
        title.setStyleSheet("color: white; font-size: 18px; font-weight: 700;")
        header_layout.addWidget(title)
        header_layout.addStretch()

        self.global_status = QLabel("All services stopped")
        self.global_status.setStyleSheet("color: #94a3b8; font-size: 13px;")
        header_layout.addWidget(self.global_status)

        header_layout.addSpacing(16)

        start_all_btn = QPushButton("▶  Start All")
        start_all_btn.setObjectName("btnStart")
        start_all_btn.clicked.connect(self._start_all)
        header_layout.addWidget(start_all_btn)

        stop_all_btn = QPushButton("■  Stop All")
        stop_all_btn.setObjectName("btnStop")
        stop_all_btn.clicked.connect(self._stop_all)
        header_layout.addWidget(stop_all_btn)

        services_layout.addWidget(header)

        # Service cards
        for name, config in manager.services.items():
            card = ServiceCard(name, config.display_name, manager)
            self.service_cards[name] = card
            services_layout.addWidget(card)

        services_layout.addStretch()

        # Footer info
        info = QLabel(
            f"Developed By - {DEVELOPER}\n"
            f"Backend code: Server Side/backend/app/ — edit and restart to apply changes"
        )
        info.setStyleSheet("color: #94a3b8; font-size: 11px; padding: 8px;")
        info.setAlignment(Qt.AlignCenter)
        services_layout.addWidget(info)

        services_tab.setLayout(services_layout)
        tabs.addTab(services_tab, "🖥  Services")

        # ── Admin Portal tab (embedded browser → localhost:3000) ──
        if HAS_WEBENGINE:
            admin_tab = QWidget()
            admin_layout = QVBoxLayout()
            admin_layout.setContentsMargins(0, 0, 0, 0)

            admin_toolbar = QHBoxLayout()
            admin_toolbar.setContentsMargins(8, 4, 8, 4)
            admin_info = QLabel("🌐  IAA Admin Portal — Devices, Analytics, Rankings, Alerts, Reports")
            admin_info.setStyleSheet("font-size: 12px; color: #64748b; padding: 4px;")
            admin_toolbar.addWidget(admin_info)
            admin_toolbar.addStretch()
            admin_refresh_btn = QPushButton("↻ Refresh")
            admin_refresh_btn.setObjectName("btnSecondary")
            admin_refresh_btn.setFixedWidth(80)
            admin_toolbar.addWidget(admin_refresh_btn)
            admin_open_btn = QPushButton("⧉ Open in Browser")
            admin_open_btn.setObjectName("btnSecondary")
            admin_open_btn.setFixedWidth(130)
            admin_open_btn.clicked.connect(lambda: webbrowser.open('http://localhost:3000'))
            admin_toolbar.addWidget(admin_open_btn)
            admin_layout.addLayout(admin_toolbar)

            self.admin_web = QWebEngineView()
            self.admin_web.setHtml(self._loading_html("Admin Portal", 3000))
            admin_refresh_btn.clicked.connect(lambda: self._load_portal(self.admin_web, 3000))
            admin_layout.addWidget(self.admin_web)

            admin_tab.setLayout(admin_layout)
            tabs.addTab(admin_tab, "🌐  Admin Portal")

            # ── User Portal tab (embedded browser → localhost:3001) ──
            user_tab = QWidget()
            user_layout = QVBoxLayout()
            user_layout.setContentsMargins(0, 0, 0, 0)

            user_toolbar = QHBoxLayout()
            user_toolbar.setContentsMargins(8, 4, 8, 4)
            user_info = QLabel("👤  User Dashboard — Mobile App Login & Sensor View")
            user_info.setStyleSheet("font-size: 12px; color: #64748b; padding: 4px;")
            user_toolbar.addWidget(user_info)
            user_toolbar.addStretch()
            user_refresh_btn = QPushButton("↻ Refresh")
            user_refresh_btn.setObjectName("btnSecondary")
            user_refresh_btn.setFixedWidth(80)
            user_toolbar.addWidget(user_refresh_btn)
            user_open_btn = QPushButton("⧉ Open in Browser")
            user_open_btn.setObjectName("btnSecondary")
            user_open_btn.setFixedWidth(130)
            user_open_btn.clicked.connect(lambda: webbrowser.open('http://localhost:3001'))
            user_toolbar.addWidget(user_open_btn)
            user_layout.addLayout(user_toolbar)

            self.user_web = QWebEngineView()
            self.user_web.setHtml(self._loading_html("User Portal", 3001))
            user_refresh_btn.clicked.connect(lambda: self._load_portal(self.user_web, 3001))
            user_layout.addWidget(self.user_web)

            user_tab.setLayout(user_layout)
            tabs.addTab(user_tab, "👤  User Portal")
        else:
            fallback = QLabel("WebEngine not available. Open http://localhost:3000 in your browser.")
            fallback.setAlignment(Qt.AlignCenter)
            tabs.addTab(fallback, "🌐  Admin Portal")

        # ── Logs tab ──
        logs_tab = QWidget()
        logs_layout = QVBoxLayout()

        log_toolbar = QHBoxLayout()
        self.log_selector_buttons = {}
        for sname in manager.services:
            btn = QPushButton(manager.services[sname].display_name)
            btn.setObjectName("btnSecondary")
            btn.setCheckable(True)
            btn.clicked.connect(partial(self._show_log, sname))
            log_toolbar.addWidget(btn)
            self.log_selector_buttons[sname] = btn
        log_toolbar.addStretch()

        clear_btn = QPushButton("Clear")
        clear_btn.setObjectName("btnSecondary")
        clear_btn.clicked.connect(self._clear_log)
        log_toolbar.addWidget(clear_btn)

        logs_layout.addLayout(log_toolbar)

        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(2000)
        logs_layout.addWidget(self.log_view)

        logs_tab.setLayout(logs_layout)
        tabs.addTab(logs_tab, "📋  Logs")

        # ── Config tab ──
        config_tab = QWidget()
        config_layout = QVBoxLayout()

        env_label = QLabel("Environment Configuration (.env)")
        env_label.setStyleSheet("font-size: 14px; font-weight: 600; padding: 8px 0;")
        config_layout.addWidget(env_label)

        self.env_editor = QPlainTextEdit()
        self.env_editor.setStyleSheet(
            "font-family: 'Cascadia Code', 'Consolas', monospace; font-size: 12px; "
            "background: white; color: #1e293b; border: 1.5px solid #e2e8f0; border-radius: 6px; padding: 8px;"
        )
        self._load_env()
        config_layout.addWidget(self.env_editor)

        save_env_btn = QPushButton("💾  Save Configuration")
        save_env_btn.clicked.connect(self._save_env)
        config_layout.addWidget(save_env_btn)

        note = QLabel("⚠  Restart services after saving for changes to take effect.")
        note.setStyleSheet("color: #d97706; font-size: 12px; padding: 4px;")
        config_layout.addWidget(note)

        config_tab.setLayout(config_layout)
        tabs.addTab(config_tab, "⚙  Configuration")

        self.setCentralWidget(tabs)

        # ── Status bar ──
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage(f"{APP_NAME} v{APP_VERSION} — Ready")

        # ── Log refresh timer ──
        self._current_log = None
        self.log_timer = QTimer(self)
        self.log_timer.setInterval(2000)
        self.log_timer.timeout.connect(self._refresh_log)

        # ── Status poll timer ──
        self.poll_timer = QTimer(self)
        self.poll_timer.setInterval(5000)
        self.poll_timer.timeout.connect(self._poll_statuses)
        self.poll_timer.start()

    def _thread_safe_status(self, name: str, status: ServiceStatus, message: str):
        """Called from service_manager threads — emit signal to GUI thread."""
        self.bridge.status_changed.emit(name, status.value, message)

    def _on_status_changed(self, name: str, status_value: str, message: str):
        """Handle status change in GUI thread."""
        status = ServiceStatus(status_value)
        if name in self.service_cards:
            self.service_cards[name].update_status(status, message)
        self._update_global_status()

    def _update_global_status(self):
        statuses = self.manager.get_all_statuses()
        running = sum(1 for s in statuses.values() if s == ServiceStatus.RUNNING)
        total = len(statuses)
        errors = sum(1 for s in statuses.values() if s == ServiceStatus.ERROR)

        if running == total:
            self.global_status.setText(f"✅ All {total} services running")
            self.global_status.setStyleSheet("color: #22c55e; font-size: 13px;")
        elif errors > 0:
            self.global_status.setText(f"⚠ {errors} error(s), {running}/{total} running")
            self.global_status.setStyleSheet("color: #ef4444; font-size: 13px;")
        elif running > 0:
            self.global_status.setText(f"{running}/{total} services running")
            self.global_status.setStyleSheet("color: #f59e0b; font-size: 13px;")
        else:
            self.global_status.setText("All services stopped")
            self.global_status.setStyleSheet("color: #94a3b8; font-size: 13px;")

    def _poll_statuses(self):
        """Periodically verify service statuses are accurate."""
        for name in self.manager.services:
            status = self.manager.get_status(name)
            if name in self.service_cards:
                self.service_cards[name].update_status(status, self.manager.states[name].error_message)
        self._update_global_status()

        # Auto-load portals when their services come up
        if HAS_WEBENGINE:
            if not getattr(self, '_admin_loaded', False) and _is_port_open(3000):
                self.admin_web.setUrl(QUrl("http://localhost:3000"))
                self._admin_loaded = True
            if not getattr(self, '_user_loaded', False) and _is_port_open(3001):
                self.user_web.setUrl(QUrl("http://localhost:3001"))
                self._user_loaded = True

    def _start_all(self):
        def _run():
            self.manager.start_all()
            # After services start, auto-load portals
            QTimer.singleShot(3000, self._auto_load_portals)
        threading.Thread(target=_run, daemon=True).start()

    def _stop_all(self):
        self._admin_loaded = False
        self._user_loaded = False
        def _run():
            self.manager.stop_all()
        threading.Thread(target=_run, daemon=True).start()

    def _auto_load_portals(self):
        """Attempt to load portals; retry if services aren't ready."""
        if HAS_WEBENGINE:
            self._load_portal(self.admin_web, 3000)
            self._load_portal(self.user_web, 3001)

    def _load_portal(self, webview, port: int):
        """Load a portal URL if the port is open, else show loading page."""
        if _is_port_open(port):
            webview.setUrl(QUrl(f"http://localhost:{port}"))
        else:
            name = "Admin Portal" if port == 3000 else "User Portal"
            webview.setHtml(self._loading_html(name, port))
            # Retry in 3 seconds
            QTimer.singleShot(3000, lambda: self._load_portal(webview, port))

    @staticmethod
    def _loading_html(title: str, port: int) -> str:
        """Return a nice HTML loading page while services are starting."""
        return f"""
        <!DOCTYPE html>
        <html>
        <head><style>
            body {{
                margin: 0; font-family: 'Segoe UI', Inter, sans-serif;
                background: linear-gradient(135deg, #0f172a 0%, #1e3a5f 100%);
                color: white; display: flex; justify-content: center; align-items: center;
                height: 100vh; flex-direction: column;
            }}
            .spinner {{
                width: 50px; height: 50px; border: 4px solid rgba(255,255,255,0.2);
                border-top-color: #3b82f6; border-radius: 50%;
                animation: spin 1s linear infinite; margin-bottom: 24px;
            }}
            @keyframes spin {{ to {{ transform: rotate(360deg); }} }}
            h2 {{ font-weight: 600; margin-bottom: 8px; }}
            p {{ color: rgba(255,255,255,0.6); font-size: 14px; }}
        </style></head>
        <body>
            <div class="spinner"></div>
            <h2>🚀 {title}</h2>
            <p>Waiting for services to start on port {port}...</p>
            <p style="margin-top:16px;font-size:12px;color:rgba(255,255,255,0.3)">This page will auto-refresh when ready</p>
        </body>
        </html>
        """

    def _show_log(self, name: str):
        self._current_log = name
        for sname, btn in self.log_selector_buttons.items():
            btn.setChecked(sname == name)
        self._refresh_log()
        self.log_timer.start()

    def _refresh_log(self):
        if not self._current_log:
            return
        config = self.manager.services.get(self._current_log)
        if not config or not config.log_file:
            return
        log_path = BASE_DIR / "logs" / config.log_file
        if log_path.exists():
            try:
                text = log_path.read_text(encoding="utf-8", errors="replace")
                # Show last 500 lines
                lines = text.splitlines()[-500:]
                self.log_view.setPlainText("\n".join(lines))
                self.log_view.verticalScrollBar().setValue(
                    self.log_view.verticalScrollBar().maximum()
                )
            except Exception:
                pass

    def _clear_log(self):
        self.log_view.clear()
        if self._current_log:
            config = self.manager.services.get(self._current_log)
            if config and config.log_file:
                log_path = BASE_DIR / "logs" / config.log_file
                if log_path.exists():
                    try:
                        log_path.write_text("", encoding="utf-8")
                    except Exception:
                        pass

    def _load_env(self):
        env_path = BASE_DIR / ".env"
        if env_path.exists():
            self.env_editor.setPlainText(env_path.read_text(encoding="utf-8"))
        else:
            self.env_editor.setPlainText("# No .env file found\n")

    def _save_env(self):
        env_path = BASE_DIR / ".env"
        env_path.write_text(self.env_editor.toPlainText(), encoding="utf-8")
        self.status_bar.showMessage("Configuration saved — restart services to apply", 5000)

    def _show_about(self):
        QMessageBox.about(
            self,
            f"About {APP_NAME}",
            f"<h2>{APP_NAME}</h2>"
            f"<p>Version {APP_VERSION}</p>"
            f"<p>Indoor Air Quality Monitoring System<br>"
            f"Windows Server Manager</p>"
            f"<hr>"
            f"<p><b>Developed By - {DEVELOPER}</b></p>"
            f"<p>🌐 talk2futurebuildings.systems</p>",
        )

    def _quit(self):
        if self.manager.is_any_running():
            reply = QMessageBox.question(
                self,
                "Stop Services?",
                "Some services are still running. Stop all before quitting?",
                QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel,
            )
            if reply == QMessageBox.Cancel:
                return
            if reply == QMessageBox.Yes:
                self.manager.stop_all()
        QApplication.instance().quit()

    def closeEvent(self, event):
        """Minimize to tray instead of closing."""
        event.ignore()
        self.hide()
        self.status_bar.showMessage("Minimized to system tray", 3000)


# ─── Build Service Configs ────────────────────────────────
def create_service_configs(base_dir: Path, server_side: Path) -> list[ServiceConfig]:
    """Create service configurations based on the project layout.

    Supports two modes:
      - FROZEN (installed .exe): all paths relative to base_dir
      - Development: server_side points to 'Server Side/' parent folder
    """
    runtime = base_dir / "runtime"
    data = base_dir / "data"

    configs = []

    # 1. MariaDB
    mariadb_bin = runtime / "mariadb" / "bin" / "mariadbd.exe"
    mariadb_data = data / "mysql"
    configs.append(ServiceConfig(
        name="mariadb",
        display_name="MariaDB Database",
        command=[
            str(mariadb_bin),
            f"--datadir={mariadb_data}",
            "--port=3307",
            "--console",
        ],
        cwd=str(runtime / "mariadb"),
        log_file="mariadb.log",
        startup_delay=8.0,  # InnoDB needs time to initialize
        port=3307,
    ))

    # 2. Mosquitto MQTT
    mosquitto_bin = runtime / "mosquitto" / "mosquitto.exe"
    # Generate a Windows-compatible mosquitto config (Docker one uses /mosquitto/ paths)
    mosquitto_data = base_dir / "data" / "mosquitto"
    mosquitto_logs = base_dir / "logs"
    mosquitto_data.mkdir(parents=True, exist_ok=True)
    win_conf = base_dir / "mosquitto_win.conf"
    win_conf.write_text(
        f"listener 1883\nprotocol mqtt\n"
        f"listener 9001\nprotocol websockets\n"
        f"allow_anonymous true\n"
        f"persistence true\n"
        f"persistence_location {mosquitto_data}\\\n"
        f"log_dest file {mosquitto_logs / 'mosquitto_broker.log'}\n"
        f"log_type all\n",
        encoding='utf-8',
    )
    configs.append(ServiceConfig(
        name="mosquitto",
        display_name="Mosquitto MQTT Broker",
        command=[
            str(mosquitto_bin),
            "-c", str(win_conf),
            "-v",
        ],
        cwd=str(runtime / "mosquitto"),
        log_file="mosquitto.log",
        startup_delay=1.5,
        port=1883,
    ))

    # 3. FastAPI Backend
    python_bin = runtime / "python" / "python.exe"
    if FROZEN:
        backend_dir = base_dir / "backend"
    else:
        backend_dir = server_side / "backend"

    # Fall back to system Python if embedded runtime not found
    if not python_bin.exists():
        # Find real Python from PATH (py launcher or python.exe)
        for candidate in ('py', 'python3', 'python'):
            found = shutil.which(candidate)
            if found:
                python_bin = Path(found)
                break
        else:
            python_bin = Path(sys.executable)  # last resort
        logger.info(f"Using system Python: {python_bin}")

    # Copy .env into backend CWD so pydantic_settings can read it
    env_src = base_dir / ".env"
    env_dst = backend_dir / ".env"
    if env_src.exists() and str(env_src) != str(env_dst):
        import shutil as _shutil
        _shutil.copy2(str(env_src), str(env_dst))

    configs.append(ServiceConfig(
        name="backend",
        display_name="FastAPI Backend (Port 8000)",
        command=[
            str(python_bin),
            "-m", "uvicorn",
            "app.main:app",
            "--host", "0.0.0.0",
            "--port", "8000",
            "--log-level", "info",
        ],
        cwd=str(backend_dir),
        env={
            "MQTT_BROKER_HOST": "localhost",
            "MQTT_BROKER_PORT": "1883",
            "DATABASE_URL": "mysql+aiomysql://iaa_app:changeme_app_2026@localhost:3307/iaa_sensor_db",
        },
        log_file="backend.log",
        startup_delay=2.0,
        port=8000,
    ))

    # Static server script (serves files + proxies /api/ to backend)
    static_server_script = _find_static_server()

    # 4. User Dashboard (mobile-app static files, port 3001)
    if FROZEN:
        mobile_static = base_dir / "frontends" / "mobile-app" / "static"
    else:
        mobile_static = server_side / "mobile-app" / "static"
    configs.append(ServiceConfig(
        name="user-dashboard",
        display_name="User Dashboard (Port 3001)",
        command=[
            str(python_bin),
            static_server_script,
            "3001",
            str(mobile_static),
        ],
        log_file="user-dashboard.log",
        startup_delay=1.0,
        port=3001,
    ))

    # 5. Owner Frontend (port 3000)
    if FROZEN:
        owner_static = base_dir / "frontends" / "owner-frontend" / "static"
    else:
        owner_static = server_side / "owner-frontend" / "static"
    configs.append(ServiceConfig(
        name="owner-frontend",
        display_name="Owner Dashboard (Port 3000)",
        command=[
            str(python_bin),
            static_server_script,
            "3000",
            str(owner_static),
        ],
        log_file="owner-frontend.log",
        startup_delay=1.0,
        port=3000,
    ))

    return configs


# ─── Splash Screen ────────────────────────────────────────
def create_splash() -> QSplashScreen:
    from PySide6.QtCore import QRect

    w, h = 480, 300
    pixmap = QPixmap(w, h)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)

    grad = QLinearGradient(0, 0, 0, h)
    grad.setColorAt(0, QColor("#0f172a"))
    grad.setColorAt(1, QColor("#1e3a5f"))
    painter.fillRect(0, 0, w, h, grad)

    painter.setPen(QColor("white"))
    painter.setFont(QFont("Inter", 22, QFont.Bold))
    painter.drawText(QRect(0, 50, w, 40), Qt.AlignCenter, "🌿  IAA Server Manager")

    painter.setFont(QFont("Inter", 11))
    painter.setPen(QColor(255, 255, 255, 180))
    painter.drawText(QRect(0, 100, w, 25), Qt.AlignCenter, "Indoor Air Quality Monitoring — Server Side")

    painter.setFont(QFont("Inter", 10))
    painter.setPen(QColor(255, 255, 255, 130))
    painter.drawText(QRect(0, 140, w, 20), Qt.AlignCenter, f"Windows Desktop Application — v{APP_VERSION}")

    painter.setFont(QFont("Inter", 9))
    painter.setPen(QColor(255, 255, 255, 100))
    painter.drawText(QRect(0, h - 50, w, 18), Qt.AlignCenter, f"Developed By - {DEVELOPER}")
    painter.drawText(QRect(0, h - 28, w, 18), Qt.AlignCenter, "talk2futurebuildings.systems")

    painter.end()

    splash = QSplashScreen(pixmap)
    splash.setWindowFlags(Qt.WindowStaysOnTopHint | Qt.SplashScreen)
    return splash


# ─── Entry Point ──────────────────────────────────────────
def main():
    # ── Single instance check — silently exit if already running ──
    lock = _acquire_instance_lock()
    if lock is None:
        sys.exit(0)

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setQuitOnLastWindowClosed(False)  # Keep running in tray

    # Splash
    splash = create_splash()
    splash.show()
    splash.showMessage(
        "  Initializing services…",
        Qt.AlignBottom | Qt.AlignLeft,
        QColor(255, 255, 255, 160),
    )
    app.processEvents()

    # Create service manager
    manager = ServiceManager(BASE_DIR)
    configs = create_service_configs(BASE_DIR, SERVER_SIDE)
    for cfg in configs:
        manager.register_service(cfg)

    # Create main window
    window = MainWindow(manager)

    # ── Enhanced system tray ──
    tray = QSystemTrayIcon(app)
    tray_menu = QMenu()
    tray_menu.addAction("🌿  Show Dashboard", window.show)
    tray_menu.addSeparator()
    tray_menu.addAction("🌐  Open Admin Portal", lambda: webbrowser.open('http://localhost:3000'))
    tray_menu.addAction("👤  Open User Portal", lambda: webbrowser.open('http://localhost:3001'))
    tray_menu.addSeparator()
    tray_menu.addAction("▶  Start All Services", lambda: threading.Thread(target=manager.start_all, daemon=True).start())
    tray_menu.addAction("■  Stop All Services", lambda: threading.Thread(target=manager.stop_all, daemon=True).start())
    tray_menu.addSeparator()
    tray_menu.addAction("🚪  Quit", window._quit)
    tray.setContextMenu(tray_menu)
    tray.setToolTip(f"{APP_NAME} v{APP_VERSION}")
    tray.activated.connect(lambda reason: window.show() if reason == QSystemTrayIcon.DoubleClick else None)
    tray.show()

    # ── Auto-start all services on launch ──
    def _autostart():
        splash.showMessage(
            "  Starting all services…",
            Qt.AlignBottom | Qt.AlignLeft,
            QColor(255, 255, 255, 160),
        )
        app.processEvents()
        manager.start_all()
        # Load portals once services are up
        QTimer.singleShot(2000, window._auto_load_portals)

    threading.Thread(target=_autostart, daemon=True).start()

    # Show window after splash
    QTimer.singleShot(3000, lambda: (splash.finish(window), window.show()))

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
