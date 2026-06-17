"""Tests for the race.ini writer — no AC required, pure file I/O."""
import configparser
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.base_engine import CarEntry, RaceConfig, SessionDef
from engines.ac.race_ini_writer import write_race_ini


def _make_config(laps=5, ai_count=5):
    player = CarEntry(model="mclaren_f1_gtr", skin="default",
                      driver_name="Player", is_player=True)
    ai = [
        CarEntry(model="mclaren_f1_gtr", skin="default",
                 driver_name="Driver {}".format(i), ai_level=90)
        for i in range(ai_count)
    ]
    sessions = [
        SessionDef("Qualifying", session_type=2, duration_minutes=10),
        SessionDef("Race", session_type=3, laps=laps),
    ]
    return RaceConfig(
        track_id="laguna_seca",
        track_ac_id="ks_laguna_seca",
        track_ac_config="",
        player_car=player,
        ai_cars=ai,
        sessions=sessions,
        ai_level=90,
        weather=0,
        time_of_day=12,
    )


class TestRaceIniWriter(unittest.TestCase):

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def _read_ini(self, docs_path):
        ini_path = os.path.join(docs_path, "cfg", "race.ini")
        cp = configparser.RawConfigParser()
        cp.read(ini_path, encoding="ascii")
        return cp

    def test_cars_count_matches_sections(self):
        """The CARS= value in [RACE] must equal number of [CAR_N] sections."""
        config = _make_config(ai_count=7)
        write_race_ini(config, self.tmpdir)
        cp = self._read_ini(self.tmpdir)

        declared_count = int(cp.get("RACE", "CARS"))
        actual_sections = sum(1 for s in cp.sections() if s.startswith("CAR_"))
        self.assertEqual(declared_count, actual_sections,
                         "CARS={} but found {} CAR_N sections".format(
                             declared_count, actual_sections))

    def test_car_0_is_player(self):
        config = _make_config()
        write_race_ini(config, self.tmpdir)
        cp = self._read_ini(self.tmpdir)
        self.assertEqual(cp.get("CAR_0", "DRIVERNAME"), "Player")
        self.assertEqual(cp.get("CAR_0", "MODEL"), "mclaren_f1_gtr")

    def test_track_written(self):
        config = _make_config()
        write_race_ini(config, self.tmpdir)
        cp = self._read_ini(self.tmpdir)
        self.assertEqual(cp.get("RACE", "TRACK"), "ks_laguna_seca")

    def test_race_laps(self):
        config = _make_config(laps=12)
        write_race_ini(config, self.tmpdir)
        cp = self._read_ini(self.tmpdir)
        self.assertEqual(cp.get("RACE", "RACE_LAPS"), "12")

    def test_session_ordering(self):
        """Sessions must be numbered 0, 1 in order; race (TYPE=3) must be last."""
        config = _make_config()
        write_race_ini(config, self.tmpdir)
        cp = self._read_ini(self.tmpdir)
        self.assertTrue(cp.has_section("SESSION_0"))
        self.assertTrue(cp.has_section("SESSION_1"))
        self.assertEqual(cp.get("SESSION_0", "TYPE"), "2")
        self.assertEqual(cp.get("SESSION_1", "TYPE"), "3")

    def test_file_is_ascii(self):
        config = _make_config()
        config.player_car.driver_name = "Ré mi"
        write_race_ini(config, self.tmpdir)
        ini_path = os.path.join(self.tmpdir, "cfg", "race.ini")
        with open(ini_path, "rb") as f:
            content = f.read()
        content.decode("ascii")

    def test_required_sections_present(self):
        config = _make_config()
        write_race_ini(config, self.tmpdir)
        cp = self._read_ini(self.tmpdir)
        for required in ("RACE", "GROOVE", "DYNAMIC_TRACK", "LIGHTING", "ASSISTS"):
            self.assertIn(required, cp.sections(), "Missing section: {}".format(required))


if __name__ == "__main__":
    unittest.main()
