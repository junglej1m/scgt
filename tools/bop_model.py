"""Balance of Power (BoP) audit/report CLI for SCGT cars.

The BoP *math* now lives in :mod:`core.bop` so it can be shared with the
runtime grid builder (which computes BoP season-relative, against the cars
actually racing a given year). This module is the offline tool: it reports
the all-roster view, and ``--apply`` writes a frozen `bop` block into
data/cars.json that serves as a cache/fallback and a human-readable record.

Real GT/prototype championships use Balance of Power to keep a class of
cars with very different real-world performance competitive: a dominant car
gets ballast and/or a power restrictor to bring it in line. BoP only ever
*slows the fast cars down* — a historically uncompetitive privateer entry
stays exactly as slow as it really was.

Usage:
    python tools/bop_model.py                  # audit report, all classes
    python tools/bop_model.py --car <id>       # detail for one car
    python tools/bop_model.py --csv out.csv    # dump the full BoP table
    python tools/bop_model.py --apply          # write "bop" block into cars.json

Tunables live in core/bop.py: SPREAD, MAX_BALLAST_KG, MAX_RESTRICTOR_PCT.
"""

import argparse
import json
import os
import sys
from typing import Dict, List, Optional

_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CARS_PATH = os.path.join(_HERE, "data", "cars.json")

sys.path.insert(0, _HERE)

# Re-exported so existing callers/tests can keep using tools.bop_model.* .
from core.bop import (  # noqa: E402  (needs sys.path tweak above)
    CLASSES,
    SPREAD,
    MAX_BALLAST_KG,
    MAX_RESTRICTOR_PCT,
    BopResult,
    power_to_weight,
    effective_power_to_weight,
    solve_bop,
    compute_class,
    compute_field,
)


def compute_all(cars: List[dict]) -> Dict[str, BopResult]:
    """All-roster BoP view (each class balanced against its full roster)."""
    return compute_field(cars)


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
    print("(Runtime BoP is computed season-relative; this report is the all-roster view.)")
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
            flag = ""
            if r.capped:
                flag = "  ** still {:.0f} hp/t over target after max BoP **".format(
                    r.achieved_ptw - r.target_ptw)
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
