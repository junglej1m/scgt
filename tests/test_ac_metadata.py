"""Tests for AC metadata parsers — no AC installation required."""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.ac_metadata import (
    _strip_json_comments,
    parse_bhp,
    parse_top_speed,
    parse_track_length,
    parse_weight,
    read_ui_car,
    read_ui_track,
    suggest_scgt_class,
)


def _make_car_dir(tmp: str, model_id: str, ui_data: dict) -> str:
    car_path = os.path.join(tmp, "content", "cars", model_id)
    os.makedirs(os.path.join(car_path, "ui"), exist_ok=True)
    with open(os.path.join(car_path, "ui", "ui_car.json"), "w") as f:
        json.dump(ui_data, f)
    return car_path


def _make_track_dir(tmp: str, track_id: str, ui_data: dict, layout: str = "") -> str:
    if layout:
        ui_dir = os.path.join(tmp, "content", "tracks", track_id, layout, "ui")
        track_path = os.path.join(tmp, "content", "tracks", track_id)
    else:
        ui_dir = os.path.join(tmp, "content", "tracks", track_id, "ui")
        track_path = os.path.join(tmp, "content", "tracks", track_id)
    os.makedirs(ui_dir, exist_ok=True)
    with open(os.path.join(ui_dir, "ui_track.json"), "w") as f:
        json.dump(ui_data, f)
    return track_path


class TestSpecParsing(unittest.TestCase):

    def test_bhp_plain(self):
        self.assertEqual(parse_bhp("627"), 627)

    def test_bhp_with_unit(self):
        self.assertEqual(parse_bhp("627bhp"), 627)

    def test_bhp_empty(self):
        self.assertEqual(parse_bhp(""), 0)

    def test_weight_kg(self):
        self.assertEqual(parse_weight("1020kg"), 1020)

    def test_weight_plain(self):
        self.assertEqual(parse_weight("1200"), 1200)

    def test_top_speed_plus(self):
        self.assertEqual(parse_top_speed("340+"), 340)

    def test_track_length_metres(self):
        self.assertAlmostEqual(parse_track_length({"length": "3610"}), 3.610, places=2)

    def test_track_length_km_direct(self):
        self.assertAlmostEqual(parse_track_length({"length": "5.73"}), 5.73, places=2)

    def test_track_length_missing(self):
        self.assertEqual(parse_track_length({}), 0.0)


class TestClassSuggestion(unittest.TestCase):

    def test_suggest_gt1(self):
        ui = {"tags": ["GT1", "race"], "class": "", "name": "McLaren F1 GTR"}
        self.assertEqual(suggest_scgt_class(ui), "GT1")

    def test_suggest_p1_from_tag(self):
        ui = {"tags": ["lmp", "prototype"], "class": "", "name": "Something"}
        self.assertEqual(suggest_scgt_class(ui), "P1")

    def test_suggest_p1_from_name(self):
        ui = {"tags": ["race"], "class": "", "name": "BMW V12 LMR"}
        self.assertEqual(suggest_scgt_class(ui), "P1")

    def test_suggest_gt2(self):
        ui = {"tags": ["gt2"], "class": "", "name": "Porsche 911 GT2"}
        self.assertEqual(suggest_scgt_class(ui), "GT2")

    def test_suggest_from_class_field(self):
        ui = {"tags": [], "class": "gt2", "name": "Test"}
        self.assertEqual(suggest_scgt_class(ui), "GT2")


class TestUiCarReader(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def test_reads_fields(self):
        data = {"name": "Test Car", "brand": "Test Co", "specs": {"bhp": "400"}}
        car_path = _make_car_dir(self.tmp, "test_car", data)
        ui = read_ui_car(car_path)
        self.assertIsNotNone(ui)
        self.assertEqual(ui["name"], "Test Car")
        self.assertEqual(ui["brand"], "Test Co")
        self.assertEqual(parse_bhp(ui["specs"]["bhp"]), 400)

    def test_missing_file_returns_none(self):
        car_path = os.path.join(self.tmp, "no_such_car")
        os.makedirs(car_path)
        self.assertIsNone(read_ui_car(car_path))

    def test_json_with_comments_stripped(self):
        raw = '{\n  "name": "Test", // a comment\n  "brand": "X"\n}'
        stripped = _strip_json_comments(raw)
        data = json.loads(stripped)
        self.assertEqual(data["name"], "Test")


class TestUiTrackReader(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def test_reads_root_track(self):
        data = {"name": "Test Circuit", "city": "Testville", "length": "4200"}
        track_path = _make_track_dir(self.tmp, "test_circuit", data)
        ui = read_ui_track(track_path)
        self.assertIsNotNone(ui)
        self.assertEqual(ui["name"], "Test Circuit")
        self.assertAlmostEqual(parse_track_length(ui), 4.2, places=2)

    def test_reads_layout(self):
        data = {"name": "Test Circuit GP", "length": "5000"}
        track_path = _make_track_dir(self.tmp, "test_circuit2", data, layout="gp")
        ui = read_ui_track(track_path, "gp")
        self.assertIsNotNone(ui)
        self.assertEqual(ui["name"], "Test Circuit GP")

    def test_missing_returns_none(self):
        track_path = os.path.join(self.tmp, "nonexistent")
        os.makedirs(track_path)
        self.assertIsNone(read_ui_track(track_path))


if __name__ == "__main__":
    unittest.main()
