"""
Readers for Assetto Corsa content metadata files.

AC mod structure:
  content/cars/<model>/
    ui/ui_car.json       ← name, brand, description, class, specs, tags
    ui/car_preview.jpg   ← 533×400 render
    ui/badge.png         ← manufacturer logo
    data/car.ini         ← performance data (power, weight)
    skins/<skin>/
      preview.jpg        ← livery preview

  content/tracks/<track>/
    ui/ui_track.json     ← name, city, country, length, pitboxes, run
    ui/preview.png       ← track aerial/photo
    ui/outline.png       ← track outline/map
    [<layout>/]          ← optional: sub-folder for each layout variant
      ui/ui_track.json   ← layout-specific overrides

ui_car.json example:
  {
    "name": "McLaren F1 GTR",
    "brand": "McLaren",
    "description": "...",
    "tags": ["race", "GT"],
    "class": "race",
    "specs": {
      "bhp": "627",
      "torque": "650Nm",
      "weight": "1020kg",
      "topspeed": "340+",
      "acceleration": "3.9",
      "pwratio": "1.63"
    },
    "url": ""
  }

ui_track.json example:
  {
    "name": "Laguna Seca",
    "city": "Monterey",
    "country": "USA",
    "description": "...",
    "tags": [],
    "geotags": [36.584, -121.754],
    "length": "3610",
    "width": "12",
    "pitboxes": "40",
    "run": "clockwise"
  }
"""

import configparser
import json
import os
import re
from typing import Dict, List, Optional, Tuple


# ── Car metadata ──────────────────────────────────────────────────────────────

def read_ui_car(ac_car_path: str) -> Optional[dict]:
    """Parse content/cars/<model>/ui/ui_car.json. Returns None if not found."""
    path = os.path.join(ac_car_path, "ui", "ui_car.json")
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
            raw = f.read()
        raw = _strip_json_comments(raw)
        return json.loads(raw)
    except (json.JSONDecodeError, OSError):
        return None


def read_car_ini(ac_car_path: str) -> Optional[dict]:
    """Parse content/cars/<model>/data/car.ini for performance figures."""
    path = os.path.join(ac_car_path, "data", "car.ini")
    if not os.path.isfile(path):
        path = os.path.join(ac_car_path, "data.acd")
        if not os.path.isfile(path):
            return None

    cp = configparser.RawConfigParser()
    try:
        cp.read(path, encoding="utf-8", errors="replace")
        result = {}
        if cp.has_option("CAR", "AUTHOR"):
            result["author"] = cp.get("CAR", "AUTHOR")
        if cp.has_option("CAR", "SCREEN_NAME"):
            result["screen_name"] = cp.get("CAR", "SCREEN_NAME")
        return result or None
    except Exception:
        return None


def list_ac_cars(ac_install_path: str) -> List[dict]:
    """
    List all car folders in AC's content/cars/ directory.
    Returns list of dicts with 'model_id', 'path', 'ui' (parsed ui_car.json or None).
    """
    cars_dir = os.path.join(ac_install_path, "content", "cars")
    if not os.path.isdir(cars_dir):
        return []

    result = []
    for model_id in sorted(os.listdir(cars_dir)):
        car_path = os.path.join(cars_dir, model_id)
        if not os.path.isdir(car_path):
            continue
        ui = read_ui_car(car_path)
        result.append({
            "model_id": model_id,
            "path": car_path,
            "ui": ui,
        })
    return result


def car_preview_path(ac_car_path: str) -> Optional[str]:
    """Return path to car_preview.jpg if it exists."""
    candidates = [
        os.path.join(ac_car_path, "ui", "car_preview.jpg"),
        os.path.join(ac_car_path, "ui", "car_preview.png"),
    ]
    for c in candidates:
        if os.path.isfile(c):
            return c
    return None


def car_badge_path(ac_car_path: str) -> Optional[str]:
    candidates = [
        os.path.join(ac_car_path, "ui", "badge.png"),
        os.path.join(ac_car_path, "ui", "badge.jpg"),
    ]
    for c in candidates:
        if os.path.isfile(c):
            return c
    return None


def list_skins(ac_car_path: str) -> List[str]:
    skins_dir = os.path.join(ac_car_path, "skins")
    if not os.path.isdir(skins_dir):
        return []
    return [d for d in os.listdir(skins_dir)
            if os.path.isdir(os.path.join(skins_dir, d))]


def skin_preview_path(ac_car_path: str, skin_name: str) -> Optional[str]:
    for ext in ("jpg", "png"):
        p = os.path.join(ac_car_path, "skins", skin_name, "preview.{}".format(ext))
        if os.path.isfile(p):
            return p
    return None


# ── Track metadata ────────────────────────────────────────────────────────────

def read_ui_track(ac_track_path: str, layout: str = "") -> Optional[dict]:
    """
    Parse ui_track.json for a track (or layout sub-folder).
    layout="" reads the root ui_track.json.
    """
    if layout:
        path = os.path.join(ac_track_path, layout, "ui", "ui_track.json")
    else:
        path = os.path.join(ac_track_path, "ui", "ui_track.json")
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
            raw = f.read()
        raw = _strip_json_comments(raw)
        return json.loads(raw)
    except (json.JSONDecodeError, OSError):
        return None


def list_track_layouts(ac_track_path: str) -> List[str]:
    """
    Return list of layout sub-folder names (those that contain a ui/ sub-dir).
    Empty list means only the root layout exists.
    """
    layouts = []
    for item in os.listdir(ac_track_path):
        item_path = os.path.join(ac_track_path, item)
        if os.path.isdir(item_path) and os.path.isdir(os.path.join(item_path, "ui")):
            # Exclude the top-level ui dir itself
            if item != "ui":
                layouts.append(item)
    return sorted(layouts)


def list_ac_tracks(ac_install_path: str) -> List[dict]:
    """List all track folders with their ui metadata and layouts."""
    tracks_dir = os.path.join(ac_install_path, "content", "tracks")
    if not os.path.isdir(tracks_dir):
        return []

    result = []
    for track_id in sorted(os.listdir(tracks_dir)):
        track_path = os.path.join(tracks_dir, track_id)
        if not os.path.isdir(track_path):
            continue
        layouts = list_track_layouts(track_path)
        if layouts:
            for layout in layouts:
                ui = read_ui_track(track_path, layout)
                result.append({
                    "track_id": track_id,
                    "layout": layout,
                    "ac_track": track_id,
                    "ac_config": layout,
                    "path": track_path,
                    "ui": ui,
                })
        else:
            ui = read_ui_track(track_path)
            result.append({
                "track_id": track_id,
                "layout": "",
                "ac_track": track_id,
                "ac_config": "",
                "path": track_path,
                "ui": ui,
            })
    return result


def track_outline_path(ac_track_path: str, layout: str = "") -> Optional[str]:
    """Return the track map/outline image path."""
    base = os.path.join(ac_track_path, layout, "ui") if layout else os.path.join(ac_track_path, "ui")
    for name in ("outline.png", "map.png", "preview.png"):
        p = os.path.join(base, name)
        if os.path.isfile(p):
            return p
    return None


# ── Spec parsing helpers ──────────────────────────────────────────────────────

def parse_bhp(spec_str: str) -> int:
    """Extract integer bhp from strings like '627', '627bhp', '627 hp'."""
    if not spec_str:
        return 0
    m = re.search(r"(\d+)", str(spec_str))
    return int(m.group(1)) if m else 0


def parse_weight(spec_str: str) -> int:
    """Extract integer kg from strings like '1020kg', '1020'."""
    if not spec_str:
        return 0
    m = re.search(r"(\d+)", str(spec_str))
    return int(m.group(1)) if m else 0


def parse_top_speed(spec_str: str) -> int:
    """Extract integer kph from strings like '340+', '340 kph', '340'."""
    if not spec_str:
        return 0
    m = re.search(r"(\d+)", str(spec_str))
    return int(m.group(1)) if m else 0


def parse_track_length(ui_track: dict) -> float:
    """Return track length in km from ui_track dict (length field is in metres as string)."""
    raw = ui_track.get("length", "0")
    try:
        metres = float(str(raw).replace(",", "").replace("+", ""))
        return round(metres / 1000.0, 3) if metres > 100 else round(metres, 3)
    except ValueError:
        return 0.0


def suggest_scgt_class(ui_car: dict) -> str:
    """Best-guess SCGT class from AC's ui_car tags/class fields."""
    tags = [t.lower() for t in ui_car.get("tags", [])]
    ac_class = (ui_car.get("class") or "").lower()
    name = (ui_car.get("name") or "").lower()

    if any(t in tags for t in ("lmp", "prototype", "p1", "lmp1")) or "lmr" in name or "gt1 9" in name:
        return "P1"
    if any(t in tags for t in ("gt1",)) or ac_class == "gt1":
        return "GT1"
    if any(t in tags for t in ("gt2",)) or ac_class == "gt2":
        return "GT2"
    if any(t in tags for t in ("gts", "gtu")):
        return "GTS"
    if ac_class in ("race", "gt"):
        return "GT1"
    return ""


# ── Utility ───────────────────────────────────────────────────────────────────

def _strip_json_comments(text: str) -> str:
    """Remove C-style // and /* */ comments that some AC JSON files contain."""
    text = re.sub(r"//[^\n]*", "", text)
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    return text
