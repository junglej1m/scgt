# Sports Car GT — Product Owner Guide

This is an internal reference for the person directing this product, not a
player-facing manual. It covers what the product is, how it's built, what
state it's in, where the real complexity/risk lives, and how to operate the
tools that maintain its data. (Player-facing instructions live in the
in-app Setup Wizard and Content Guide screens — don't duplicate them here.)

## 1. What this product is

A standalone desktop game, "Sports Car GT," that reskins **Assetto Corsa**
as its physics/rendering engine via an external launcher. The player never
sees AC's own UI — SCGT owns the entire front-end (menus, car/track select,
race setup, results) and drives AC headlessly in the background, the same
pattern real licensed AC-based games use.

Core hook: a **1995–2000 season-year mechanic**. The player picks a season
year; the car/track roster, AI rosters, and championship structure are
filtered to what was realistically active that year (`core/roster.py`,
`active_years` field on every car/track). This is the product's main
differentiator from "just modded Assetto Corsa."

Five GT/prototype classes: **P1, GT1, GT2, GTS, GTU** — modeled on the real
1999 *Sports Car GT* game's class structure, with a 48-car roster matching
that game's base set as closely as licensing/mod availability allows.

## 2. Architecture at a glance

```
SCGT.py                 entry point → core/screen_manager.py (stack-based screen nav)
screens/                all UI: menus, car/track select, race config, race monitor, results
core/                   domain logic: settings, roster, championship, save data, engine abstraction
engines/ac/              the one concrete engine implementation (Assetto Corsa)
engines/nfs/             stub — placeholder for a hypothetical second engine, not implemented
tools/                   offline data-maintenance scripts (run from a terminal, not in-game)
data/                    the actual content: cars.json, tracks.json, championship.json, ai_drivers.json
ui/                      pygame rendering helpers (theme, fonts, widgets, transitions, sfx)
tests/                   pytest suite, 69 tests as of this writing
```

`core/base_engine.py` defines an engine-agnostic contract (`BaseEngine`,
`RaceConfig`, `CarEntry`, `RaceResult`, etc.). Only `engines/ac/` actually
implements it today; `engines/nfs/` is an empty stub. **If "multi-engine"
support is ever a real roadmap item, that's the seam — right now it's
unused abstraction, not a delivered feature.**

### The AC integration, concretely
- `engines/ac/ac_detector.py` — locates the AC install (Steam path probing).
- `engines/ac/race_ini_writer.py` — writes AC's `race.ini` from a `RaceConfig`.
- `engines/ac/content_validator.py` — checks required car/track mods are installed before letting a race start.
- `engines/ac/process_monitor.py` — launches/tracks the AC process.
- `engines/ac/result_reader.py` — parses AC's race-out results back into `RaceResult`.
- `ac_plugin/` — a Python plugin installed *into* AC itself (`scgt_bridge`) that captures live telemetry/results AC doesn't expose any other way. This is the one piece of the system that runs inside a third-party process, which is why `tools/ac_metadata.py` and the setup wizard's "Install Plugin" step exist — it has to be installed and kept in sync separately from the rest of the app.

This is the architectural risk concentration: anything AC changes about its
own file formats, plugin API, or install layout breaks SCGT at this layer
first.

## 3. Content pipeline (this is where most ongoing work will land)

Cars and tracks are **not licensed assets** — they're community mods the
player sources themselves (RaceDepartment / Overtake.gg), unless
`config.py`'s `BUNDLE_MODS` flag is turned on for a licensed "base pack"
build (currently `False` — open-source/unbundled mode).

Three offline tools maintain `data/cars.json`, all run as
`python tools/<name>.py` from the repo root:

- **`perf_model.py`** — generates the *display* performance stats (acceleration, top speed, handling bars shown in car select) from each car's real specs. Cosmetic/UX only — does not affect actual race physics (AC's own physics files do that).
- **`bop_model.py`** *(added this session)* — the real-world Balance of Power model. Rates every car's honest power-to-weight from `specs`, finds each class's median pace, and assigns ballast (kg, capped 120) and/or a power restrictor (%, capped 12%) to any car exceeding that median by more than 5%. Writes a `bop` block into `cars.json` via `--apply`. Cars are never buffed — only dominant outliers are reined in, mirroring real GT3/GTE BoP commission practice. This now feeds directly into race setup: AI grids are mixed-model within a class, and each car's ballast/restrictor lands in `race.ini`.
- **`content_tool.py`** / **`fetch_assets.py`** / **`install_bundled_content.py`** / **`generate_sounds.py`** — content-acquisition/packaging helpers, mainly relevant to producing a `BUNDLE_MODS=True` licensed build.

**Operationally**: any time car specs in `cars.json` are hand-edited, both
`perf_model.py --apply` and `bop_model.py --apply` should be re-run, or the
displayed stats and BoP numbers go stale relative to the underlying specs.
Neither runs automatically — there's no CI hook enforcing this yet.

## 4. Current state / what's actually done vs. assumed

- ✅ Full screen flow: intro → main menu → car/track select → race config → pre-race content check → AC launch → race monitor → results → championship.
- ✅ Season-year filtering, BoP, mixed-car-class grids, championship points/standings, save persistence (`core/save_manager.py`).
- ✅ First-run setup wizard with AC auto-detect, plugin install, content-completeness check, and a guided install flow for missing mods.
- ✅ 69 passing pytest tests covering BoP math, championship points, race.ini writing, AC metadata parsing, result reading, and the new mixed-grid wiring — but **no UI/visual test coverage**; screen correctness is verified by manual play, not automated.
- ⚠️ `engines/nfs/` is a non-functional stub — don't represent multi-engine support as shipped.
- ⚠️ Two AC-path manual-entry bugs were just fixed (textbox/button hit-rects had drifted out of sync with where they're drawn, in both the setup wizard and Options screen) — worth a regression pass on any other hand-rolled (non-`Button`-class) clickable UI, since this is an easy class of bug to reintroduce. `ui/widgets.py`'s `Button` stores its rect once and reuses it for both draw and hit-test; anywhere that pattern isn't used is a future bug risk.
- ⚠️ `data/ai_drivers.json` had zero P1-class driver names until this session (added 10); worth spot-checking other classes for similarly thin AI driver pools.

## 5. Where to look for what

| Question | File |
|---|---|
| "What cars/tracks exist and when were they active?" | `data/cars.json`, `data/tracks.json` |
| "How is the season-year filter applied?" | `core/roster.py` |
| "How does a race actually get configured and launched?" | `screens/race_config_screen.py` → `core/base_engine.py` → `engines/ac/*` |
| "How are results parsed and standings updated?" | `engines/ac/result_reader.py`, `core/championship.py` |
| "How is BoP computed?" | `tools/bop_model.py` (run with no flags for a human-readable report) |
| "Where do user settings/save data live on disk?" | `core/settings.py`, `core/save_manager.py` |
| "What's a known content gap for a given season?" | `python tools/bop_model.py` / `screens/content_guide_screen.py` logic |

## 6. Running things

```bash
# full test suite
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy python -m pytest -q

# BoP audit report (read-only)
python tools/bop_model.py

# write BoP data into cars.json after any spec change
python tools/bop_model.py --apply
python tools/perf_model.py --apply
```
