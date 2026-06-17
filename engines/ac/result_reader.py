import json
import os
import time
from typing import Optional

from core.base_engine import DriverResult, LapResult, RaceResult


def read_race_out(docs_path: str, track_id: str,
                  player_name: str, timeout_secs: float = 5.0) -> Optional[RaceResult]:
    """
    Parse race_out.json from AC's output directory.
    Merges with scgt_session.json (plugin-captured AI data) when available.
    """
    race_out_path = os.path.join(docs_path, "out", "race_out.json")
    session_path = os.path.join(
        os.environ.get("TEMP", os.path.expanduser("~")), "scgt_session.json"
    )

    raw_data = _wait_for_file(race_out_path, timeout_secs)
    if raw_data is None:
        return None

    plugin_data = None
    if os.path.isfile(session_path):
        try:
            with open(session_path, "r", encoding="utf-8") as f:
                plugin_data = json.load(f)
        except (json.JSONDecodeError, OSError):
            pass

    return _parse(raw_data, plugin_data, track_id, player_name)


def _wait_for_file(path: str, timeout_secs: float) -> Optional[dict]:
    deadline = time.time() + timeout_secs
    while time.time() < deadline:
        if os.path.isfile(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, OSError):
                pass
        time.sleep(0.5)
    return None


def _parse(raw: dict, plugin_data: Optional[dict],
           track_id: str, player_name: str) -> RaceResult:
    result = RaceResult(track_id=track_id, session_type=raw.get("Type", "RACE"))

    raw_cars = raw.get("Cars", [])
    player_lower = player_name.lower()

    driver_results = []
    for i, car_data in enumerate(raw_cars):
        driver_name = car_data.get("Driver", {}).get("Name", "Driver {}".format(i))
        is_player = driver_name.lower() == player_lower or i == 0

        laps = []
        for j, lap_data in enumerate(car_data.get("Laps", [])):
            laps.append(LapResult(
                lap_number=j + 1,
                lap_time_ms=lap_data.get("LapTime", 0),
                sector_times_ms=lap_data.get("Sectors", []),
                cuts=lap_data.get("Cuts", 0),
            ))

        driver_results.append(DriverResult(
            position=i + 1,
            driver_name=driver_name,
            car_model=car_data.get("Model", ""),
            team=car_data.get("Driver", {}).get("Team", ""),
            best_lap_ms=car_data.get("BestLap", 0),
            total_time_ms=car_data.get("TotalTime", 0),
            laps_completed=len(laps),
            laps=laps,
            has_penalty=car_data.get("HasPenalty", False),
            penalty_ms=car_data.get("PenaltyTime", 0),
            disqualified=car_data.get("Disqualified", False),
            is_player=is_player,
        ))

    if plugin_data and len(plugin_data.get("results", [])) > len(driver_results):
        driver_results = _merge_plugin_results(driver_results, plugin_data, player_name)

    driver_results.sort(key=lambda r: (r.total_time_ms if r.total_time_ms > 0 else 999999999))
    for i, dr in enumerate(driver_results):
        dr.position = i + 1

    result.results = driver_results
    return result


def _merge_plugin_results(base: list, plugin_data: dict, player_name: str) -> list:
    """Merge AI results captured by the AC plugin with the base race_out data."""
    plugin_results = plugin_data.get("results", [])
    base_names = {r.driver_name.lower() for r in base}

    for pr in plugin_results:
        name = pr.get("driver_name", "")
        if name.lower() not in base_names:
            base.append(DriverResult(
                position=pr.get("position", len(base) + 1),
                driver_name=name,
                car_model=pr.get("car_model", ""),
                team=pr.get("team", ""),
                best_lap_ms=pr.get("best_lap_ms", 0),
                total_time_ms=pr.get("total_time_ms", 0),
                laps_completed=pr.get("laps_completed", 0),
                is_player=name.lower() == player_name.lower(),
            ))
    return base


def format_lap_time(ms: int) -> str:
    if ms <= 0:
        return "--:--.---"
    total_s = ms // 1000
    millis = ms % 1000
    minutes = total_s // 60
    seconds = total_s % 60
    return "{}:{:02d}.{:03d}".format(minutes, seconds, millis)
