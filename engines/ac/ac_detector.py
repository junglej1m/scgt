import os
import sys
from typing import Optional


def _try_winreg() -> Optional[str]:
    if sys.platform != "win32":
        return None
    try:
        import winreg
        key = winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\Steam App 244210",
        )
        path, _ = winreg.QueryValueEx(key, "InstallLocation")
        winreg.CloseKey(key)
        if os.path.isfile(os.path.join(path, "acs.exe")):
            return path
    except (FileNotFoundError, OSError, ImportError):
        pass
    return None


def _parse_vdf_library_paths(vdf_path: str) -> list:
    """Parse libraryfolders.vdf to extract all Steam library roots."""
    paths = []
    try:
        with open(vdf_path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip().strip('"')
                if line.startswith("path"):
                    parts = line.split('"')
                    if len(parts) >= 3:
                        paths.append(parts[2].replace("\\\\", "\\"))
    except OSError:
        pass
    return paths


def _find_ac_in_steam_library(steam_path: str) -> Optional[str]:
    """Scan a Steam library root for AC's appmanifest and derive content path."""
    steamapps = os.path.join(steam_path, "steamapps")
    manifest = os.path.join(steamapps, "appmanifest_244210.acf")
    if not os.path.isfile(manifest):
        return None
    ac_path = os.path.join(steamapps, "common", "assettocorsa")
    if os.path.isfile(os.path.join(ac_path, "acs.exe")):
        return ac_path
    return None


def _try_steam_scan() -> Optional[str]:
    if sys.platform != "win32":
        return None
    try:
        import winreg
        steam_path = None
        for subkey in (
            r"SOFTWARE\Wow6432Node\Valve\Steam",
            r"SOFTWARE\Valve\Steam",
        ):
            try:
                key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, subkey)
                steam_path, _ = winreg.QueryValueEx(key, "InstallPath")
                winreg.CloseKey(key)
                break
            except (FileNotFoundError, OSError):
                continue

        if not steam_path:
            return None

        result = _find_ac_in_steam_library(steam_path)
        if result:
            return result

        vdf = os.path.join(steam_path, "steamapps", "libraryfolders.vdf")
        for lib_path in _parse_vdf_library_paths(vdf):
            result = _find_ac_in_steam_library(lib_path)
            if result:
                return result

    except ImportError:
        pass
    return None


def _try_common_paths() -> Optional[str]:
    candidates = [
        r"C:\Program Files (x86)\Steam\steamapps\common\assettocorsa",
        r"C:\Program Files\Steam\steamapps\common\assettocorsa",
        r"D:\Steam\steamapps\common\assettocorsa",
        r"D:\SteamLibrary\steamapps\common\assettocorsa",
        r"E:\Steam\steamapps\common\assettocorsa",
        r"E:\SteamLibrary\steamapps\common\assettocorsa",
    ]
    for path in candidates:
        if os.path.isfile(os.path.join(path, "acs.exe")):
            return path
    return None


def find_ac_install(override: str = "") -> Optional[str]:
    """Locate the Assetto Corsa installation directory."""
    if override and os.path.isfile(os.path.join(override, "acs.exe")):
        return override

    path = _try_winreg()
    if path:
        return path

    path = _try_steam_scan()
    if path:
        return path

    return _try_common_paths()


def find_ac_docs() -> str:
    """Return the Assetto Corsa user documents path."""
    docs = os.path.join(
        os.path.expanduser("~"), "Documents", "Assetto Corsa"
    )
    os.makedirs(os.path.join(docs, "cfg"), exist_ok=True)
    os.makedirs(os.path.join(docs, "out"), exist_ok=True)
    return docs


def find_content_manager(ac_path: str) -> Optional[str]:
    """Look for Content Manager executable near the AC installation."""
    candidates = [
        os.path.join(os.path.dirname(ac_path), "Content Manager.exe"),
        os.path.join(os.path.dirname(ac_path), "ContentManager.exe"),
        os.path.join(ac_path, "..", "Content Manager.exe"),
    ]
    for c in candidates:
        if os.path.isfile(c):
            return os.path.normpath(c)
    return None


def is_steam_running() -> bool:
    """Check if Steam process is active (required before launching acs.exe)."""
    try:
        import psutil
        for proc in psutil.process_iter(["name"]):
            if proc.info["name"] and proc.info["name"].lower() in ("steam.exe", "steam"):
                return True
    except (ImportError, Exception):
        pass
    return False
