"""Builds a race grid (player + AI field) for both quick races and
championship rounds.

This is the single place that:
  * filters the roster to the chosen season year,
  * computes **season-relative** Balance of Power (the field is balanced
    against the cars actually racing that year, not the all-time roster),
  * assembles a **multi-class** field across the classes a round declares,
  * assigns AI drivers from each car's own class (padding with generated
    privateer names rather than borrowing drivers from other classes), and
  * never collapses to an all-clone grid when a class is thin.
"""
import os
import random
from typing import Dict, List, Optional, Tuple

from core import bop, roster
from core.base_engine import CarEntry

_NATION_POOL = ["DEU", "GBR", "ITA", "FRA", "USA", "JPN", "BEL", "ESP"]


def _ai_drivers_for(classes: List[str], ai_drivers: List[dict]) -> Dict[str, List[dict]]:
    """Group the named AI drivers by class, shuffled, for the given classes."""
    by_class: Dict[str, List[dict]] = {c: [] for c in classes}
    for d in ai_drivers:
        cls = d.get("class")
        if cls in by_class:
            by_class[cls].append(dict(d))
    for cls in by_class:
        random.shuffle(by_class[cls])
    return by_class


def _allocate_slots(weights: Dict[str, int], total: int) -> Dict[str, int]:
    """Largest-remainder apportionment of `total` slots across classes,
    weighted by pool size. Every class with a pool gets at least one slot
    when there is room."""
    classes = [c for c, w in weights.items() if w > 0]
    if not classes or total <= 0:
        return {c: 0 for c in weights}

    alloc = {c: 0 for c in weights}
    # Guarantee one per class first (so multi-class rounds always show every
    # class), up to the number of slots available.
    for c in classes[:total]:
        alloc[c] = 1
    remaining = total - sum(alloc.values())

    if remaining > 0:
        wsum = sum(weights[c] for c in classes)
        raw = {c: remaining * weights[c] / wsum for c in classes}
        base = {c: int(raw[c]) for c in classes}
        for c in classes:
            alloc[c] += base[c]
        leftover = remaining - sum(base.values())
        order = sorted(classes, key=lambda c: raw[c] - base[c], reverse=True)
        for c in order[:leftover]:
            alloc[c] += 1
    return alloc


def _make_entry(car: dict, driver_name: str, team: str, ai_level: int,
                bop_results: Dict[str, "bop.BopResult"], is_player: bool) -> CarEntry:
    r = bop_results.get(car["id"])
    if r is not None:
        ballast, restrictor = r.ballast_kg, r.restrictor_pct
    else:  # fallback to the frozen cache if a car is somehow outside the field
        block = car.get("bop", {})
        ballast = block.get("ballast_kg", 0)
        restrictor = block.get("restrictor_pct", 0)
    return CarEntry(
        model=car["ac_model"],
        skin=car.get("ac_skin", "default"),
        driver_name=driver_name,
        team=team,
        ai_level=ai_level,
        ballast=ballast,
        restrictor=restrictor,
        is_player=is_player,
        car_id=car["id"],
        car_class=car["class"],
    )


def build_field(
    player_car: dict,
    season_year: int,
    classes: List[str],
    grid_size: int,
    player_name: str = "Player",
    ai_level: int = 90,
    all_cars: Optional[List[dict]] = None,
    ai_drivers: Optional[List[dict]] = None,
    available_models: Optional[set] = None,
) -> Tuple[CarEntry, List[CarEntry]]:
    """Return (player_entry, ai_entries) for a field of `grid_size` cars.

    If ``available_models`` is given (a set of AC model strings the player
    actually has installed), the AI field is drawn only from cars the player
    owns, so a race is launchable without downloading the entire roster. The
    player's own car is always eligible regardless.
    """
    if all_cars is None:
        all_cars = roster.load_cars()
    if ai_drivers is None:
        ai_drivers = _load_ai_drivers()

    classes = list(classes) if classes else [player_car["class"]]
    if player_car["class"] not in classes:
        classes.append(player_car["class"])

    in_season = roster.cars_for_year(all_cars, season_year)
    field = [c for c in in_season if c["class"] in classes]
    if available_models:
        field = [c for c in field if c["ac_model"] in available_models]
    # The player's chosen car is always eligible even if the season filter is
    # narrow (keeps quick races from ever excluding the selected car).
    if not any(c["id"] == player_car["id"] for c in field):
        field = field + [player_car]

    bop_results = bop.compute_field(field)

    pools: Dict[str, List[dict]] = {c: [] for c in classes}
    for c in field:
        pools.setdefault(c["class"], []).append(c)
    classes = [c for c in classes if pools.get(c)]

    player_entry = _make_entry(
        player_car, player_name, team="", ai_level=0,
        bop_results=bop_results, is_player=True)

    ai_count = max(0, grid_size - 1)
    weights = {c: len(pools[c]) for c in classes}
    # The player already occupies one slot in their class.
    alloc = _allocate_slots(weights, ai_count)

    drivers_by_class = _ai_drivers_for(classes, ai_drivers)
    used_names = {player_name.lower()}

    ai_entries: List[CarEntry] = []
    for cls in classes:
        n = alloc.get(cls, 0)
        pool = pools[cls]
        dpool = drivers_by_class.get(cls, [])
        di = 0
        for _ in range(n):
            car = random.choice(pool)
            # Pick the next unused named driver for this class, else generate.
            driver = None
            while di < len(dpool):
                cand = dpool[di]
                di += 1
                if cand["name"].lower() not in used_names:
                    driver = cand
                    break
            if driver is None:
                driver = {
                    "name": "{} Privateer #{}".format(cls, len(ai_entries) + 1),
                    "team": "{} Privateer".format(cls),
                }
            used_names.add(driver["name"].lower())
            level = max(50, min(100, ai_level + random.randint(-5, 5)))
            ai_entries.append(_make_entry(
                car, driver["name"], driver.get("team", ""), level,
                bop_results=bop_results, is_player=False))

    return player_entry, ai_entries


def _load_ai_drivers() -> List[dict]:
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    path = os.path.join(here, "data", "ai_drivers.json")
    import json
    with open(path, encoding="utf-8") as f:
        return json.load(f)
