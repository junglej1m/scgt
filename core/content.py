"""Content-acquisition helpers: the curated *starter set*, mod search links,
and "what do I still need to race this?" queries.

The product's biggest funnel risk is that a new player must source ~48 car
mods + a dozen track mods before anything is raceable. These helpers let the
UI point a player at the smallest coherent set that gets them on track (the
Starter Cup), and compute exactly what a given championship needs so the
content guide can warn ahead of time rather than at the start line.
"""
from typing import List, Optional, Set

from core import roster

_OVERTAKE_URL = "https://www.overtake.gg/search/?q={}&c[category]=assetto-corsa-mods"
_RD_URL = "https://www.racedepartment.com/downloads/?q={}"


def search_url(hint: str) -> str:
    """Overtake.gg search URL for a mod hint string."""
    return _OVERTAKE_URL.format(hint.replace(" ", "+"))


def racedepartment_url(hint: str) -> str:
    return _RD_URL.format(hint.replace(" ", "+"))


def starter_cars(cars: Optional[List[dict]] = None) -> List[dict]:
    if cars is None:
        cars = roster.load_cars()
    return [c for c in cars if c.get("starter")]


def starter_tracks(tracks: Optional[List[dict]] = None) -> List[dict]:
    if tracks is None:
        tracks = roster.load_tracks()
    return [t for t in tracks if t.get("starter")]


def championship_required_models(cdef: dict, season_year: int,
                                 cars: Optional[List[dict]] = None) -> Set[str]:
    """AC model strings a player may encounter across a championship's rounds.

    A round's field is drawn from the season-active cars in that round's
    classes, so the union of those is what needs to be installed to fill
    every grid.
    """
    if cars is None:
        cars = roster.load_cars()
    in_season = roster.cars_for_year(cars, season_year)
    classes: Set[str] = set()
    for season in cdef.get("seasons", []):
        for rnd in season.get("rounds", []):
            classes.update(rnd.get("classes", []))
    return {c["ac_model"] for c in in_season if c["class"] in classes}


def installed_models() -> Optional[Set[str]]:
    """Best-effort set of AC car models the player has installed.

    Returns None when the engine can't be queried (e.g. AC not installed, or
    running headless in tests) — callers treat None as "no restriction".
    """
    try:
        from core import engine_registry
        from engines.ac.content_validator import list_installed_cars
        eng = engine_registry.get_engine("assetto_corsa")
        if eng and eng.detect():
            return set(list_installed_cars(eng.get_install_path()))
    except Exception:
        return None
    return None


def championship_required_tracks(cdef: dict,
                                 tracks: Optional[List[dict]] = None) -> Set[str]:
    if tracks is None:
        tracks = roster.load_tracks()
    by_id = {t["id"]: t for t in tracks}
    needed: Set[str] = set()
    for season in cdef.get("seasons", []):
        for rnd in season.get("rounds", []):
            t = by_id.get(rnd["track_id"])
            if t:
                needed.add(t["ac_track"])
    return needed
