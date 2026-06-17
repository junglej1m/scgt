"""End-to-end championship scoring tests.

These cover the integration the old unit tests missed: that a *multi-class*
race is scored per class (the class winner gets full points even if they
finished mid-pack overall), and that the season state advances and persists.
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.base_engine import DriverResult, RaceResult
from core.championship import ChampionshipManager


def _dr(pos, name, model, is_player=False):
    return DriverResult(
        position=pos, driver_name=name, car_model=model, team="",
        best_lap_ms=90000 + pos * 500, total_time_ms=1_000_000 + pos * 4000,
        laps_completed=8, is_player=is_player)


class TestMultiClassScoring(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.environ["APPDATA"] = self.tmp
        self.mgr = ChampionshipManager()

    def test_class_winner_scores_full_points_regardless_of_overall_pos(self):
        self.mgr.start_new("imsa_gt_world", "mclaren_f1_gtr", "Player")
        # Overall order interleaves two classes:
        #   P1 overall: Player (GT1)  -> GT1 P1
        #   P2 overall: GT2 leader    -> GT2 P1
        #   P3 overall: GT1 second    -> GT1 P2
        #   P4 overall: GT2 second    -> GT2 P2
        result = RaceResult(track_id="laguna_seca", session_type="RACE", results=[
            _dr(1, "Player", "mclaren_f1_gtr", is_player=True),
            _dr(2, "GT2 Leader", "porsche_911_gt2_993"),
            _dr(3, "GT1 Second", "mercedes_clk_gtr"),
            _dr(4, "GT2 Second", "ferrari_f40_lm"),
        ])
        self.mgr.record_result(result)

        pts = {s.driver_name: s for s in self.mgr.state.standings}
        self.assertEqual(pts["Player"].points, 25)        # GT1 class win
        self.assertEqual(pts["GT1 Second"].points, 18)
        # GT2 leader finished P2 overall but won its class -> full points.
        self.assertEqual(pts["GT2 Leader"].points, 25)
        self.assertEqual(pts["GT2 Second"].points, 18)

    def test_standings_partitioned_by_class(self):
        self.mgr.start_new("imsa_gt_world", "mclaren_f1_gtr", "Player")
        result = RaceResult(track_id="laguna_seca", session_type="RACE", results=[
            _dr(1, "Player", "mclaren_f1_gtr", is_player=True),
            _dr(2, "GT2 Leader", "porsche_911_gt2_993"),
        ])
        self.mgr.record_result(result)
        by_class = self.mgr.standings_by_class()
        self.assertIn("GT1", by_class)
        self.assertIn("GT2", by_class)
        self.assertEqual(by_class["GT1"][0].driver_name, "Player")
        self.assertEqual(by_class["GT2"][0].driver_name, "GT2 Leader")

    def test_player_round_record_uses_class_position(self):
        self.mgr.start_new("imsa_gt_world", "mclaren_f1_gtr", "Player")
        result = RaceResult(track_id="sebring", session_type="RACE", results=[
            _dr(1, "GT2 Leader", "porsche_911_gt2_993"),  # different class ahead
            _dr(2, "Player", "mclaren_f1_gtr", is_player=True),  # GT1 class winner
        ])
        self.mgr.record_result(result)
        rec = self.mgr.state.completed_rounds[-1]
        self.assertEqual(rec.track_id, "sebring")
        self.assertEqual(rec.player_class, "GT1")
        self.assertEqual(rec.player_position, 1)   # 1st in class
        self.assertEqual(rec.player_points, 25)

    def test_default_season_year_from_definition(self):
        self.assertEqual(self.mgr.default_season_year("le_mans_series"), 1999)
        self.assertEqual(self.mgr.default_season_year("starter_cup"), 1997)

    def test_full_season_finishes_and_persists(self):
        self.mgr.start_new("starter_cup", "mclaren_f1_gtr", "Player", slot=0)
        total = self.mgr.total_rounds()
        self.assertEqual(total, 4)
        for _ in range(total):
            self.mgr.record_result(RaceResult(
                track_id="monza", session_type="RACE",
                results=[_dr(1, "Player", "mclaren_f1_gtr", is_player=True)]),
                slot=0)
        self.assertTrue(self.mgr.state.finished)

        # Reload from disk and confirm persistence.
        reloaded = ChampionshipManager()
        self.assertTrue(reloaded.load("starter_cup", 0))
        self.assertTrue(reloaded.state.finished)
        self.assertEqual(reloaded.state.current_round, 4)


if __name__ == "__main__":
    unittest.main()
