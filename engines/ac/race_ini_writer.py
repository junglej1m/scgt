import configparser
import os
from typing import List

from core.base_engine import CarEntry, RaceConfig, SessionDef


def write_race_ini(config: RaceConfig, docs_path: str) -> str:
    """
    Generate and write race.ini for the given RaceConfig.
    Returns the path of the written file.

    Critical: CARS= count in [RACE] must equal number of [CAR_N] sections.
    Sessions must be numbered sequentially; TYPE=3 session last for race_out.json.
    File must be ASCII-encoded — AC's parser does not handle UTF-8.
    """
    ini_path = os.path.join(docs_path, "cfg", "race.ini")
    os.makedirs(os.path.dirname(ini_path), exist_ok=True)

    all_cars = config.all_cars
    race_session = next((s for s in config.sessions if s.session_type == 3), None)
    race_laps = race_session.laps if race_session and race_session.laps else 5

    cp = configparser.RawConfigParser()
    cp.optionxform = str

    cp["RACE"] = {
        "TRACK": config.track_ac_id,
        "CONFIG_TRACK": config.track_ac_config or "",
        "MODEL": all_cars[0].model,
        "MODEL_CONFIG": "",
        "SKIN": all_cars[0].skin,
        "AI_LEVEL": str(config.ai_level),
        "CARS": str(len(all_cars)),
        "DRIFT_MODE": "0",
        "RACE_LAPS": str(race_laps),
        "RACE_EXTRA_LAP": "0",
        "TIME_OF_DAY": str(config.time_of_day),
        "WEATHER": str(config.weather),
    }

    for i, session in enumerate(config.sessions):
        section = "SESSION_{}".format(i)
        data = {
            "NAME": session.name,
            "TYPE": str(session.session_type),
            "SPAWN_SET": session.spawn_set,
        }
        if session.session_type == 3 and session.laps is not None:
            data["LAPS"] = str(session.laps)
        elif session.duration_minutes is not None:
            data["DURATION_MINUTES"] = str(session.duration_minutes)
        else:
            data["DURATION_MINUTES"] = "10"
        cp[section] = data

    for i, car in enumerate(all_cars):
        section = "CAR_{}".format(i)
        cp[section] = {
            "MODEL": car.model,
            "SKIN": car.skin,
            "AI_LEVEL": str(car.ai_level),
            "DRIVERNAME": _ascii_safe(car.driver_name),
            "TEAM": _ascii_safe(car.team),
            "GUID": "",
            "BALLAST": str(car.ballast),
            "RESTRICTOR": str(car.restrictor),
        }

    cp["GROOVE"] = {
        "STARTING_LAPS": str(config.groove_laps),
        "MAX_LAPS": "30",
        "SPEED_GAIN": "1",
        "ACCELERATION": "1",
    }

    cp["DYNAMIC_TRACK"] = {
        "PRESET": "0",
        "STARTING_GRIP": "0.96",
        "RANDOMNESS": "0.5",
        "LAP_GAIN": "30",
        "SESSION_START": "0",
        "SESSION_TRANSFER": "50",
    }

    cp["LIGHTING"] = {
        "SUN_ANGLE": str(_time_to_sun_angle(config.time_of_day)),
        "AMBIENT_TEMP": "26",
        "ROAD_TEMP": "32",
        "WIND_BASE_SPEED_KMH": "0",
        "WIND_VARIATION_DIRECTION": "0",
        "WIND_BASE_DIRECTION": "0",
    }

    cp["ASSISTS"] = {
        "FUEL_RATE": "1",
        "DAMAGE_MULTIPLIER": "50",
        "TYRE_WEAR_RATE": "1",
        "ALLOWED_TYRES_OUT": "4",
        "FORCE_VIRTUAL_MIRROR": "0",
    }

    with open(ini_path, "w", encoding="ascii", errors="replace") as f:
        cp.write(f)
        f.flush()
        os.fsync(f.fileno())

    return ini_path


def _ascii_safe(text: str) -> str:
    return text.encode("ascii", errors="replace").decode("ascii")


def _time_to_sun_angle(hour: int) -> int:
    return -90 + (hour * 180 // 24)


def enable_scgt_plugin(docs_path: str) -> None:
    """Ensure scgt_bridge is listed in python.ini so AC loads it."""
    ini_path = os.path.join(docs_path, "cfg", "python.ini")
    cp = configparser.RawConfigParser()
    cp.optionxform = str

    if os.path.isfile(ini_path):
        cp.read(ini_path, encoding="ascii")

    if not cp.has_section("APPS"):
        cp.add_section("APPS")

    apps_str = cp.get("APPS", "LIST", fallback="")
    apps = [a.strip() for a in apps_str.split(";") if a.strip()]
    if "scgt_bridge" not in apps:
        apps.append("scgt_bridge")
        cp.set("APPS", "LIST", ";".join(apps))
        with open(ini_path, "w", encoding="ascii") as f:
            cp.write(f)
