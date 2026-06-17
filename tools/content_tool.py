#!/usr/bin/env python3
"""
SCGT Content Tool
=================
Scans Assetto Corsa's installed content and ingests cars/tracks into the
Sports Car GT launcher's data files, copying art assets as it goes.

Usage:
  python content_tool.py                     # interactive menu
  python content_tool.py status              # overview
  python content_tool.py scan cars           # list all AC cars
  python content_tool.py scan tracks         # list all AC tracks
  python content_tool.py ingest car <id>     # register a car
  python content_tool.py ingest track <id>   # register a track
  python content_tool.py ingest all          # register everything unregistered
  python content_tool.py assets sync         # copy all available art assets
  python content_tool.py assets car <id>     # copy a specific car's assets
  python content_tool.py assets track <id>   # copy a specific track's assets
"""

import argparse
import json
import os
import shutil
import sys

# Allow running from any location
_HERE = os.path.dirname(os.path.abspath(__file__))
_SCGT_ROOT = os.path.dirname(_HERE)
if _SCGT_ROOT not in sys.path:
    sys.path.insert(0, _SCGT_ROOT)

from engines.ac.ac_detector import find_ac_install
from core import settings
from tools.ac_metadata import (
    car_badge_path,
    car_preview_path,
    list_ac_cars,
    list_ac_tracks,
    list_skins,
    list_track_layouts,
    parse_bhp,
    parse_top_speed,
    parse_track_length,
    parse_weight,
    read_ui_car,
    read_ui_track,
    skin_preview_path,
    suggest_scgt_class,
    track_outline_path,
)


# ── Terminal colours (no external deps) ──────────────────────────────────────

_USE_COLOR = sys.platform != "win32" or os.environ.get("TERM")

def _c(code: str, text: str) -> str:
    if not _USE_COLOR:
        return text
    return "\033[{}m{}\033[0m".format(code, text)

GREEN   = lambda t: _c("32", t)
YELLOW  = lambda t: _c("33", t)
RED     = lambda t: _c("31", t)
CYAN    = lambda t: _c("36", t)
BOLD    = lambda t: _c("1",  t)
DIM     = lambda t: _c("2",  t)

SCGT_CLASSES = ["P1", "GT1", "GT2", "GTS", "GTU"]


# ── Data helpers ──────────────────────────────────────────────────────────────

def _cars_file() -> str:
    return os.path.join(_SCGT_ROOT, "data", "cars.json")

def _tracks_file() -> str:
    return os.path.join(_SCGT_ROOT, "data", "tracks.json")

def _assets_cars_dir() -> str:
    d = os.path.join(_SCGT_ROOT, "assets", "images", "cars")
    os.makedirs(d, exist_ok=True)
    return d

def _assets_tracks_dir() -> str:
    d = os.path.join(_SCGT_ROOT, "assets", "images", "tracks")
    os.makedirs(d, exist_ok=True)
    return d


def _load_cars() -> list:
    try:
        with open(_cars_file(), encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return []


def _load_tracks() -> list:
    try:
        with open(_tracks_file(), encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return []


def _save_cars(cars: list) -> None:
    _write_json_atomic(_cars_file(), cars)

def _save_tracks(tracks: list) -> None:
    _write_json_atomic(_tracks_file(), tracks)

def _write_json_atomic(path: str, data) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


# ── Core tool class ───────────────────────────────────────────────────────────

class ContentTool:
    def __init__(self, ac_path: str = ""):
        override = ac_path or settings.get("ac_path_override", "")
        self.ac_path = find_ac_install(override)

    def _require_ac(self) -> bool:
        if not self.ac_path:
            print(RED("Assetto Corsa installation not found."))
            print("Run: python content_tool.py status  — or set path in SCGT Options.")
            return False
        return True

    # ── status ────────────────────────────────────────────────────────────────

    def cmd_status(self) -> None:
        print(BOLD("\n── SCGT Content Status ──────────────────────────────\n"))

        if self.ac_path:
            print("AC installation: " + GREEN(self.ac_path))
        else:
            print("AC installation: " + RED("Not found"))

        cars = _load_cars()
        tracks = _load_tracks()
        registered_models = {c["ac_model"] for c in cars}
        registered_tracks = {(t["ac_track"], t.get("ac_config","")) for t in tracks}

        print("Registered cars:   {}".format(CYAN(str(len(cars)))))
        print("Registered tracks: {}".format(CYAN(str(len(tracks)))))

        if self.ac_path:
            ac_cars = list_ac_cars(self.ac_path)
            ac_tracks = list_ac_tracks(self.ac_path)
            ac_models = {c["model_id"] for c in ac_cars}
            ac_track_ids = {(t["ac_track"], t["ac_config"]) for t in ac_tracks}

            installed_known = registered_models & ac_models
            installed_unknown = ac_models - registered_models
            missing_mods = registered_models - ac_models

            print("\nInstalled & registered: {}".format(GREEN(str(len(installed_known)))))
            print("Installed but unregistered: {}".format(YELLOW(str(len(installed_unknown)))))
            if missing_mods:
                print("Registered but NOT installed: {}".format(RED(str(len(missing_mods)))))
                for m in sorted(missing_mods):
                    print("  " + RED("✗ ") + m)

            track_missing = {(t["ac_track"], t.get("ac_config","")) for t in tracks} - ac_track_ids
            if track_missing:
                print("\nTrack mods missing:")
                for t in sorted(track_missing):
                    print("  " + RED("✗ ") + "{}{}".format(t[0], "/"+t[1] if t[1] else ""))

        print()

    # ── scan ──────────────────────────────────────────────────────────────────

    def cmd_scan_cars(self) -> None:
        if not self._require_ac():
            return
        registered = {c["ac_model"] for c in _load_cars()}
        ac_cars = list_ac_cars(self.ac_path)

        print(BOLD("\n── AC Cars ({} installed) ──────────────────────────\n".format(len(ac_cars))))
        for car in ac_cars:
            mid = car["model_id"]
            ui = car["ui"] or {}
            name = ui.get("name", mid)
            brand = ui.get("brand", "")
            status = GREEN("✓ registered") if mid in registered else YELLOW("○ not registered")
            suggestion = suggest_scgt_class(ui) if ui else ""
            sug_str = DIM(" [suggest: {}]".format(suggestion)) if suggestion else ""
            print("  {:42s} {} {}{}".format(
                "{}  {}".format(brand, name)[:40], mid[:30], status, sug_str
            ))
        print()

    def cmd_scan_tracks(self) -> None:
        if not self._require_ac():
            return
        registered = {(t["ac_track"], t.get("ac_config","")) for t in _load_tracks()}
        ac_tracks = list_ac_tracks(self.ac_path)

        print(BOLD("\n── AC Tracks ({} installed) ─────────────────────────\n".format(len(ac_tracks))))
        for track in ac_tracks:
            ui = track["ui"] or {}
            name = ui.get("name", track["track_id"])
            city = ui.get("city", "")
            key = (track["ac_track"], track["ac_config"])
            status = GREEN("✓") if key in registered else YELLOW("○")
            layout_str = "/{}".format(track["ac_config"]) if track["ac_config"] else ""
            print("  {} {:38s} {}{}".format(
                status,
                "{}, {}".format(name, city)[:36] if city else name[:36],
                track["track_id"],
                DIM(layout_str)
            ))
        print()

    # ── ingest car ────────────────────────────────────────────────────────────

    def cmd_ingest_car(self, model_id: str, car_class: str = "",
                        auto: bool = False) -> bool:
        if not self._require_ac():
            return False

        cars_dir = os.path.join(self.ac_path, "content", "cars")
        car_path = os.path.join(cars_dir, model_id)
        if not os.path.isdir(car_path):
            print(RED("Car not found: {}".format(car_path)))
            return False

        existing = _load_cars()
        if any(c["ac_model"] == model_id for c in existing):
            print(YELLOW("Already registered: {}".format(model_id)))
            return True

        ui = read_ui_car(car_path)
        if not ui:
            print(RED("Could not read ui_car.json for {}".format(model_id)))
            if not auto:
                return False
            ui = {}

        name    = ui.get("name", model_id)
        brand   = ui.get("brand", "")
        desc    = ui.get("description", "")
        specs   = ui.get("specs", {})
        bhp     = parse_bhp(specs.get("bhp", "0"))
        weight  = parse_weight(specs.get("weight", "0"))
        topspd  = parse_top_speed(specs.get("topspeed", "0"))
        skins   = list_skins(car_path)

        suggested = suggest_scgt_class(ui)
        if not car_class:
            if auto and suggested:
                car_class = suggested
            else:
                car_class = _prompt_class(name, suggested)
                if not car_class:
                    print("Skipped.")
                    return False

        scgt_id = model_id.replace("-", "_").lower()

        entry = {
            "id": scgt_id,
            "display_name": name,
            "manufacturer": brand,
            "year": _guess_year(ui),
            "class": car_class,
            "ac_model": model_id,
            "ac_skin": skins[0] if skins else "default",
            "specs": {
                "power_hp": bhp,
                "weight_kg": weight,
                "top_speed_kph": topspd,
                "drivetrain": _guess_drivetrain(ui),
                "engine": "",
                "downforce": 70,
                "handling": 75,
                "braking": 75,
            },
            "description": desc[:300] if desc else "",
            "mod_search_hint": "Installed from AC content",
        }

        existing.append(entry)
        _save_cars(existing)

        self._copy_car_assets(model_id, scgt_id, car_path, skins)

        print(GREEN("✓ Registered: {} [{}] as {}".format(name, car_class, scgt_id)))
        return True

    def _copy_car_assets(self, model_id: str, scgt_id: str,
                          car_path: str, skins: list) -> None:
        dst_dir = _assets_cars_dir()

        preview = car_preview_path(car_path)
        if preview:
            ext = os.path.splitext(preview)[1]
            dst = os.path.join(dst_dir, "{}_preview{}".format(scgt_id, ext))
            shutil.copy2(preview, dst)
            print(DIM("  → {}".format(dst)))

        badge = car_badge_path(car_path)
        if badge:
            ext = os.path.splitext(badge)[1]
            dst = os.path.join(dst_dir, "{}_badge{}".format(scgt_id, ext))
            shutil.copy2(badge, dst)
            print(DIM("  → {}".format(dst)))

        if skins:
            skin_prev = skin_preview_path(car_path, skins[0])
            if skin_prev:
                ext = os.path.splitext(skin_prev)[1]
                dst = os.path.join(dst_dir, "{}_skin{}".format(scgt_id, ext))
                shutil.copy2(skin_prev, dst)
                print(DIM("  → {}".format(dst)))

    # ── ingest track ──────────────────────────────────────────────────────────

    def cmd_ingest_track(self, track_id: str, layout: str = "",
                          auto: bool = False) -> bool:
        if not self._require_ac():
            return False

        tracks_dir = os.path.join(self.ac_path, "content", "tracks")
        track_path = os.path.join(tracks_dir, track_id)
        if not os.path.isdir(track_path):
            print(RED("Track not found: {}".format(track_path)))
            return False

        existing = _load_tracks()
        if any(t["ac_track"] == track_id and t.get("ac_config","") == layout
               for t in existing):
            print(YELLOW("Already registered: {}/{}".format(track_id, layout)))
            return True

        ui = read_ui_track(track_path, layout)
        if not ui:
            print(RED("Could not read ui_track.json for {}".format(track_id)))
            if not auto:
                return False
            ui = {}

        name    = ui.get("name", track_id)
        city    = ui.get("city", "")
        country = ui.get("country", "")
        desc    = ui.get("description", "")
        length  = parse_track_length(ui)
        corners = _parse_int(ui.get("corners", ui.get("pitboxes", "0")))

        location = "{}, {}".format(city, country) if city and country else (city or country or "")

        scgt_id = "{}_{}".format(track_id, layout).strip("_").replace("-", "_").lower()
        display  = "{} — {}".format(name, layout) if layout else name

        entry = {
            "id": scgt_id,
            "display_name": display,
            "full_name": display,
            "location": location,
            "country": country,
            "length_km": length,
            "corners": corners,
            "ac_track": track_id,
            "ac_config": layout,
            "laps_default": _suggest_laps(length),
            "description": desc[:400] if desc else "",
            "image": "{}_map.png".format(scgt_id),
        }

        existing.append(entry)
        _save_tracks(existing)

        self._copy_track_assets(track_id, layout, scgt_id, track_path)

        print(GREEN("✓ Registered track: {} as {}".format(display, scgt_id)))
        return True

    def _copy_track_assets(self, track_id: str, layout: str,
                            scgt_id: str, track_path: str) -> None:
        dst_dir = _assets_tracks_dir()
        outline = track_outline_path(track_path, layout)
        if outline:
            dst = os.path.join(dst_dir, "{}_map.png".format(scgt_id))
            shutil.copy2(outline, dst)
            print(DIM("  → {}".format(dst)))

    # ── ingest all ────────────────────────────────────────────────────────────

    def cmd_ingest_all(self, auto_class: bool = False) -> None:
        if not self._require_ac():
            return

        registered_models = {c["ac_model"] for c in _load_cars()}
        registered_tracks = {(t["ac_track"], t.get("ac_config","")) for t in _load_tracks()}

        ac_cars = list_ac_cars(self.ac_path)
        new_cars = [c for c in ac_cars if c["model_id"] not in registered_models]

        ac_tracks = list_ac_tracks(self.ac_path)
        new_tracks = [t for t in ac_tracks
                      if (t["ac_track"], t["ac_config"]) not in registered_tracks]

        print(BOLD("\n── Ingest All ───────────────────────────────────────"))
        print("New cars to process:   {}".format(CYAN(str(len(new_cars)))))
        print("New tracks to process: {}".format(CYAN(str(len(new_tracks)))))

        if not new_cars and not new_tracks:
            print(GREEN("\nEverything is already registered."))
            return

        _confirm_or_exit("Proceed with ingesting all new content?")

        for car in new_cars:
            ui = car["ui"] or {}
            suggested = suggest_scgt_class(ui)
            car_class = suggested if auto_class else _prompt_class(
                ui.get("name", car["model_id"]), suggested
            )
            if car_class:
                self.cmd_ingest_car(car["model_id"], car_class=car_class, auto=True)
            else:
                print(DIM("  Skipped: {}".format(car["model_id"])))

        for track in new_tracks:
            self.cmd_ingest_track(track["track_id"], track["ac_config"], auto=True)

    # ── assets sync ───────────────────────────────────────────────────────────

    def cmd_assets_sync(self) -> None:
        if not self._require_ac():
            return

        cars = _load_cars()
        tracks = _load_tracks()

        print(BOLD("\n── Syncing Art Assets ───────────────────────────────\n"))
        cars_dir = os.path.join(self.ac_path, "content", "cars")

        copied = 0
        for car in cars:
            model_id = car["ac_model"]
            scgt_id  = car["id"]
            car_path = os.path.join(cars_dir, model_id)
            if not os.path.isdir(car_path):
                continue
            skins = list_skins(car_path)
            n_before = copied
            self._copy_car_assets(model_id, scgt_id, car_path, skins)
            if copied > n_before:
                print("  {} {}".format(CYAN("car"), car["display_name"]))

        tracks_dir = os.path.join(self.ac_path, "content", "tracks")
        for track in tracks:
            track_path = os.path.join(tracks_dir, track["ac_track"])
            if not os.path.isdir(track_path):
                continue
            self._copy_track_assets(
                track["ac_track"], track.get("ac_config",""),
                track["id"], track_path
            )

        print(GREEN("\nAsset sync complete."))

    def cmd_assets_car(self, scgt_id_or_model: str) -> None:
        if not self._require_ac():
            return
        cars = _load_cars()
        car = next((c for c in cars
                    if c["id"] == scgt_id_or_model or c["ac_model"] == scgt_id_or_model), None)
        if not car:
            print(RED("Car not registered: {}".format(scgt_id_or_model)))
            return
        car_path = os.path.join(self.ac_path, "content", "cars", car["ac_model"])
        skins = list_skins(car_path)
        self._copy_car_assets(car["ac_model"], car["id"], car_path, skins)
        print(GREEN("Assets synced for {}".format(car["display_name"])))

    def cmd_assets_track(self, scgt_id_or_ac_id: str) -> None:
        if not self._require_ac():
            return
        tracks = _load_tracks()
        track = next((t for t in tracks
                      if t["id"] == scgt_id_or_ac_id or t["ac_track"] == scgt_id_or_ac_id), None)
        if not track:
            print(RED("Track not registered: {}".format(scgt_id_or_ac_id)))
            return
        track_path = os.path.join(self.ac_path, "content", "tracks", track["ac_track"])
        self._copy_track_assets(track["ac_track"], track.get("ac_config",""),
                                 track["id"], track_path)
        print(GREEN("Assets synced for {}".format(track["display_name"])))

    # ── interactive ───────────────────────────────────────────────────────────

    def cmd_interactive(self) -> None:
        while True:
            print(BOLD("\n── SCGT Content Tool ────────────────────────────────"))
            if self.ac_path:
                print("AC: " + GREEN(self.ac_path))
            else:
                print("AC: " + RED("Not found — set path in SCGT Options"))
            print()
            print("  1  Status overview")
            print("  2  Scan cars")
            print("  3  Scan tracks")
            print("  4  Ingest a car by AC model ID")
            print("  5  Ingest a track by AC track ID")
            print("  6  Ingest all unregistered content")
            print("  7  Sync art assets")
            print("  q  Quit")
            print()
            choice = input("Choice: ").strip().lower()

            if choice == "1":
                self.cmd_status()
            elif choice == "2":
                self.cmd_scan_cars()
            elif choice == "3":
                self.cmd_scan_tracks()
            elif choice == "4":
                mid = input("AC model ID (folder name in content/cars/): ").strip()
                if mid:
                    self.cmd_ingest_car(mid)
            elif choice == "5":
                tid = input("AC track ID (folder name in content/tracks/): ").strip()
                layout = input("Layout sub-folder (leave blank for default): ").strip()
                if tid:
                    self.cmd_ingest_track(tid, layout)
            elif choice == "6":
                self.cmd_ingest_all()
            elif choice == "7":
                self.cmd_assets_sync()
            elif choice in ("q", "quit", "exit"):
                break
            else:
                print(YELLOW("Unknown option."))


# ── Prompt helpers ────────────────────────────────────────────────────────────

def _prompt_class(name: str, suggested: str) -> str:
    classes = SCGT_CLASSES
    prompt = "Class for '{}' [{}]: ".format(name, "/".join(classes))
    if suggested:
        prompt = "Class for '{}' [{}] (Enter={}): ".format(name, "/".join(classes), suggested)
    while True:
        val = input(prompt).strip().upper()
        if not val and suggested:
            return suggested
        if val in classes:
            return val
        if val in ("S", "SKIP", ""):
            return ""
        print("  Options: {} or S to skip".format("/".join(classes)))


def _confirm_or_exit(message: str) -> None:
    ans = input("{} [y/N] ".format(message)).strip().lower()
    if ans not in ("y", "yes"):
        print("Aborted.")
        sys.exit(0)


def _guess_year(ui: dict) -> int:
    name = ui.get("name", "") + " " + " ".join(ui.get("tags", []))
    import re
    m = re.search(r"\b(19|20)\d{2}\b", name)
    return int(m.group(0)) if m else 1997


def _guess_drivetrain(ui: dict) -> str:
    tags = [t.lower() for t in ui.get("tags", [])]
    if "awd" in tags or "4wd" in tags:
        return "AWD"
    if "fwd" in tags or "ff" in tags:
        return "FWD"
    return "RWD"


def _suggest_laps(length_km: float) -> int:
    if length_km <= 0:
        return 10
    if length_km > 10:
        return 3
    if length_km > 6:
        return 6
    if length_km > 4:
        return 10
    return 13


def _parse_int(val) -> int:
    try:
        return int(str(val).strip())
    except (ValueError, TypeError):
        return 0


# ── CLI entry point ───────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="SCGT Content Tool — ingest AC cars and tracks",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--ac-path", default="", help="Override AC install path")

    sub = parser.add_subparsers(dest="command")

    sub.add_parser("status", help="Show registration overview")

    scan_p = sub.add_parser("scan", help="List AC content")
    scan_p.add_argument("target", choices=["cars", "tracks"])

    ingest_p = sub.add_parser("ingest", help="Register content")
    ingest_p.add_argument("target", choices=["car", "track", "all"])
    ingest_p.add_argument("id", nargs="?", default="", help="AC model/track ID")
    ingest_p.add_argument("--class", dest="car_class", default="",
                           help="SCGT class (P1/GT1/GT2/GTS/GTU)")
    ingest_p.add_argument("--layout", default="", help="Track layout sub-folder")
    ingest_p.add_argument("--auto-class", action="store_true",
                           help="Accept suggested class without prompting")

    assets_p = sub.add_parser("assets", help="Sync art assets from AC")
    assets_p.add_argument("target", choices=["sync", "car", "track"])
    assets_p.add_argument("id", nargs="?", default="", help="SCGT ID or AC model/track ID")

    args = parser.parse_args()
    tool = ContentTool(ac_path=args.ac_path)

    if not args.command:
        tool.cmd_interactive()
    elif args.command == "status":
        tool.cmd_status()
    elif args.command == "scan":
        if args.target == "cars":
            tool.cmd_scan_cars()
        else:
            tool.cmd_scan_tracks()
    elif args.command == "ingest":
        if args.target == "all":
            tool.cmd_ingest_all(auto_class=getattr(args, "auto_class", False))
        elif args.target == "car":
            if not args.id:
                parser.error("ingest car requires an AC model ID")
            tool.cmd_ingest_car(args.id, car_class=args.car_class)
        elif args.target == "track":
            if not args.id:
                parser.error("ingest track requires an AC track ID")
            tool.cmd_ingest_track(args.id, layout=args.layout)
    elif args.command == "assets":
        if args.target == "sync":
            tool.cmd_assets_sync()
        elif args.target == "car":
            if not args.id:
                parser.error("assets car requires an ID")
            tool.cmd_assets_car(args.id)
        elif args.target == "track":
            if not args.id:
                parser.error("assets track requires an ID")
            tool.cmd_assets_track(args.id)


if __name__ == "__main__":
    main()
