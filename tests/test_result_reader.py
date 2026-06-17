"""Tests for race_out.json parsing."""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engines.ac.result_reader import format_lap_time, read_race_out


_FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "race_out_sample.json")


class TestResultReader(unittest.TestCase):

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        out_dir = os.path.join(self.tmpdir, "out")
        os.makedirs(out_dir)
        dest = os.path.join(out_dir, "race_out.json")
        with open(_FIXTURE) as f:
            data = f.read()
        with open(dest, "w") as f:
            f.write(data)

    def test_parses_track(self):
        result = read_race_out(self.tmpdir, "laguna_seca", "Player", timeout_secs=0.1)
        self.assertIsNotNone(result)
        self.assertEqual(result.track_id, "laguna_seca")

    def test_parses_player(self):
        result = read_race_out(self.tmpdir, "laguna_seca", "Player", timeout_secs=0.1)
        self.assertIsNotNone(result)
        self.assertTrue(result.results[0].is_player)
        self.assertEqual(result.results[0].driver_name, "Player")

    def test_best_lap(self):
        result = read_race_out(self.tmpdir, "laguna_seca", "Player", timeout_secs=0.1)
        self.assertEqual(result.results[0].best_lap_ms, 81234)

    def test_lap_count(self):
        result = read_race_out(self.tmpdir, "laguna_seca", "Player", timeout_secs=0.1)
        self.assertEqual(result.results[0].laps_completed, 3)


class TestFormatLapTime(unittest.TestCase):

    def test_zero(self):
        self.assertEqual(format_lap_time(0), "--:--.---")

    def test_one_minute(self):
        self.assertEqual(format_lap_time(60000), "1:00.000")

    def test_sub_minute(self):
        self.assertEqual(format_lap_time(81234), "1:21.234")

    def test_negative(self):
        self.assertEqual(format_lap_time(-1), "--:--.---")


if __name__ == "__main__":
    unittest.main()
