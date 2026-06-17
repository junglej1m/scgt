import json
import os
import shutil
import subprocess
import sys
import time
from typing import Optional

from core.base_engine import BaseEngine, MissingContentError, RaceConfig, RaceResult
from engines.ac.ac_detector import (
    find_ac_docs,
    find_ac_install,
    find_content_manager,
    is_steam_running,
)
from engines.ac.content_validator import validate
from engines.ac.process_monitor import ProcessMonitor
from engines.ac.race_ini_writer import enable_scgt_plugin, write_race_ini
from engines.ac.result_reader import read_race_out
from core import settings


def _plugin_src() -> str:
    here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(here, "ac_plugin")


class ACEngine(BaseEngine):
    def __init__(self):
        override = settings.get("ac_path_override", "")
        self._install_path: Optional[str] = find_ac_install(override)
        self._docs_path: str = find_ac_docs()
        self._cm_path: Optional[str] = (
            find_content_manager(self._install_path)
            if self._install_path else None
        )
        self._last_pid: Optional[int] = None
        self._monitor: Optional[ProcessMonitor] = None
        self._last_config: Optional[RaceConfig] = None

    def detect(self) -> bool:
        return self._install_path is not None and os.path.isfile(
            os.path.join(self._install_path, "acs.exe")
        )

    def get_install_path(self) -> str:
        if not self._install_path:
            raise RuntimeError("Assetto Corsa not found")
        return self._install_path

    def validate_content(self, config: RaceConfig) -> None:
        validate(config, self.get_install_path())

    def configure_race(self, config: RaceConfig) -> None:
        self._last_config = config
        write_race_ini(config, self._docs_path)
        enable_scgt_plugin(self._docs_path)

    def launch(self) -> int:
        if not self.detect():
            raise RuntimeError(
                "Assetto Corsa is not installed or could not be located.\n"
                "Please verify your AC installation or set the path in Options."
            )

        if sys.platform == "win32" and not is_steam_running():
            raise RuntimeError(
                "Steam is not running.\n"
                "Please start Steam before launching Sports Car GT."
            )

        acs_exe = os.path.join(self._install_path, "acs.exe")

        time.sleep(0.5)

        proc = subprocess.Popen(
            [acs_exe],
            cwd=self._install_path,
        )
        self._last_pid = proc.pid

        self._monitor = ProcessMonitor(proc.pid, self._docs_path)
        self._monitor.start()

        return proc.pid

    def is_running(self, pid: int) -> bool:
        try:
            import psutil
            return psutil.pid_exists(pid)
        except ImportError:
            return False

    def read_results(self) -> Optional[RaceResult]:
        player_name = settings.get("player_name", "Player")
        track_id = self._last_config.track_id if self._last_config else "unknown"
        return read_race_out(
            self._docs_path,
            track_id=track_id,
            player_name=player_name,
            timeout_secs=5.0,
        )

    def install_plugin(self) -> None:
        """Copy the scgt_bridge AC Python app to the AC apps directory."""
        src = _plugin_src()
        if not os.path.isdir(src):
            return

        dst = os.path.join(
            self._docs_path, "apps", "python", "scgt_bridge"
        )
        os.makedirs(dst, exist_ok=True)

        for item in os.listdir(src):
            s = os.path.join(src, item)
            d = os.path.join(dst, item)
            if os.path.isdir(s):
                if os.path.isdir(d):
                    shutil.rmtree(d)
                shutil.copytree(s, d)
            else:
                shutil.copy2(s, d)

        manifest_dst = os.path.join(dst, "manifest.ini")
        manifest_src = os.path.join(src, "manifest.ini")
        if os.path.isfile(manifest_src) and not os.path.isfile(manifest_dst):
            shutil.copy2(manifest_src, manifest_dst)

        enable_scgt_plugin(self._docs_path)

    def stop_monitor(self) -> None:
        if self._monitor:
            self._monitor.stop()
            self._monitor = None
