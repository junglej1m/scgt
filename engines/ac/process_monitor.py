import json
import os
import threading
import time
from typing import Callable, Optional

from core.event_bus import bus


class ProcessMonitor:
    POLL_INTERVAL = 2.0
    TELEMETRY_STALE_SECS = 10.0

    def __init__(self, pid: int, docs_path: str):
        self._pid = pid
        self._docs_path = docs_path
        self._telemetry_path = os.path.join(
            os.environ.get("TEMP", os.path.expanduser("~")), "scgt_telemetry.json"
        )
        self._running = False
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        bus.emit("ac_launched", pid=self._pid)

    def stop(self) -> None:
        self._running = False

    def _loop(self) -> None:
        launched_at = time.time()
        race_started = False

        while self._running:
            time.sleep(self.POLL_INTERVAL)

            if not self._is_process_alive():
                bus.emit("ac_exited", pid=self._pid)
                return

            tele = self._read_telemetry()
            if tele and not race_started:
                elapsed = time.time() - launched_at
                if elapsed > 5:
                    race_started = True
                    bus.emit("ac_race_started", telemetry=tele)

            if race_started and tele:
                bus.emit("ac_telemetry_update", telemetry=tele)

    def _is_process_alive(self) -> bool:
        try:
            import psutil
            return psutil.pid_exists(self._pid)
        except ImportError:
            pass
        if os.name == "nt":
            import ctypes
            SYNCHRONIZE = 0x00100000
            handle = ctypes.windll.kernel32.OpenProcess(SYNCHRONIZE, False, self._pid)
            if not handle:
                return False
            result = ctypes.windll.kernel32.WaitForSingleObject(handle, 0)
            ctypes.windll.kernel32.CloseHandle(handle)
            return result != 0
        return True

    def _read_telemetry(self) -> Optional[dict]:
        if not os.path.isfile(self._telemetry_path):
            return None
        try:
            with open(self._telemetry_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            mtime = os.path.getmtime(self._telemetry_path)
            if time.time() - mtime > self.TELEMETRY_STALE_SECS:
                return None
            return data
        except (json.JSONDecodeError, OSError):
            return None
