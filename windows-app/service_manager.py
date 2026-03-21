"""
IAA Server Manager — Service Process Manager
==============================================
Manages lifecycle of MariaDB, Mosquitto, FastAPI backend, and static file servers.

Each service is a subprocess managed by this module. Services can be started,
stopped, restarted, and monitored independently.
"""

import logging
import os
import signal
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Callable, Optional

logger = logging.getLogger("service_manager")


class ServiceStatus(Enum):
    STOPPED = "stopped"
    STARTING = "starting"
    RUNNING = "running"
    ERROR = "error"


@dataclass
class ServiceConfig:
    name: str
    display_name: str
    command: list[str]
    cwd: Optional[str] = None
    env: Optional[dict] = None
    log_file: Optional[str] = None
    health_check: Optional[Callable] = None
    startup_delay: float = 1.0
    port: Optional[int] = None


@dataclass
class ServiceState:
    status: ServiceStatus = ServiceStatus.STOPPED
    process: Optional[subprocess.Popen] = None
    pid: Optional[int] = None
    error_message: str = ""
    log_thread: Optional[threading.Thread] = None


class ServiceManager:
    """Manages all IAA server-side services as subprocesses."""

    def __init__(self, base_dir: Path):
        self.base_dir = base_dir
        self.services: dict[str, ServiceConfig] = {}
        self.states: dict[str, ServiceState] = {}
        self._on_status_change: Optional[Callable] = None
        self._stop_event = threading.Event()

    def set_status_callback(self, callback: Callable):
        """Set callback for status changes: callback(service_name, status, message)."""
        self._on_status_change = callback

    def _notify_status(self, name: str, status: ServiceStatus, message: str = ""):
        self.states[name].status = status
        self.states[name].error_message = message
        if self._on_status_change:
            try:
                self._on_status_change(name, status, message)
            except Exception:
                pass

    def register_service(self, config: ServiceConfig):
        """Register a service configuration."""
        self.services[config.name] = config
        self.states[config.name] = ServiceState()

    def _stream_log(self, name: str, process: subprocess.Popen, log_path: Optional[str]):
        """Stream stdout/stderr to log file and logger."""
        log_file = None
        try:
            if log_path:
                log_file = open(log_path, "a", encoding="utf-8", errors="replace")

            for line in iter(process.stdout.readline, ""):
                if self._stop_event.is_set():
                    break
                line = line.rstrip("\n\r")
                if line:
                    logger.debug("[%s] %s", name, line)
                    if log_file:
                        log_file.write(f"{line}\n")
                        log_file.flush()
        except Exception as e:
            logger.error("[%s] Log stream error: %s", name, e)
        finally:
            if log_file:
                log_file.close()

    def start_service(self, name: str) -> bool:
        """Start a registered service. Returns True on success."""
        if name not in self.services:
            logger.error("Unknown service: %s", name)
            return False

        config = self.services[name]
        state = self.states[name]

        if state.status == ServiceStatus.RUNNING and state.process and state.process.poll() is None:
            logger.info("[%s] Already running (PID %d)", name, state.process.pid)
            return True

        # Kill any existing process on the port if specified
        if config.port:
            self._kill_process_on_port(config.port)

        self._notify_status(name, ServiceStatus.STARTING)
        logger.info("[%s] Starting: %s", name, " ".join(config.command))

        try:
            env = os.environ.copy()
            if config.env:
                env.update(config.env)

            process = subprocess.Popen(
                config.command,
                cwd=config.cwd or str(self.base_dir),
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
            )

            state.process = process
            state.pid = process.pid

            # Start log streaming thread
            log_path = None
            if config.log_file:
                log_path = str(self.base_dir / "logs" / config.log_file)
                os.makedirs(os.path.dirname(log_path), exist_ok=True)

            log_thread = threading.Thread(
                target=self._stream_log,
                args=(name, process, log_path),
                daemon=True,
            )
            log_thread.start()
            state.log_thread = log_thread

            # Wait briefly then check if process is alive
            time.sleep(config.startup_delay)

            if process.poll() is not None:
                rc = process.returncode
                self._notify_status(name, ServiceStatus.ERROR, f"Exited immediately (code {rc})")
                logger.error("[%s] Failed to start (exit code %d)", name, rc)
                return False

            self._notify_status(name, ServiceStatus.RUNNING, f"PID {process.pid}")
            logger.info("[%s] Started successfully (PID %d)", name, process.pid)
            return True

        except FileNotFoundError as e:
            self._notify_status(name, ServiceStatus.ERROR, f"Binary not found: {e.filename}")
            logger.error("[%s] Binary not found: %s", name, e.filename)
            return False
        except Exception as e:
            self._notify_status(name, ServiceStatus.ERROR, str(e))
            logger.error("[%s] Start failed: %s", name, e)
            return False

    def stop_service(self, name: str, timeout: float = 10.0) -> bool:
        """Stop a running service gracefully, then force kill."""
        if name not in self.states:
            return False

        state = self.states[name]
        process = state.process

        if process is None or process.poll() is not None:
            self._notify_status(name, ServiceStatus.STOPPED)
            return True

        logger.info("[%s] Stopping (PID %d)…", name, process.pid)

        try:
            if sys.platform == "win32":
                process.terminate()
            else:
                process.send_signal(signal.SIGTERM)

            try:
                process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                logger.warning("[%s] Graceful stop timed out, killing…", name)
                process.kill()
                process.wait(timeout=5)

        except Exception as e:
            logger.error("[%s] Error stopping: %s", name, e)

        state.process = None
        state.pid = None
        self._notify_status(name, ServiceStatus.STOPPED)
        logger.info("[%s] Stopped", name)
        return True

    def restart_service(self, name: str) -> bool:
        """Stop then start a service."""
        self.stop_service(name)
        time.sleep(0.5)
        return self.start_service(name)

    def get_status(self, name: str) -> ServiceStatus:
        """Get current status of a service."""
        if name not in self.states:
            return ServiceStatus.STOPPED
        state = self.states[name]
        # Verify running processes are still alive
        if state.status == ServiceStatus.RUNNING and state.process:
            if state.process.poll() is not None:
                rc = state.process.returncode
                self._notify_status(name, ServiceStatus.ERROR, f"Exited unexpectedly (code {rc})")
        return self.states[name].status

    def get_all_statuses(self) -> dict[str, ServiceStatus]:
        """Get status of all registered services."""
        return {name: self.get_status(name) for name in self.services}

    def start_all(self) -> dict[str, bool]:
        """Start all services in order. Returns dict of name → success."""
        results = {}
        for name in self.services:
            results[name] = self.start_service(name)
        return results

    def stop_all(self):
        """Stop all services in reverse order."""
        self._stop_event.set()
        for name in reversed(list(self.services)):
            self.stop_service(name)

    def is_any_running(self) -> bool:
        """Check if any service is currently running."""
        return any(
            s.status == ServiceStatus.RUNNING
            for s in self.states.values()
        )

    def _kill_process_on_port(self, port: int):
        """Find and kill any process listening on the specified port (Windows only)."""
        if sys.platform != "win32":
            return

        try:
            # Find PID using netstat -ano.
            # Look for lines ending with "LISTENING [PID]" or containing ":port "
            cmd = f'netstat -ano | findstr /C:":{port} "'
            output = subprocess.check_output(cmd, shell=True, text=True)
            for line in output.splitlines():
                if "LISTENING" in line:
                    parts = line.strip().split()
                    # Example line: TCP    0.0.0.0:8000           0.0.0.0:0              LISTENING       44884
                    pid = parts[-1]
                    if pid and pid.isdigit() and pid != "0":
                        logger.info(f"Port {port} is occupied by PID {pid}. Killing it...")
                        subprocess.run(["taskkill", "/F", "/PID", pid], 
                                     capture_output=True, check=False)
                        time.sleep(1.0) # Wait for OS to release socket
        except subprocess.CalledProcessError:
            # findstr returns 1 if no match found
            pass
        except Exception as e:
            logger.error(f"Error while clearing port {port}: {e}")
