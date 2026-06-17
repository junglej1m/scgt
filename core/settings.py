import json
import os
from typing import Any, Optional


SEASON_MIN_YEAR = 1995
SEASON_MAX_YEAR = 2000

_DEFAULTS = {
    "audio_volume": 0.8,
    "music_volume": 0.5,
    "fullscreen": False,
    "resolution": [1280, 720],
    "ac_path_override": "",
    "last_car_id": "mclaren_f1_gtr",
    "last_track_id": "laguna_seca",
    "last_car_class": "GT1",
    "player_name": "Player",
    "show_content_warnings": True,
    "season_year": SEASON_MAX_YEAR,
}


def _config_dir() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    path = os.path.join(base, "SCGT")
    os.makedirs(path, exist_ok=True)
    return path


def _config_path() -> str:
    return os.path.join(_config_dir(), "settings.json")


_data: dict = {}


def _load() -> None:
    global _data
    _data = dict(_DEFAULTS)
    path = _config_path()
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                _data.update(json.load(f))
        except (json.JSONDecodeError, OSError):
            pass


def _save() -> None:
    tmp = _config_path() + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(_data, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, _config_path())
    except OSError:
        pass


def get(key: str, default: Any = None) -> Any:
    if not _data:
        _load()
    return _data.get(key, _DEFAULTS.get(key, default))


def set(key: str, value: Any) -> None:
    if not _data:
        _load()
    _data[key] = value
    _save()


def reload() -> None:
    _load()


_load()
