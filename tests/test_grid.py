"""Tests for the shared multi-class, season-relative grid builder."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import bop, grid, roster


def _car(cid):
    return next(c for c in roster.load_cars() if c["id"] == cid)


class TestBuildField(unittest.TestCase):
    def test_player_entry_flagged_and_classed(self):
        player, ai = grid.build_field(
            _car("mclaren_f1_gtr"), season_year=1997,
            classes=["GT1"], grid_size=10)
        self.assertTrue(player.is_player)
        self.assertEqual(player.car_class, "GT1")
        self.assertEqual(player.car_id, "mclaren_f1_gtr")
        self.assertEqual(len(ai), 9)

    def test_multi_class_field_spans_requested_classes(self):
        # 1999 Le Mans-style round: P1 + GT1 share the grid.
        player, ai = grid.build_field(
            _car("bmw_v12_lmr"), season_year=1999,
            classes=["P1", "GT1"], grid_size=14)
        classes = {player.car_class} | {e.car_class for e in ai}
        self.assertIn("P1", classes)
        self.assertIn("GT1", classes)

    def test_season_relative_bop_applied(self):
        # AI ballast/restrictor must equal the BoP computed for *that season's*
        # field, not the all-roster frozen block.
        season_field = [c for c in roster.cars_for_year(roster.load_cars(), 1997)
                        if c["class"] == "GT1"]
        expected = bop.compute_field(season_field)
        by_model = {c["ac_model"]: c for c in season_field}

        _, ai = grid.build_field(
            _car("mclaren_f1_gtr"), season_year=1997,
            classes=["GT1"], grid_size=20)
        for e in ai:
            r = expected[by_model[e.model]["id"]]
            self.assertEqual(e.ballast, r.ballast_kg)
            self.assertEqual(e.restrictor, r.restrictor_pct)

    def test_thin_field_does_not_crash_or_clone_when_avoidable(self):
        # 1995 GT2 is a small field; the grid still fills without error.
        player, ai = grid.build_field(
            _car("ferrari_f40_lm"), season_year=1995,
            classes=["GT2"], grid_size=10)
        self.assertEqual(len(ai), 9)
        # Every AI car is a real GT2 car (not borrowed from another class).
        self.assertTrue(all(e.car_class == "GT2" for e in ai))

    def test_available_models_restricts_field(self):
        # If the player only owns one car, the AI field is built from it.
        player, ai = grid.build_field(
            _car("mclaren_f1_gtr"), season_year=1997,
            classes=["GT1"], grid_size=6,
            available_models={"mclaren_f1_gtr"})
        self.assertTrue(all(e.model == "mclaren_f1_gtr" for e in ai))

    def test_no_duplicate_driver_names(self):
        _, ai = grid.build_field(
            _car("mclaren_f1_gtr"), season_year=1997,
            classes=["GT1"], grid_size=25)
        names = [e.driver_name for e in ai]
        self.assertEqual(len(names), len(set(names)))


if __name__ == "__main__":
    unittest.main()
