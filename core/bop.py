"""Balance-of-Power math, usable both offline (tools/bop_model.py) and at
runtime (core/grid.py).

The model is intentionally simple and mirrors how real GT/prototype BoP
commissions work: find a class's *competitive reference pace* (the median
power-to-weight of the cars actually on the grid), then slow down only the
cars that sit more than ``SPREAD`` above it, using ballast first and a power
restrictor only for the remainder. Slow cars are never buffed.

The key difference from the old frozen approach is :func:`compute_field`:
it computes BoP for *exactly the cars in a given field* (e.g. a single
season-year's worth of a class), so the balance reflects who is actually
racing that year rather than the all-time roster.
"""
import statistics
from dataclasses import dataclass
from typing import Dict, List

# Class order, fastest -> slowest. Kept here so neither tools/ nor screens/
# need to own it.
CLASSES = ["P1", "GT1", "GT2", "GTS", "GTU"]

# How far above the class's competitive reference pace a car may sit before
# BoP intervenes. 5% mirrors the tight windows real BoP commissions target.
SPREAD = 0.05

# Ballast is the preferred lever (applied first, up to this cap) before any
# power restrictor is used for the remainder of the correction.
MAX_BALLAST_KG = 120

# Hard ceiling on power restriction. Beyond this a car is flagged "capped"
# rather than silently gutting its powerplant.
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
    capped: bool               # True if max ballast+restrictor couldn't reach target

    def as_bop_block(self) -> dict:
        return {
            "ballast_kg": self.ballast_kg,
            "restrictor_pct": self.restrictor_pct,
            "real_ptw": round(self.real_ptw, 1),
            "balanced_ptw": round(self.achieved_ptw, 1),
        }


def solve_bop(power_hp: float, weight_kg: float, target_ptw: float,
              max_ballast: int = MAX_BALLAST_KG,
              max_restrictor: int = MAX_RESTRICTOR_PCT):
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
    """Compute BoP for a single class's cars (all assumed to share `class`).

    The reference pace is the median hp/tonne of *these* cars, so a field of
    one car (or a field that is already tightly matched) yields no changes.
    """
    ptws = [power_to_weight(c["specs"]["power_hp"], c["specs"]["weight_kg"])
            for c in cars]
    if not ptws:
        return []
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


def compute_field(cars: List[dict]) -> Dict[str, BopResult]:
    """Compute season-relative BoP for an arbitrary field of cars.

    Cars are grouped by their own `class` and balanced within that group, so
    the result reflects exactly the cars present (e.g. one season-year's
    active roster) rather than the all-time class.
    """
    out: Dict[str, BopResult] = {}
    by_class: Dict[str, List[dict]] = {}
    for car in cars:
        by_class.setdefault(car["class"], []).append(car)
    for group in by_class.values():
        for r in compute_class(group):
            out[r.car_id] = r
    return out
