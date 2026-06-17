"""
Build-time configuration flags for SCGT.

To create a licensed "base pack" build:
  1. Set BUNDLE_MODS = True here.
  2. Populate bundled_content/cars/<ac_model>/ and
     bundled_content/tracks/<ac_track>/ with the licensed mod files.
  3. Mark the included cars/tracks with "bundled": true in cars.json / tracks.json.
  4. Run: python tools/install_bundled_content.py --verify
  5. Build the installer — PyInstaller will pick up bundled_content/.

In the open-source repo BUNDLE_MODS stays False and bundled_content/ is empty
(or absent).  Users source their own mods from RaceDepartment / Overtake.gg.
"""
import os

BUNDLE_MODS: bool = False

_SCGT_ROOT = os.path.dirname(os.path.abspath(__file__))

# Directory that holds licensed mod files in built distributions
BUNDLED_CONTENT_DIR: str = os.path.join(_SCGT_ROOT, "bundled_content")
