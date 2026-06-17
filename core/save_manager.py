import json
import os
from typing import Any, Dict, List, Optional


def _saves_dir() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    path = os.path.join(base, "SCGT", "saves")
    os.makedirs(path, exist_ok=True)
    return path


def save_path(championship_id: str, slot: int = 0) -> str:
    name = "champ_{}_{}.json".format(championship_id, slot)
    return os.path.join(_saves_dir(), name)


def list_saves(championship_id: str) -> List[Dict]:
    saves = []
    for i in range(5):
        path = save_path(championship_id, i)
        if os.path.isfile(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                data["slot"] = i
                saves.append(data)
            except (json.JSONDecodeError, OSError):
                pass
    return saves


def write_save(championship_id: str, slot: int, data: Dict) -> None:
    path = save_path(championship_id, slot)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def read_save(championship_id: str, slot: int) -> Optional[Dict]:
    path = save_path(championship_id, slot)
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return None


def delete_save(championship_id: str, slot: int) -> None:
    path = save_path(championship_id, slot)
    if os.path.isfile(path):
        os.remove(path)
