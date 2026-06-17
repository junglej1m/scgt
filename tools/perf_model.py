"""Physics-grounded performance model for SCGT cars.

The car-select spec sheet shows four 0-100 bars (power, downforce, handling,
braking) plus a top speed figure. Power and weight are *researched* physical
inputs, but downforce / handling / braking / top-speed were originally
eyeballed per car, which made them inconsistent across the roster (identical
top speeds regardless of power or drag, handling numbers that rewarded
"agility" in one car and "grip" in another, etc.).

This module rates every car on the *same* physical basis. From a car's
physical inputs — power, weight, class, year, drivetrain, aspiration — it
derives a consistent performance profile:

    * power_to_weight   (hp / tonne)         — the single most objective metric
    * accel_0_100_s     (seconds)            — traction/power limited estimate
    * top_speed_kph     (km/h)               — cube-root power-vs-drag model
    * downforce / handling / braking (0-100) — display stats, grip-based

These stats are *display only* — the actual driving physics come from the
Assetto Corsa mod. The point here is a spec sheet that doesn't lie and that
orders cars the way a stopwatch would.

Usage:
    python tools/perf_model.py                 # audit report (current vs model)
    python tools/perf_model.py --car <id>      # detail for one car
    python tools/perf_model.py --csv out.csv   # dump full table
    python tools/perf_model.py --apply         # rewrite cars.json with model stats

The calibration constants below are grouped and commented so the whole model
can be re-tuned in one place. Calibration anchors are real late-'90s sports
car reference points (Toyota GT-One ~340 km/h, McLaren F1 GTR ~325 km/h, a
GT2 911 ~3.8 s to 100, a Lotus Elise ~220 km/h, etc.).
"""

import argparse
import json
import os
import sys
from dataclasses import dataclass, asdict
from typing import List, Optional

_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CARS_PATH = os.path.join(_HERE, "data", "cars.json")

# Season window the roster is built around (see core/settings.py).
ERA_MIN_YEAR = 1995
ERA_MAX_YEAR = 2000

# Classes ordered fastest -> slowest, used for ordering and outlier checks.
CLASSES = ["P1", "GT1", "GT2", "GTS", "GTU"]


# ---------------------------------------------------------------------------
# Calibration constants
# ---------------------------------------------------------------------------
# Every per-class dict is keyed by class id. Numbers are deliberately plain so
# the whole model can be retuned here without touching the logic below.

# Baseline aerodynamic downforce rating (0-100) by class, before era bonus.
_DF_BASE = {"P1": 90.0, "GT1": 84.0, "GT2": 74.0, "GTS": 70.0, "GTU": 56.0}
# Hard ceiling on the downforce rating per class (a GTU car never out-pushes a
# prototype no matter the year).
_DF_MAX = {"P1": 99.0, "GT1": 93.0, "GT2": 82.0, "GTS": 82.0, "GTU": 68.0}
# Aero tech improved across the window; downforce gains this much per year.
_DF_PER_YEAR = 1.2

# Peak mechanical (tyre-only) grip in g grew as compounds improved 1995 -> 2000.
_MECH_GRIP_1995 = 1.30
_MECH_GRIP_PER_YEAR = 0.032  # -> ~1.46 g by 2000
# Class tyre-quality modifier (factory prototypes ran the softest rubber).
_TYRE_CLASS = {"P1": 0.10, "GT1": 0.07, "GT2": 0.03, "GTS": 0.00, "GTU": -0.03}
# Drivetrain effect on usable cornering grip / balance.
_DRIVETRAIN_GRIP = {"RWD": 0.0, "AWD": 0.02, "FWD": -0.04}

# How much lateral g a fully-loaded aero package adds, by class, at a
# representative fast corner. downforce_rating/100 scales this.
_AERO_MAX_G = {"P1": 1.75, "GT1": 1.20, "GT2": 0.65, "GTS": 0.55, "GTU": 0.30}

# Agility: a lighter car changes direction faster and carries more speed
# through transitions, so "handling" is more than peak grip. We add a
# g-equivalent agility term relative to a 1000 kg baseline (a 700 kg Lotus
# gains, a 1300 kg Viper loses). Braking benefits less from low mass (it is
# mostly tyre/aero limited) so it gets a smaller weight.
_AGILITY_REF_KG = 1000.0
_AGILITY_W = 0.80
_BRAKE_AGILITY_W = 0.35

# Brake-system effectiveness multiplier on tyre grip (carbon vs steel discs).
_BRAKE_TECH = {"P1": 1.08, "GT1": 1.05, "GT2": 0.99, "GTS": 0.97, "GTU": 0.95}

# Relative drag-area (Cd*A proxy) by class with zero downforce. Lower = slipper.
_DRAG_BASE = {"P1": 0.62, "GT1": 0.72, "GT2": 0.80, "GTS": 0.92, "GTU": 0.95}
# Extra drag incurred per unit of downforce rating, by class.
_DRAG_FROM_DF = {"P1": 0.50, "GT1": 0.45, "GT2": 0.35, "GTS": 0.35, "GTU": 0.25}
# Top-speed constant, calibrated so a 600 hp P1 at full downforce ~ 340 km/h.
_TOPSPEED_K = 39.2

# 0-100 km/h model: t = A * (hp/tonne)^-B, fitted to ~2.8 s @ 700 hp/t and
# ~4.9 s @ 270 hp/t. FWD adds a traction penalty; everything is floored at a
# slick-tyre-realistic minimum.
_ACCEL_A = 131.9
_ACCEL_B = 0.588
_ACCEL_FWD_PENALTY = 0.30
_ACCEL_MIN_S = 2.5

# Absolute-mode mapping anchors: (physical_low, physical_high) ->
# (stat_low, stat_high). Values outside the physical range are clamped.
# In absolute mode a stat means the same thing on any car's card.
_HANDLING_ANCHOR = (1.40, 3.35, 50.0, 99.0)   # handling metric (g-equiv) -> stat
_BRAKING_ANCHOR = (1.35, 2.55, 50.0, 99.0)    # braking metric (g-equiv) -> stat
_STAT_FLOOR = 44.0
_STAT_CEIL = 99.0

# Class-relative mode bands: each class's cars are spread across its own band
# so the bars stay informative when shopping *within* a class (a "best GTU"
# reads near the top of the GTU band). Loosely tiered so the hierarchy survives.
_REL_BAND = {
    "P1":  (82.0, 99.0),
    "GT1": (76.0, 96.0),
    "GT2": (66.0, 90.0),
    "GTS": (62.0, 88.0),
    "GTU": (58.0, 92.0),
}


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _map_anchor(value: float, anchor) -> float:
    lo, hi, out_lo, out_hi = anchor
    t = (value - lo) / (hi - lo)
    stat = out_lo + t * (out_hi - out_lo)
    return _clamp(stat, _STAT_FLOOR, _STAT_CEIL)


def aspiration_of(engine: str) -> str:
    """Crude NA/forced-induction classifier from the engine description."""
    e = (engine or "").lower()
    if "turbo" in e or "supercharg" in e or "twin-turbo" in e:
        return "forced"
    return "na"


# ---------------------------------------------------------------------------
# Core model
# ---------------------------------------------------------------------------
@dataclass
class PerformanceProfile:
    car_id: str
    car_class: str
    year: int
    power_hp: int
    weight_kg: int
    power_to_weight: float      # hp / tonne
    accel_0_100_s: float        # seconds
    top_speed_kph: int          # km/h
    downforce: int              # 0-100 display stat
    handling: int               # 0-100 display stat
    braking: int                # 0-100 display stat
    mech_grip_g: float          # intermediate, for the report
    corner_g: float             # peak cornering grip (mechanical + aero)
    brake_g: float              # peak braking deceleration
    df_rating: float            # raw downforce rating (pre-rounding)
    handling_metric: float      # corner_g blended with agility
    brake_metric: float         # brake_g blended with agility

    def as_specs_update(self) -> dict:
        """The subset that gets written back into a car's `specs` block."""
        return {
            "top_speed_kph": self.top_speed_kph,
            "downforce": self.downforce,
            "handling": self.handling,
            "braking": self.braking,
            "power_to_weight": round(self.power_to_weight, 1),
            "accel_0_100s": round(self.accel_0_100_s, 1),
        }


def _era_year(year: int) -> int:
    return int(_clamp(year, ERA_MIN_YEAR, ERA_MAX_YEAR))


def downforce_rating(car_class: str, year: int) -> float:
    base = _DF_BASE[car_class]
    bonus = (_era_year(year) - ERA_MIN_YEAR) * _DF_PER_YEAR
    return _clamp(base + bonus, 0.0, _DF_MAX[car_class])


def mechanical_grip_g(car_class: str, year: int, drivetrain: str) -> float:
    base = _MECH_GRIP_1995 + (_era_year(year) - ERA_MIN_YEAR) * _MECH_GRIP_PER_YEAR
    base += _TYRE_CLASS.get(car_class, 0.0)
    base += _DRIVETRAIN_GRIP.get(drivetrain.upper(), 0.0)
    return base


def top_speed_kph(power_hp: int, car_class: str, df_rating: float) -> float:
    drag = _DRAG_BASE[car_class] * (1.0 + df_rating / 100.0 * _DRAG_FROM_DF[car_class])
    return _TOPSPEED_K * (power_hp / drag) ** (1.0 / 3.0)


def accel_0_100_s(power_to_weight: float, drivetrain: str) -> float:
    t = _ACCEL_A * power_to_weight ** (-_ACCEL_B)
    if drivetrain.upper() == "FWD":
        t += _ACCEL_FWD_PENALTY
    return max(_ACCEL_MIN_S, t)


def compute(car: dict) -> PerformanceProfile:
    specs = car.get("specs", {})
    car_class = car["class"]
    year = int(car.get("year", ERA_MAX_YEAR))
    power = int(specs.get("power_hp", 0))
    weight = int(specs.get("weight_kg", 1))
    drivetrain = specs.get("drivetrain", "RWD")

    ptw = power / (weight / 1000.0) if weight else 0.0

    df = downforce_rating(car_class, year)
    mech = mechanical_grip_g(car_class, year, drivetrain)
    aero_g = df / 100.0 * _AERO_MAX_G[car_class]
    corner_g = mech + aero_g
    brake_g = mech * _BRAKE_TECH[car_class] + aero_g * 0.45

    agility = (_AGILITY_REF_KG / weight) - 1.0 if weight else 0.0
    handling_metric = corner_g + _AGILITY_W * agility
    brake_metric = brake_g + _BRAKE_AGILITY_W * agility

    handling = _map_anchor(handling_metric, _HANDLING_ANCHOR)
    braking = _map_anchor(brake_metric, _BRAKING_ANCHOR)
    vmax = top_speed_kph(power, car_class, df)
    accel = accel_0_100_s(ptw, drivetrain)

    return PerformanceProfile(
        car_id=car["id"],
        car_class=car_class,
        year=year,
        power_hp=power,
        weight_kg=weight,
        power_to_weight=ptw,
        accel_0_100_s=accel,
        top_speed_kph=int(round(vmax)),
        downforce=int(round(df)),
        handling=int(round(handling)),
        braking=int(round(braking)),
        mech_grip_g=mech,
        corner_g=corner_g,
        brake_g=brake_g,
        df_rating=df,
        handling_metric=handling_metric,
        brake_metric=brake_metric,
    )


def rescale_relative(profiles: List[PerformanceProfile]) -> None:
    """Re-map downforce/handling/braking so each class fills its own band.

    Absolute mode rates every car on one global physical scale, which is
    honest but squashes the lower classes into a narrow band (every GTU car
    reads ~50-60). Relative mode spreads each class's cars across the band in
    `_REL_BAND`, so the bars stay useful when comparing cars *within* a class.

    Only handling and braking are rescaled: they carry real per-car variation
    (grip + agility). Downforce is an aero-class property that barely varies
    within a class, so stretching it would invent differences that aren't
    there — it stays on the absolute scale. Top speed, power-to-weight and
    0-100 are physical facts and stay absolute too.
    """
    by_class = {}
    for p in profiles:
        by_class.setdefault(p.car_class, []).append(p)

    for cls, group in by_class.items():
        band = _REL_BAND.get(cls, (50.0, 99.0))
        for attr, metric in (("handling", "handling_metric"),
                             ("braking", "brake_metric")):
            vals = [getattr(p, metric) for p in group]
            lo, hi = min(vals), max(vals)
            span = hi - lo
            for p in group:
                if span < 1e-6:
                    stat = (band[0] + band[1]) / 2.0
                else:
                    t = (getattr(p, metric) - lo) / span
                    stat = band[0] + t * (band[1] - band[0])
                setattr(p, attr, int(round(stat)))


# ---------------------------------------------------------------------------
# Anomaly detection (the "analysis")
# ---------------------------------------------------------------------------
def find_anomalies(cars: List[dict]) -> List[str]:
    """Flag spec-sheet problems a physical model exposes."""
    issues: List[str] = []
    by_class = {c: [] for c in CLASSES}
    for car in cars:
        by_class.setdefault(car["class"], []).append(car)

    # 1. Power-to-weight outliers within a class (huge in-class spread).
    for cls, group in by_class.items():
        if len(group) < 3:
            continue
        ptws = []
        for c in group:
            s = c["specs"]
            ptws.append((c["id"], s["power_hp"] / (s["weight_kg"] / 1000.0)))
        vals = sorted(p for _, p in ptws)
        median = vals[len(vals) // 2]
        for cid, p in ptws:
            ratio = p / median if median else 1.0
            if ratio > 1.6 or ratio < 0.55:
                issues.append(
                    "[{}] {} power/weight {:.0f} hp/t is {:.2f}x the class median "
                    "{:.0f} hp/t — in-class balance outlier".format(
                        cls, cid, p, ratio, median))

    # 2. Name implies a much higher tier than the specs/class deliver. The
    #    real catch here is the Lotus Elise GT1 (a ~600 hp V8 GT1 homologation
    #    racer) being modelled as the 190 hp road-based car in GTU. Cars that
    #    legitimately carry a class suffix in their name (Nissan R390 GT1,
    #    Porsche 911 GT1 '98 — both deliberately tiered into P1) are ignored.
    for car in cars:
        name = car["display_name"].lower()
        cls = car["class"]
        power = car["specs"].get("power_hp", 0)
        if "gt1" in name and cls in ("GT2", "GTS", "GTU") and power < 350:
            issues.append(
                "[{}] {} — name contains 'GT1' but it is a {} hp {} car. The real "
                "Lotus Elise GT1 was a ~600 hp V8 GT1 racer; this models the small "
                "road-based car. Consider renaming to avoid implying GT1 pace.".format(
                    cls, car["id"], power, cls))

    # 3. Identical top speeds across very different power/drag (eyeballed).
    speed_buckets = {}
    for car in cars:
        v = car["specs"].get("top_speed_kph")
        speed_buckets.setdefault(v, []).append(car)
    for v, group in sorted(speed_buckets.items()):
        if len(group) >= 5:
            powers = sorted(c["specs"]["power_hp"] for c in group)
            if powers[-1] - powers[0] >= 60:
                issues.append(
                    "{} cars share top speed {} km/h despite {}-{} hp spread — "
                    "top speed looks hand-set, not derived from power/drag".format(
                        len(group), v, powers[0], powers[-1]))

    # 4. FWD cars (worth surfacing — traction model treats them differently).
    fwd = [c["id"] for c in cars if c["specs"].get("drivetrain") == "FWD"]
    if fwd:
        issues.append("FWD entries (traction-penalised in model): " + ", ".join(fwd))

    return issues


# ---------------------------------------------------------------------------
# Reporting / CLI
# ---------------------------------------------------------------------------
def _load_cars() -> List[dict]:
    with open(_CARS_PATH, encoding="utf-8") as f:
        return json.load(f)


def _save_cars(cars: List[dict]) -> None:
    with open(_CARS_PATH, "w", encoding="utf-8") as f:
        json.dump(cars, f, indent=2)
        f.write("\n")


def _fmt_delta(cur, new) -> str:
    if cur is None:
        return "  {:>3}  (new)".format(new)
    d = new - cur
    flag = " " if abs(d) <= 4 else ("!" if abs(d) <= 12 else "!!")
    return "{:>3}->{:>3} {:>+3}{}".format(cur, new, d, flag)


def _profiles(cars: List[dict], relative: bool):
    profiles = [compute(c) for c in cars]
    if relative:
        rescale_relative(profiles)
    return {p.car_id: p for p in profiles}


def report(cars: List[dict], relative: bool = False) -> None:
    profiles = _profiles(cars, relative)
    print("=" * 100)
    print("SCGT PERFORMANCE AUDIT  —  current spec-sheet value -> model-derived value"
          "  [{} mode]".format("class-relative" if relative else "absolute"))
    print("  delta flags:  (blank) within 4   ! 5-12   !! >12")
    print("=" * 100)
    header = "{:<30} {:<4} {:>7} {:>6} {:>12} {:>13} {:>13} {:>13}".format(
        "car", "cls", "hp/t", "0-100", "top kph", "downforce", "handling", "braking")
    for cls in CLASSES:
        group = [c for c in cars if c["class"] == cls]
        if not group:
            continue
        print("\n--- {} ({} cars) ---".format(cls, len(group)))
        print(header)
        group.sort(key=lambda c: -c["specs"]["power_hp"] / (c["specs"]["weight_kg"] / 1000.0))
        for car in group:
            p = profiles[car["id"]]
            s = car["specs"]
            print("{:<30} {:<4} {:>7.0f} {:>5.1f}s {} {} {} {}".format(
                car["id"][:30], cls, p.power_to_weight, p.accel_0_100_s,
                _fmt_delta(s.get("top_speed_kph"), p.top_speed_kph),
                _fmt_delta(s.get("downforce"), p.downforce),
                _fmt_delta(s.get("handling"), p.handling),
                _fmt_delta(s.get("braking"), p.braking),
            ))

    print("\n" + "=" * 100)
    print("ANALYSIS — flagged anomalies")
    print("=" * 100)
    issues = find_anomalies(cars)
    if not issues:
        print("  none")
    for i in issues:
        print("  * " + i)


def report_one(cars: List[dict], car_id: str, relative: bool = False) -> int:
    match = next((c for c in cars if c["id"] == car_id), None)
    if not match:
        print("no car with id '{}'".format(car_id), file=sys.stderr)
        return 1
    p = _profiles(cars, relative)[car_id]
    s = match["specs"]
    print("{}  [{}, {}]".format(match["display_name"], match["class"], match["year"]))
    print("  engine        {} ({})".format(s.get("engine"), aspiration_of(s.get("engine", ""))))
    print("  power/weight  {} hp / {} kg  =  {:.0f} hp/tonne".format(
        s["power_hp"], s["weight_kg"], p.power_to_weight))
    print("  0-100 km/h    {:.1f} s".format(p.accel_0_100_s))
    print("  mech grip     {:.2f} g    cornering {:.2f} g    braking {:.2f} g".format(
        p.mech_grip_g, p.corner_g, p.brake_g))
    print("  ---- spec sheet (current -> model) ----")
    print("  top speed     {} -> {} km/h".format(s.get("top_speed_kph"), p.top_speed_kph))
    print("  downforce     {} -> {}".format(s.get("downforce"), p.downforce))
    print("  handling      {} -> {}".format(s.get("handling"), p.handling))
    print("  braking       {} -> {}".format(s.get("braking"), p.braking))
    return 0


def dump_csv(cars: List[dict], path: str, relative: bool = False) -> None:
    import csv
    profiles = _profiles(cars, relative)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "class", "year", "power_hp", "weight_kg", "power_to_weight",
                    "accel_0_100s", "top_speed_kph", "downforce", "handling", "braking"])
        for car in cars:
            p = profiles[car["id"]]
            w.writerow([p.car_id, p.car_class, p.year, p.power_hp, p.weight_kg,
                        round(p.power_to_weight, 1), round(p.accel_0_100_s, 1),
                        p.top_speed_kph, p.downforce, p.handling, p.braking])
    print("wrote {}".format(path))


def apply(cars: List[dict], relative: bool = False) -> None:
    profiles = _profiles(cars, relative)
    changed = 0
    for car in cars:
        upd = profiles[car["id"]].as_specs_update()
        if any(car["specs"].get(k) != v for k, v in upd.items()):
            changed += 1
        car["specs"].update(upd)
    _save_cars(cars)
    print("applied model stats ({} mode) to {} of {} cars -> {}".format(
        "class-relative" if relative else "absolute",
        changed, len(cars), os.path.relpath(_CARS_PATH, os.getcwd())))


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="SCGT realistic performance model")
    ap.add_argument("--car", help="show the detailed profile for one car id")
    ap.add_argument("--csv", help="dump the full computed table to a CSV path")
    ap.add_argument("--apply", action="store_true",
                    help="write model-derived stats back into data/cars.json")
    ap.add_argument("--relative", action="store_true",
                    help="class-relative stat mapping (spread within each class) "
                         "instead of the absolute global physical scale")
    args = ap.parse_args(argv)

    cars = _load_cars()
    if args.car:
        return report_one(cars, args.car, args.relative)
    if args.csv:
        dump_csv(cars, args.csv, args.relative)
        return 0
    if args.apply:
        apply(cars, args.relative)
        return 0
    report(cars, args.relative)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
