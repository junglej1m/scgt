"""Tests for championship state machine and points allocation."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.base_engine import DriverResult, RaceResult
from core.championship import ChampionshipManager


def _make_result(positions):
    """Build a RaceResult with named drivers at given finishing positions."""
    results = []
    for i, name in enumerate(positions):
        results.append(DriverResult(
            position=i + 1,
            driver_name=name,
            car_model="mclaren_f1_gtr",
            team="",
            best_lap_ms=80000 + i * 1000,
            total_time_ms=1200000 + i * 5000,
            laps_completed=10,
            is_player=(name == "Player"),
        ))
    return RaceResult(track_id="laguna_seca", session_type="RACE", results=results)


class TestChampionshipPoints(unittest.TestCase):

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        os.environ["APPDATA"] = self.tmpdir
        self.mgr = ChampionshipManager()

    def test_winner_gets_25_points(self):
        self.mgr.start_new("imsa_gt_world", "mclaren_f1_gtr", "Player")
        result = _make_result(["Player", "Klaus Werner", "Bernd Schneider"])
        self.mgr.record_result(result)
        standings = self.mgr.state.standings
        player = next(s for s in standings if s.driver_name == "Player")
        self.assertEqual(player.points, 25)

    def test_second_gets_18_points(self):
        self.mgr.start_new("imsa_gt_world", "mclaren_f1_gtr", "Player")
        result = _make_result(["Klaus Werner", "Player", "Bernd Schneider"])
        self.mgr.record_result(result)
        standings = self.mgr.state.standings
        player = next(s for s in standings if s.driver_name == "Player")
        self.assertEqual(player.points, 18)

    def test_standings_sorted_by_points(self):
        self.mgr.start_new("imsa_gt_world", "mclaren_f1_gtr", "Player")
        result = _make_result(["Klaus Werner", "Bernd Schneider", "Player",
                                "D4", "D5", "D6", "D7", "D8", "D9", "D10", "D11"])
        self.mgr.record_result(result)
        pts = [s.points for s in self.mgr.state.standings]
        self.assertEqual(pts, sorted(pts, reverse=True))

    def test_round_counter_advances(self):
        self.mgr.start_new("imsa_gt_world", "mclaren_f1_gtr", "Player")
        self.assertEqual(self.mgr.state.current_round, 0)
        self.mgr.record_result(_make_result(["Player", "AI1"]))
        self.assertEqual(self.mgr.state.current_round, 1)

    def test_championship_finishes_after_all_rounds(self):
        self.mgr.start_new("gt1_invitational", "mclaren_f1_gtr", "Player")
        total = self.mgr.total_rounds()
        for _ in range(total):
            self.mgr.record_result(_make_result(["Player", "AI1"]))
        self.assertTrue(self.mgr.state.finished)


if __name__ == "__main__":
    unittest.main()
