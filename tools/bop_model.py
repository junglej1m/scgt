"""Balance of Power (BoP) model for SCGT cars.

Real GT/prototype championships use Balance of Power to keep a class of
cars with very different real-world performance competitive against each
other: a dominant car gets ballast (added weight, kg) and/or a power
restrictor (a % cut to horsepower) to bring it in line with the rest of
the field. Crucially, BoP only ever *slows the fast cars down* — there is
no real-world (or in-game) lever to make a slow car faster, so a
historically uncompetitive privateer entry stays exactly as slow as it
really was.

This module:
  1. Rates every car's real, researched power-to-weight (hp/tonne) — the
     standard metric BoP commissions key off — using the specs already in
     data/cars.json (specs are unaffected by tools/perf_model.py's display
     rescaling, so this is the honest physical number).
  2. Within each class, finds the *competitive reference pace* — the class
     median hp/tonne — rather than the fastest or slowest car. Using the
     median means a single dominant outlier (or two) gets reined in without
     dragging the whole class down to its weakest, most uncompetitive entry.
  3. For any car whose pace exceeds the reference by more than the allowed
     spread, solves for the ballast (preferred lever, used first, capped)
     and — only if ballast alone cannot close the gap — a power restrictor
     (used for the remainder, also capped) needed to bring it within the
     allowed spread of the reference.
  4. Cars within the allowed spread, and cars below the reference, are left
     completely untouched: their real-world performance (and its real-world
     competitive disadvantage, if any) is preserved.

Usage:
    python tools/bop_model.py                  # audit report, all classes
    python tools/bop_model.py --car <id>       # detail for one car
    python tools/bop_model.py --csv out.csv    # dump the full BoP table
    python tools/bop_model.py --apply          # write "bop" block into cars.json

Tunables (see constants below): SPREAD, MAX_BALLAST_KG, MAX_RESTRICTOR_PCT.
"""

import argparse
import json
import os
import statistics
import sys
from dataclasses import dataclass
from typing import Dict, List, Optional

_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CARS_PATH = os.path.join(_HERE, "data", "cars.json")

sys.path.insert(0, _HERE)
from tools import perf_model as pm  # noqa: E402  (needs sys.path tweak above)

CLASSES = pm.CLASSES

# How far above the class's competitive reference pace a car is allowed to
# sit before BoP intervenes. 5% mirrors the tight windows real BoP
# commissions target at the front of a class.
SPREAD = 0.05

# Ballast is the preferred BoP lever (closest to how GT3/GTE BoP tables
# actually work) and is applied first, up to this cap, before any power
# restrictor is used for the remainder of the required correction.
MAX_BALLAST_KG = 120

# Hard ceiling on power restriction — beyond this a car is flagged as
# "could not be fully balanced within realistic limits" rather than
# silently gutting its powerplant.
MAX_RESTRICTOR_PCT = 12


def power_to_weight(power_hp: float, weight_kg: float) -> float:
    return power_hp / (weight_kg / 1000.0) if weight_kg else 0.0


def effective_power_to_weight(power_hp: float, weight_kg: float,
                               ballast_kg: float, restrictor_pct: float) -> float:
    power_eff = power_hp * (1.0 - restrictor_pct / 100.0)
    weight_eff = weight_kg + ballast_kg
    return power_to_weight(power_eff, weight_eff)


@dataclass
class BopResult:
    car_id: str
    car_class: str
    power_hp: int
    weight_kg: int
    real_ptw: float            # hp/tonne, untouched real-world figure
    reference_ptw: float       # class median — the competitive target
    target_ptw: float          # reference * (1 + SPREAD) — the allowed ceiling
    ballast_kg: int
    restrictor_pct: int
    achieved_ptw: float        # ptw after applying ballast_kg/restrictor_pct
    capped: bool                # True if max ballast+restrictor couldn't fully reach target

    def as_bop_block(self) -> dict:
        return {
            "ballast_kg": self.ballast_kg,
            "restrictor_pct": self.restrictor_pct,
            "real_ptw": round(self.real_ptw, 1),
            "balanced_ptw": round(self.achieved_ptw, 1),
        }


def solve_bop(power_hp: float, weight_kg: float, target_ptw: float,
              max_ballast: int = MAX_BALLAST_KG,
              max_restrictor: int = MAX_RESTRICTOR_PCT) -> (int, int, float, bool):
    """Return (ballast_kg, restrictor_pct, achieved_ptw, capped)."""
    current = power_to_weight(power_hp, weight_kg)
    if current <= target_ptw:
        return 0, 0, current, False

    # Step 1: ballast alone.
    needed_weight = power_hp / target_ptw * 1000.0
    ballast_needed = needed_weight - weight_kg
    if ballast_needed <= max_ballast:
        ballast = int(round(ballast_needed))
        achieved = power_to_weight(power_hp, weight_kg + ballast)
        return ballast, 0, achieved, False

    # Step 2: max ballast + restrictor for the remainder.
    weight_eff = weight_kg + max_ballast
    power_needed = target_ptw * weight_eff / 1000.0
    restrictor_pct = (1.0 - power_needed / power_hp) * 100.0
    capped = restrictor_pct > max_restrictor
    restrictor_pct = min(restrictor_pct, max_restrictor)
    restrictor = int(round(restrictor_pct))
    achieved = effective_power_to_weight(power_hp, weight_kg, max_ballast, restrictor)
    return max_ballast, restrictor, achieved, capped


def compute_class(cars: List[dict]) -> List[BopResult]:
    """Compute BoP for a single class's cars (all must share `class`)."""
    ptws = []
    for car in cars:
        s = car["specs"]
        ptws.append(power_to_weight(s["power_hp"], s["weight_kg"]))
    reference = statistics.median(ptws)
    target = reference * (1.0 + SPREAD)

    results = []
    for car, real_ptw in zip(cars, ptws):
        s = car["specs"]
        ballast, restrictor, achieved, capped = solve_bop(
            s["power_hp"], s["weight_kg"], target)
        results.append(BopResult(
            car_id=car["id"],
            car_class=car["class"],
            power_hp=s["power_hp"],
            weight_kg=s["weight_kg"],
            real_ptw=real_ptw,
            reference_ptw=reference,
            target_ptw=target,
            ballast_kg=ballast,
            restrictor_pct=restrictor,
            achieved_ptw=achieved,
            capped=capped,
        ))
    return results


def compute_all(cars: List[dict]) -> Dict[str, BopResult]:
    out: Dict[str, BopResult] = {}
    for cls in CLASSES:
        group = [c for c in cars if c["class"] == cls]
        if not group:
            continue
        for r in compute_class(group):
            out[r.car_id] = r
    return out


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


def report(cars: List[dict]) -> None:
    results = compute_all(cars)
    print("=" * 96)
    print("SCGT BALANCE OF POWER  —  spread={:.0%}  max ballast={}kg  max restrictor={}%".format(
        SPREAD, MAX_BALLAST_KG, MAX_RESTRICTOR_PCT))
    print("Reference pace = class median hp/tonne. Only cars above target get adjusted;")
    print("cars at or below the reference are left exactly as they really were.")
    print("=" * 96)

    for cls in CLASSES:
        group = [c for c in cars if c["class"] == cls]
        if not group:
            continue
        cls_results = [results[c["id"]] for c in group]
        ref = cls_results[0].reference_ptw
        target = cls_results[0].target_ptw
        print("\n--- {} ({} cars)  reference {:.0f} hp/t  target ceiling {:.0f} hp/t ---".format(
            cls, len(group), ref, target))
        print("{:<30} {:>8} {:>8} {:>9} {:>10} {:>10}".format(
            "car", "real hp/t", "ballast", "restrict", "after", ""))
        cls_results.sort(key=lambda r: -r.real_ptw)
        for r in cls_results:
            adjusted = r.ballast_kg or r.restrictor_pct
            flag = ""
            if r.capped:
                flag = "  ** still {:.0f} hp/t over target after max BoP **".format(
                    r.achieved_ptw - r.target_ptw)
            elif adjusted:
                flag = ""
            print("{:<30} {:>8.0f} {:>7}kg {:>8}% {:>9.0f}{}".format(
                r.car_id[:30], r.real_ptw, r.ballast_kg, r.restrictor_pct,
                r.achieved_ptw, flag))

    print("\n" + "=" * 96)
    untouched = sum(1 for r in results.values() if not r.ballast_kg and not r.restrictor_pct)
    adjusted = len(results) - untouched
    capped = sum(1 for r in results.values() if r.capped)
    print("SUMMARY: {} cars untouched, {} adjusted, {} still over target after max BoP".format(
        untouched, adjusted, capped))


def report_one(cars: List[dict], car_id: str) -> int:
    match = next((c for c in cars if c["id"] == car_id), None)
    if not match:
        print("no car with id '{}'".format(car_id), file=sys.stderr)
        return 1
    group = [c for c in cars if c["class"] == match["class"]]
    results = {r.car_id: r for r in compute_class(group)}
    r = results[car_id]
    print("{}  [{}]".format(match["display_name"], match["class"]))
    print("  power/weight       {} hp / {} kg  =  {:.0f} hp/tonne".format(
        r.power_hp, r.weight_kg, r.real_ptw))
    print("  class reference    {:.0f} hp/tonne (median)".format(r.reference_ptw))
    print("  target ceiling     {:.0f} hp/tonne (+{:.0%})".format(r.target_ptw, SPREAD))
    if not r.ballast_kg and not r.restrictor_pct:
        print("  -> within target, left untouched")
    else:
        print("  -> ballast +{}kg, restrictor {}%  =>  {:.0f} hp/tonne".format(
            r.ballast_kg, r.restrictor_pct, r.achieved_ptw))
        if r.capped:
            print("  ** capped at max BoP limits, still {:.0f} hp/tonne over target **".format(
                r.achieved_ptw - r.target_ptw))
    return 0


def dump_csv(cars: List[dict], path: str) -> None:
    import csv
    results = compute_all(cars)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "class", "real_ptw", "reference_ptw", "target_ptw",
                    "ballast_kg", "restrictor_pct", "achieved_ptw", "capped"])
        for car in cars:
            r = results[car["id"]]
            w.writerow([r.car_id, r.car_class, round(r.real_ptw, 1),
                        round(r.reference_ptw, 1), round(r.target_ptw, 1),
                        r.ballast_kg, r.restrictor_pct, round(r.achieved_ptw, 1), r.capped])
    print("wrote {}".format(path))


def apply(cars: List[dict]) -> None:
    results = compute_all(cars)
    changed = 0
    for car in cars:
        r = results[car["id"]]
        block = r.as_bop_block()
        if car.get("bop") != block:
            changed += 1
        car["bop"] = block
    _save_cars(cars)
    print("applied BoP data to {} of {} cars -> {}".format(
        changed, len(cars), os.path.relpath(_CARS_PATH, os.getcwd())))


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="SCGT balance-of-power model")
    ap.add_argument("--car", help="show the detailed BoP breakdown for one car id")
    ap.add_argument("--csv", help="dump the full BoP table to a CSV path")
    ap.add_argument("--apply", action="store_true",
                    help="write a 'bop' block into every car in data/cars.json")
    args = ap.parse_args(argv)

    cars = _load_cars()
    if args.car:
        return report_one(cars, args.car)
    if args.csv:
        dump_csv(cars, args.csv)
        return 0
    if args.apply:
        apply(cars)
        return 0
    report(cars)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
