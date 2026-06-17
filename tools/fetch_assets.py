"""
Download free, redistributable assets SCGT needs at build time:
  - Orbitron font (Google Fonts, OFL-1.1 licensed) → assets/fonts/scgt_main.ttf

Run once before packaging:
    python tools/fetch_assets.py

Safe to re-run: existing files are left untouched unless --force is passed.
The UI falls back to system fonts if these are missing, so this step is
optional for local development — only required for a polished build.
"""
import argparse
import os
import sys
import urllib.error
import urllib.request

_TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
_SCGT_ROOT = os.path.dirname(_TOOLS_DIR)
_FONTS_DIR = os.path.join(_SCGT_ROOT, "assets", "fonts")

# Orbitron variable font, OFL-1.1 licensed, served from Google's public
# fonts repository on GitHub.
_FONTS = {
    "scgt_main.ttf": (
        "https://raw.githubusercontent.com/google/fonts/main/ofl/orbitron/"
        "Orbitron%5Bwght%5D.ttf"
    ),
}


def _download(url: str, dest: str) -> bool:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "SCGT-asset-fetch/1.0"})
        with urllib.request.urlopen(req, timeout=20) as resp, open(dest, "wb") as f:
            f.write(resp.read())
        return True
    except (urllib.error.URLError, OSError) as e:
        print("  FAILED: {} ({})".format(url, e))
        return False


def fetch_fonts(force: bool = False) -> int:
    os.makedirs(_FONTS_DIR, exist_ok=True)
    fetched = 0
    for filename, url in _FONTS.items():
        dest = os.path.join(_FONTS_DIR, filename)
        if os.path.isfile(dest) and not force:
            print("  skip (exists): {}".format(filename))
            continue
        print("  downloading: {}".format(filename))
        if _download(url, dest):
            print("  OK: {}".format(filename))
            fetched += 1
    return fetched


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch build-time assets for SCGT.")
    parser.add_argument("--force", action="store_true",
                        help="Re-download even if files already exist")
    args = parser.parse_args()

    print("Fetching fonts into {}".format(_FONTS_DIR))
    fetched = fetch_fonts(force=args.force)
    print("\n{} file(s) fetched.".format(fetched))
    if fetched == 0:
        print("(Nothing to do, or network unavailable — UI will fall back "
              "to system fonts if assets/fonts/scgt_main.ttf is missing.)")


if __name__ == "__main__":
    main()
