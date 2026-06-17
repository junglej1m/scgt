# AC Python plugin: scgt_bridge
# Runs inside Assetto Corsa using Python 3.3 (32-bit).
# NO f-strings, NO pathlib, NO walrus operator, NO dataclasses.
# Writes telemetry to %TEMP%\scgt_telemetry.json for the SCGT launcher to read.
# Writes final session results to %TEMP%\scgt_session.json on shutdown.

import ac
import acsys
import sys
import os
import json
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "third_party"))

try:
    from sim_info import info as _sim_info
    _has_sim_info = True
except Exception:
    _has_sim_info = False

_app_id = None
_telemetry_path = os.path.join(os.environ.get("TEMP", os.path.expanduser("~")),
                                "scgt_telemetry.json")
_session_path = os.path.join(os.environ.get("TEMP", os.path.expanduser("~")),
                              "scgt_session.json")

_last_write = 0.0
_WRITE_INTERVAL = 1.0

_session_cars = {}
_session_started = False
_start_time = 0.0


def acMain(ac_version):
    global _app_id, _start_time
    _app_id = ac.newApp("SCGT Bridge")
    ac.setSize(_app_id, 1, 1)
    ac.setVisible(_app_id, 0)
    _start_time = time.time()
    return "SCGT Bridge"


def acUpdate(deltaT):
    global _last_write, _session_started

    now = time.time()
    if now - _last_write < _WRITE_INTERVAL:
        return
    _last_write = now

    if not _has_sim_info:
        return

    try:
        graphics = _sim_info.graphics
        physics = _sim_info.physics
        static = _sim_info.static

        num_cars = static.numCars
        if num_cars < 1:
            num_cars = 1

        tele = {
            "timestamp": now,
            "status": int(graphics.status),
            "session": int(graphics.session),
            "current_lap": int(graphics.completedLaps) + 1,
            "total_laps": int(graphics.numberOfLaps),
            "position": int(graphics.position),
            "current_lap_time_ms": int(graphics.iCurrentTime),
            "best_lap_time_ms": int(graphics.iBestTime),
            "last_lap_time_ms": int(graphics.iLastTime),
            "speed_kmh": float(physics.speedKmh),
            "gear": int(physics.gear),
            "rpm": int(physics.rpms),
            "num_cars": num_cars,
        }

        _write_json(_telemetry_path, tele)

        _session_started = True
        _update_session_cars(graphics, static, num_cars)

    except Exception as e:
        pass


def _update_session_cars(graphics, static, num_cars):
    for i in range(min(num_cars, 32)):
        try:
            name = ac.getDriverName(i)
            if not name:
                name = "Driver {}".format(i)
            car_model = ac.getCarName(i)
            if not car_model:
                car_model = "unknown"
            team = ac.getCarSkin(i) or ""
            best_lap = ac.getCarState(i, acsys.CS.BestLap)
            lap_count = ac.getCarState(i, acsys.CS.LapCount)
            total_time = int(time.time() * 1000 - _start_time * 1000)

            _session_cars[i] = {
                "driver_name": name,
                "car_model": car_model,
                "team": team,
                "best_lap_ms": int(best_lap) if best_lap else 0,
                "laps_completed": int(lap_count) if lap_count else 0,
                "total_time_ms": total_time,
                "position": i + 1,
            }
        except Exception:
            pass


def acShutdown():
    try:
        if not _session_cars:
            return

        results = list(_session_cars.values())
        results.sort(key=lambda r: (
            -r["laps_completed"],
            r["total_time_ms"] if r["total_time_ms"] > 0 else 999999999
        ))
        for i, r in enumerate(results):
            r["position"] = i + 1

        session_data = {
            "timestamp": time.time(),
            "results": results,
        }
        _write_json(_session_path, session_data)
    except Exception:
        pass


def _write_json(path, data):
    try:
        tmp = path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(data, f)
        os.replace(tmp, path)
    except Exception:
        pass
