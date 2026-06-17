"""Loads the car/track roster and filters it by the active season year."""
import json
import os
from typing import List

_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_cars() -> List[dict]:
    with open(os.path.join(_HERE, "data", "cars.json"), encoding="utf-8") as f:
        return json.load(f)


def load_tracks() -> List[dict]:
    with open(os.path.join(_HERE, "data", "tracks.json"), encoding="utf-8") as f:
        return json.load(f)


def cars_for_year(cars: List[dict], year: int) -> List[dict]:
    """Return cars whose active_years range covers the given season year."""
    result = []
    for car in cars:
        start, end = car.get("active_years", [year, year])
        if start <= year <= end:
            result.append(car)
    return result


def class_by_ac_model(cars: List[dict] = None) -> dict:
    """Map each car's AC model string to its SCGT class (for results/scoring)."""
    if cars is None:
        cars = load_cars()
    return {c["ac_model"]: c["class"] for c in cars}


def class_for_model(ac_model: str, cars: List[dict] = None) -> str:
    """Return the SCGT class for a given AC model string, or '' if unknown."""
    return class_by_ac_model(cars).get(ac_model, "")
