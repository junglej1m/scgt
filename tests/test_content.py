"""Tests for the starter-set / content-acquisition helpers."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import content, roster
from core.championship import ChampionshipManager


class TestContentHelpers(unittest.TestCase):
    def test_starter_sets_non_empty(self):
        self.assertTrue(content.starter_cars())
        self.assertTrue(content.starter_tracks())

    def test_search_url_encodes_spaces(self):
        url = content.search_url("McLaren F1 GTR")
        self.assertIn("McLaren+F1+GTR", url)
        self.assertNotIn(" ", url)

    def test_starter_cup_tracks_are_all_starter_flagged(self):
        mgr = ChampionshipManager()
        cdef = mgr.championship_def("starter_cup")
        required = content.championship_required_tracks(cdef)
        starter_ac_tracks = {t["ac_track"] for t in content.starter_tracks()}
        self.assertTrue(required)
        self.assertTrue(required.issubset(starter_ac_tracks))

    def test_championship_required_models_only_includes_round_classes(self):
        mgr = ChampionshipManager()
        cdef = mgr.championship_def("starter_cup")   # GT1 only, 1997
        models = content.championship_required_models(cdef, 1997)
        by_model = {c["ac_model"]: c for c in roster.load_cars()}
        self.assertTrue(models)
        self.assertTrue(all(by_model[m]["class"] == "GT1" for m in models))

    def test_installed_models_is_none_without_engine(self):
        # No AC install in the test environment -> no restriction.
        self.assertIsNone(content.installed_models())


if __name__ == "__main__":
    unittest.main()
