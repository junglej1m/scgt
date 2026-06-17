"""
Install bundled mod content into Assetto Corsa's content directory.

Used by:
  - SetupWizardScreen (Step 3) when config.BUNDLE_MODS is True
  - CLI: python tools/install_bundled_content.py [--verify] [--ac-path PATH]

The "bundled_content" tree ships inside the SCGT distribution for licensed
builds.  Each subfolder mirrors the AC content structure:

  bundled_content/
    cars/
      <ac_model_id>/      ← complete AC car folder
    tracks/
      <ac_track_id>/      ← complete AC track folder

Content is only installed when config.BUNDLE_MODS is True.
"""

import json
import os
import shutil
import sys
from typing import Callable, List, Optional, Tuple

# Allow running as a script from any working directory
_TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
_SCGT_ROOT = os.path.dirname(_TOOLS_DIR)
if _SCGT_ROOT not in sys.path:
    sys.path.insert(0, _SCGT_ROOT)

import config as cfg


# ── Data helpers ──────────────────────────────────────────────────────────────

def _load_json(name: str) -> list:
    path = os.path.join(_SCGT_ROOT, "data", name)
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def get_bundled_cars() -> List[dict]:
    """Return car entries marked bundled: true in cars.json."""
    return [c for c in _load_json("cars.json") if c.get("bundled")]


def get_bundled_tracks() -> List[dict]:
    """Return track entries marked bundled: true in tracks.json."""
    return [t for t in _load_json("tracks.json") if t.get("bundled")]


# ── Installation ──────────────────────────────────────────────────────────────

def install_bundled_content(
    ac_install_path: str,
    progress_cb: Optional[Callable[[str, int, int], None]] = None,
) -> Tuple[int, List[str]]:
    """
    Copy bundled cars and tracks into AC's content directory.

    progress_cb(label, current, total) is called before each item is processed.
    Returns (installed_count, error_list).
    Skips items already present in AC (checks directory existence).
    """
    if not cfg.BUNDLE_MODS:
        return 0, []

    bundled_cars   = get_bundled_cars()
    bundled_tracks = get_bundled_tracks()

    jobs = (
        [("cars",   c["ac_model"], c["display_name"]) for c in bundled_cars] +
        [("tracks", t["ac_track"], t["display_name"]) for t in bundled_tracks]
    )

    installed = 0
    errors: List[str] = []
    total = len(jobs)

    for i, (content_type, item_id, display_name) in enumerate(jobs):
        if progress_cb:
            progress_cb(display_name, i, total)

        src = os.path.join(cfg.BUNDLED_CONTENT_DIR, content_type, item_id)
        dst = os.path.join(ac_install_path, "content", content_type, item_id)

        if not os.path.isdir(src):
            errors.append("Bundled source not found: {}/{}".format(content_type, item_id))
            continue

        if os.path.isdir(dst):
            installed += 1  # already present — count it
            continue

        try:
            shutil.copytree(src, dst)
            installed += 1
        except OSError as e:
            errors.append("Failed to install {}: {}".format(item_id, str(e)))

    if progress_cb:
        progress_cb("Done", total, total)

    return installed, errors


def bundled_status(ac_install_path: str) -> Tuple[int, int]:
    """Return (installed_count, total_bundled) for quick status display."""
    if not cfg.BUNDLE_MODS:
        return 0, 0

    cars_dir   = os.path.join(ac_install_path, "content", "cars")
    tracks_dir = os.path.join(ac_install_path, "content", "tracks")

    bundled_cars   = get_bundled_cars()
    bundled_tracks = get_bundled_tracks()
    total = len(bundled_cars) + len(bundled_tracks)

    installed = sum(
        1 for c in bundled_cars
        if os.path.isdir(os.path.join(cars_dir, c["ac_model"]))
    ) + sum(
        1 for t in bundled_tracks
        if os.path.isdir(os.path.join(tracks_dir, t["ac_track"]))
    )
    return installed, total


def verify_bundled_sources() -> List[str]:
    """
    Check that every bundled item has a source folder in bundled_content/.
    Returns list of missing paths (empty = all good).
    """
    missing = []
    for car in get_bundled_cars():
        p = os.path.join(cfg.BUNDLED_CONTENT_DIR, "cars", car["ac_model"])
        if not os.path.isdir(p):
            missing.append(p)
    for track in get_bundled_tracks():
        p = os.path.join(cfg.BUNDLED_CONTENT_DIR, "tracks", track["ac_track"])
        if not os.path.isdir(p):
            missing.append(p)
    return missing


# ── CLI ───────────────────────────────────────────────────────────────────────

def _cli_main() -> None:
    import argparse
    from engines.ac.ac_detector import find_ac_install

    parser = argparse.ArgumentParser(
        description="Install bundled SCGT content mods into Assetto Corsa."
    )
    parser.add_argument("--ac-path", help="Override AC install path")
    parser.add_argument("--verify",  action="store_true",
                        help="Check source files only, do not install")
    parser.add_argument("--dry-run", action="store_true",
                        help="Show what would be installed without copying")
    args = parser.parse_args()

    if not cfg.BUNDLE_MODS:
        print("BUNDLE_MODS is False in config.py — nothing to install.")
        print("Set BUNDLE_MODS = True to enable bundled content.")
        return

    ac_path = args.ac_path or find_ac_install()
    if not ac_path:
        print("ERROR: Assetto Corsa not found. Use --ac-path to specify.")
        sys.exit(1)

    print("AC install: {}".format(ac_path))
    print("Bundled content dir: {}".format(cfg.BUNDLED_CONTENT_DIR))
    print()

    if args.verify:
        missing = verify_bundled_sources()
        if missing:
            print("MISSING source folders ({}):\n".format(len(missing)))
            for m in missing:
                print("  ✗  {}".format(m))
            sys.exit(1)
        else:
            cars   = get_bundled_cars()
            tracks = get_bundled_tracks()
            print("✓  All {} bundled items have source folders.".format(
                len(cars) + len(tracks)))
        return

    if args.dry_run:
        print("DRY RUN — nothing will be copied.\n")
        for car in get_bundled_cars():
            src = os.path.join(cfg.BUNDLED_CONTENT_DIR, "cars", car["ac_model"])
            dst = os.path.join(ac_path, "content", "cars", car["ac_model"])
            status = "EXISTS" if os.path.isdir(dst) else ("SRC MISSING" if not os.path.isdir(src) else "WILL COPY")
            print("  [{}] {} ({})".format(status, car["display_name"], car["ac_model"]))
        for track in get_bundled_tracks():
            src = os.path.join(cfg.BUNDLED_CONTENT_DIR, "tracks", track["ac_track"])
            dst = os.path.join(ac_path, "content", "tracks", track["ac_track"])
            status = "EXISTS" if os.path.isdir(dst) else ("SRC MISSING" if not os.path.isdir(src) else "WILL COPY")
            print("  [{}] {} ({})".format(status, track["display_name"], track["ac_track"]))
        return

    def _progress(label, current, total):
        print("  [{}/{}] {}".format(current + 1, total, label))

    installed, errors = install_bundled_content(ac_path, progress_cb=_progress)

    print()
    if errors:
        print("Errors:")
        for e in errors:
            print("  ✗  {}".format(e))
    print("Installed {}/{} bundled items.".format(
        installed, len(get_bundled_cars()) + len(get_bundled_tracks())))


if __name__ == "__main__":
    _cli_main()
