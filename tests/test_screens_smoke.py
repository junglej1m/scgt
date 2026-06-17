"""Headless smoke tests for the screen wiring.

There is no full UI test harness, but these construct, enter, update and draw
the key screens under SDL's dummy driver to catch import/wiring/draw errors,
and drive a championship round end-to-end (build round -> synthetic result ->
record via the results screen -> season advances) without launching AC.
"""
import os
import sys
import tempfile
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame

from core.base_engine import DriverResult, RaceResult
from core.championship import ChampionshipManager
from core.screen_manager import ScreenManager


def _dr(pos, name, model, is_player=False):
    return DriverResult(
        position=pos, driver_name=name, car_model=model, team="",
        best_lap_ms=90000, total_time_ms=1_000_000 + pos * 4000,
        laps_completed=6, is_player=is_player)


class TestScreenSmoke(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        cls.surface = pygame.display.set_mode((1280, 720))

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def setUp(self):
        os.environ["APPDATA"] = tempfile.mkdtemp()
        self.mgr = ScreenManager(self.surface)

    def _drive(self, screen):
        """Push a screen, then update+draw it once."""
        self.mgr.push(screen)
        screen.update(0.0)
        screen.draw(self.surface)

    def test_championship_and_car_select_screens_render(self):
        from screens.championship_screen import ChampionshipScreen
        from screens.car_select_screen import CarSelectScreen
        self._drive(ChampionshipScreen())
        self._drive(CarSelectScreen(
            mode="championship",
            championship_data={"championship_id": "starter_cup"}))

    def test_hub_renders_and_builds_a_launchable_round(self):
        from screens.championship_hub_screen import ChampionshipHubScreen
        mgr = ChampionshipManager()
        mgr.start_new("starter_cup", "mclaren_f1_gtr", "Player", slot=0)
        hub = ChampionshipHubScreen(mgr, slot=0)
        self._drive(hub)

        config, track = hub._build_round_config()
        self.assertIsNotNone(config)
        self.assertEqual(track["id"], "silverstone")          # round 1
        self.assertTrue(config.player_car.is_player)
        self.assertEqual(config.total_cars, mgr.championship_def("starter_cup")["grid_size"])

    def test_results_screen_records_championship_round(self):
        from screens.results_screen import ResultsScreen
        from screens.championship_hub_screen import ChampionshipHubScreen
        mgr = ChampionshipManager()
        mgr.start_new("starter_cup", "mclaren_f1_gtr", "Player", slot=0)
        hub = ChampionshipHubScreen(mgr, slot=0)
        hub.on_enter(self.mgr)
        config, track = hub._build_round_config()
        car = next(c for c in hub._cars if c["id"] == "mclaren_f1_gtr")

        result = RaceResult(track_id=track["id"], session_type="RACE", results=[
            _dr(1, "Player", "mclaren_f1_gtr", is_player=True),
            _dr(2, "Bernd Schneider", "mercedes_clk_gtr"),
        ])
        champ_ctx = {"championship_id": "starter_cup", "slot": 0, "round_index": 0}
        results_screen = ResultsScreen(
            result=result, car=car, track=track, config=config,
            championship=champ_ctx)
        self._drive(results_screen)

        # The round was scored and the season advanced on disk.
        reloaded = ChampionshipManager()
        self.assertTrue(reloaded.load("starter_cup", 0))
        self.assertEqual(reloaded.state.current_round, 1)
        player = next(s for s in reloaded.state.standings
                      if s.driver_name == "Player")
        self.assertEqual(player.points, 25)

    def test_results_screen_quick_race_renders(self):
        from screens.results_screen import ResultsScreen
        from core import roster
        car = next(c for c in roster.load_cars() if c["id"] == "mclaren_f1_gtr")
        track = roster.load_tracks()[0]
        result = RaceResult(track_id=track["id"], session_type="RACE", results=[
            _dr(1, "Player", "mclaren_f1_gtr", is_player=True)])
        self._drive(ResultsScreen(result=result, car=car, track=track,
                                  config=None, championship=None))


if __name__ == "__main__":
    unittest.main()
