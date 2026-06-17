import os
import sys
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import roster, settings
from screens.race_config_screen import RaceConfigScreen


def _gt1_pool():
    return [c for c in roster.load_cars() if c["class"] == "GT1"]


class TestMixedCarGrid(unittest.TestCase):
    def setUp(self):
        # 1997 has several concurrently-active GT1 cars in cars.json, unlike
        # later season years where the class thins out to one or two entries.
        self._prev_season_year = settings.get("season_year")
        settings.set("season_year", 1997)
        self.car = next(c for c in _gt1_pool() if c["id"] == "mclaren_f1_gtr")
        self.track = {
            "id": "laguna_seca", "ac_track": "ks_laguna_seca",
            "ac_config": "", "display_name": "Laguna Seca", "laps_default": 10,
        }

    def tearDown(self):
        settings.set("season_year", self._prev_season_year)

    def test_ai_grid_spans_multiple_models(self):
        screen = RaceConfigScreen(self.car, self.track)
        screen._ai_count = 25
        config = screen._build_config()
        models = {c.model for c in config.ai_cars}
        self.assertGreater(len(models), 1)

    def test_ai_cars_receive_bop_values_for_their_own_model(self):
        screen = RaceConfigScreen(self.car, self.track)
        screen._ai_count = 25
        config = screen._build_config()
        by_id = {c["id"]: c for c in roster.load_cars()}
        for entry in config.ai_cars:
            car_id = next(cid for cid, c in by_id.items() if c["ac_model"] == entry.model)
            bop = by_id[car_id].get("bop", {})
            self.assertEqual(entry.ballast, bop.get("ballast_kg", 0))
            self.assertEqual(entry.restrictor, bop.get("restrictor_pct", 0))

    def test_player_car_receives_its_own_bop_values(self):
        screen = RaceConfigScreen(self.car, self.track)
        config = screen._build_config()
        bop = self.car.get("bop", {})
        self.assertEqual(config.player_car.ballast, bop.get("ballast_kg", 0))
        self.assertEqual(config.player_car.restrictor, bop.get("restrictor_pct", 0))


if __name__ == "__main__":
    unittest.main()
