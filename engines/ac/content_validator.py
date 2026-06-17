import os
from typing import List, Tuple

from core.base_engine import MissingContentError, RaceConfig


def validate(config: RaceConfig, ac_install_path: str) -> None:
    """
    Check that all car models and track folders referenced in config exist
    under AC's content directory. Raises MissingContentError with a full list.
    """
    missing: List[Tuple[str, str]] = []

    cars_dir = os.path.join(ac_install_path, "content", "cars")
    tracks_dir = os.path.join(ac_install_path, "content", "tracks")

    seen_models = set()
    for car in config.all_cars:
        if car.model not in seen_models:
            seen_models.add(car.model)
            car_path = os.path.join(cars_dir, car.model)
            if not os.path.isdir(car_path):
                missing.append(("car", car.model))

    track_path = os.path.join(tracks_dir, config.track_ac_id)
    if not os.path.isdir(track_path):
        missing.append(("track", config.track_ac_id))
    elif config.track_ac_config:
        layout_path = os.path.join(track_path, config.track_ac_config)
        if not os.path.isdir(layout_path):
            missing.append(("track_layout", "{}/{}".format(
                config.track_ac_id, config.track_ac_config)))

    if missing:
        raise MissingContentError(missing)


def list_installed_cars(ac_install_path: str) -> List[str]:
    cars_dir = os.path.join(ac_install_path, "content", "cars")
    if not os.path.isdir(cars_dir):
        return []
    return [d for d in os.listdir(cars_dir)
            if os.path.isdir(os.path.join(cars_dir, d))]


def list_installed_tracks(ac_install_path: str) -> List[str]:
    tracks_dir = os.path.join(ac_install_path, "content", "tracks")
    if not os.path.isdir(tracks_dir):
        return []
    return [d for d in os.listdir(tracks_dir)
            if os.path.isdir(os.path.join(tracks_dir, d))]


def filter_available_cars(car_defs: List[dict], ac_install_path: str) -> List[dict]:
    """Return only car definitions whose AC mod is installed."""
    installed = set(list_installed_cars(ac_install_path))
    return [c for c in car_defs if c["ac_model"] in installed]


def filter_available_tracks(track_defs: List[dict], ac_install_path: str) -> List[dict]:
    installed = set(list_installed_tracks(ac_install_path))
    return [t for t in track_defs if t["ac_track"] in installed]
