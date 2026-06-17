# Sports Car GT

A standalone "Sports Car GT" clone built on **Assetto Corsa** as its
physics/rendering engine. SCGT owns the entire front-end (menus, car/track
select, race setup, results, championships) and drives AC headlessly in
the background — players never see AC's own UI.

The headline feature is a **1995–2000 season-year mechanic**: pick a
season year and the car/track roster, AI rosters, and championship
structure are filtered to what was realistically active that year. The
48-car roster spans five GT/prototype classes — **P1, GT1, GT2, GTS,
GTU** — modeled on the real 1999 *Sports Car GT* game's class structure.

For an architecture overview, the content-maintenance pipeline, and known
gaps, see [`docs/PRODUCT_OWNER_GUIDE.md`](docs/PRODUCT_OWNER_GUIDE.md).

## Requirements

- Python 3.9+
- Assetto Corsa, installed via Steam
- GT/prototype car and track mods sourced from RaceDepartment / Overtake.gg
  (this repo ships no licensed content — see `config.py` for the optional
  licensed "base pack" build path)

```bash
pip install -r requirements.txt
python SCGT.py
```

On first run, the in-app Setup Wizard locates your AC install, installs
the SCGT telemetry bridge plugin into AC, and checks which car/track mods
you already have.

## Running tests

```bash
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy python -m pytest -q
```

## Building a distributable

```bash
build.bat   # Windows: installs deps, fetches build-time assets, runs PyInstaller
```
