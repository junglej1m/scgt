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

Three domain modules sit between the data and the screens and are worth
knowing about:
- `core/grid.py` — the single grid builder used by both quick races and
  championship rounds. Filters the roster to the season year, computes
  **season-relative** BoP for the field, assembles a **multi-class** grid
  across a round's declared classes, assigns AI drivers per class, and can
  restrict the field to cars the player actually owns (`available_models`).
- `core/bop.py` — the BoP math (shared with `tools/bop_model.py`).
  `compute_field()` balances exactly the cars in a given field.
- `core/content.py` — the curated *starter set*, mod-acquisition search
  links, and "what does this championship require?" queries.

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
- **`bop_model.py`** — the offline Balance of Power audit/CLI. The math now
  lives in `core/bop.py`; this tool reports the all-roster view and `--apply`
  writes a frozen `bop` block into `cars.json` as a cache/record. **At
  runtime BoP is computed season-relative** (`core/grid.py` calls
  `core.bop.compute_field` on the actual season-year field), so the balance
  reflects who is racing that year, not the all-time roster. Cars are never
  buffed — only dominant outliers are reined in. Ballast/restrictor flow into
  `race.ini` per car.
- **`content_tool.py`** / **`fetch_assets.py`** / **`install_bundled_content.py`** / **`generate_sounds.py`** — content-acquisition/packaging helpers, mainly relevant to producing a `BUNDLE_MODS=True` licensed build.

**Operationally**: any time car specs in `cars.json` are hand-edited, both
`perf_model.py --apply` and `bop_model.py --apply` should be re-run, or the
displayed stats and BoP numbers go stale relative to the underlying specs.
Neither runs automatically — there's no CI hook enforcing this yet.

## 4. Current state / what's actually done vs. assumed

- ✅ Full quick-race flow: main menu → car/track select → race config → pre-race content check → AC launch → race monitor → results.
- ✅ **Championship campaign is now fully wired** (previously the data layer existed but nothing in the screen flow used it). Flow: championship select → pick car (season year locked to the championship's era) → **Championship Hub** (`screens/championship_hub_screen.py`) showing the calendar + live per-class standings → race the next round (multi-class field from the round's declared classes) → results recorded **per class** → hub advances the season → repeat to a final standings. Seasons save/resume per championship (slot 0); selecting a championship with an existing save resumes it.
- ✅ **Per-class scoring**: in a multi-class race the class winner gets full points even if mid-pack overall (`core/championship.py`); standings are partitioned by class and each championship uses its own `points_table`.
- ✅ Season-relative BoP, multi-class grids, season-year filtering, save persistence (`core/save_manager.py`).
- ✅ **Starter Cup** (`starter_cup` in `championship.json`): a short, recommended first season on base-AC tracks using a curated starter set, plus an `available_models` filter so a race fields only cars the player owns — the lowest-friction path to a first race.
- ✅ First-run setup wizard with AC auto-detect, plugin install, content-completeness check, and a guided install flow for missing mods.
- ✅ 89 passing pytest tests, including BoP math, **season-relative grid building** (`test_grid.py`), **end-to-end championship scoring** (`test_championship_flow.py`), content/starter helpers (`test_content.py`), and **headless screen smoke tests** (`test_screens_smoke.py`) that construct/render the screens and drive a championship round. Visual polish is still verified by manual play.
- ⚠️ `engines/nfs/` is a non-functional stub — don't represent multi-engine support as shipped.
- ⚠️ AC result parsing (`result_reader.py` + the `scgt_bridge` plugin) is still verified by reasoning, not against a live AC install. The plugin's per-car `total_time_ms` is wall-clock-since-start, so AI classification order should be re-verified on real hardware.

### Roster/class changes this session (re-run the tools after any further spec edits)
- Ferrari F40 LM power corrected 700 → 600 hp (was the worst BoP outlier).
- Honda NSX moved GTU → GT2 (where it historically raced; removed the GTU class's incoherent top end).
- Lotus Elise "GT1" renamed "Lotus Elise Sport" (it models the road-based car, not the real 600 hp Elise GT1).
- `data/ai_drivers.json` expanded/cleaned to ~12–14 real period drivers per class (fixed "Gordon Murray" the designer and the truncated "Hans-Joachim").
- Class counts: P1 12, GT1 12, GT2 9, GTS 7, GTU 8 (48 total).

## 5. Where to look for what

| Question | File |
|---|---|
| "What cars/tracks exist and when were they active?" | `data/cars.json`, `data/tracks.json` |
| "How is the season-year filter applied?" | `core/roster.py` |
| "How does a race actually get configured and launched?" | `screens/race_config_screen.py` → `core/grid.py` → `core/base_engine.py` → `engines/ac/*` |
| "How is the grid (player + AI, multi-class, BoP) built?" | `core/grid.py` |
| "How does a championship season run?" | `screens/championship_hub_screen.py` → `core/championship.py` |
| "How are results parsed and standings updated (per class)?" | `engines/ac/result_reader.py`, `core/championship.py` |
| "How is BoP computed?" | `core/bop.py` (runtime, season-relative); `tools/bop_model.py` (offline report/cache) |
| "What's the starter set / how do I reduce first-race friction?" | `core/content.py`, `starter_cup` in `data/championship.json` |
| "Where do user settings/save data live on disk?" | `core/settings.py`, `core/save_manager.py` |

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
