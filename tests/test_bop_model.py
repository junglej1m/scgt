import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools import bop_model as bop


def _car(cid, cls="GT2", power=450, weight=1100):
    return {
        "id": cid,
        "display_name": cid,
        "class": cls,
        "specs": {"power_hp": power, "weight_kg": weight},
    }


class TestPowerToWeight(unittest.TestCase):
    def test_basic(self):
        self.assertAlmostEqual(bop.power_to_weight(600, 1200), 500.0)

    def test_restrictor_and_ballast_both_reduce(self):
        base = bop.power_to_weight(600, 1200)
        eff = bop.effective_power_to_weight(600, 1200, ballast_kg=100, restrictor_pct=10)
        self.assertLess(eff, base)


class TestSolveBop(unittest.TestCase):
    def test_no_change_needed_below_target(self):
        ballast, restrictor, achieved, capped = bop.solve_bop(
            power_hp=400, weight_kg=1200, target_ptw=400)
        self.assertEqual((ballast, restrictor), (0, 0))
        self.assertFalse(capped)

    def test_ballast_only_for_moderate_gap(self):
        # 500 hp/t car, target 480 hp/t — well within ballast's reach.
        ballast, restrictor, achieved, capped = bop.solve_bop(
            power_hp=600, weight_kg=1200, target_ptw=480)
        self.assertGreater(ballast, 0)
        self.assertEqual(restrictor, 0)
        self.assertFalse(capped)
        self.assertAlmostEqual(achieved, 480, delta=1)

    def test_ballast_caps_then_restrictor_kicks_in(self):
        # A gap that ballast alone (capped at max_ballast) cannot close, but
        # the remainder is within reach of the restrictor cap.
        ballast, restrictor, achieved, capped = bop.solve_bop(
            power_hp=700, weight_kg=900, target_ptw=550,
            max_ballast=50, max_restrictor=30)
        self.assertEqual(ballast, 50)
        self.assertGreater(restrictor, 0)
        self.assertFalse(capped)

    def test_flags_capped_when_limits_insufficient(self):
        ballast, restrictor, achieved, capped = bop.solve_bop(
            power_hp=1000, weight_kg=900, target_ptw=400,
            max_ballast=50, max_restrictor=10)
        self.assertTrue(capped)
        self.assertGreater(achieved, 400)


class TestComputeClass(unittest.TestCase):
    def test_median_car_untouched(self):
        cars = [_car("slow", power=300), _car("mid", power=450), _car("fast", power=700)]
        results = {r.car_id: r for r in bop.compute_class(cars)}
        self.assertEqual(results["mid"].ballast_kg, 0)
        self.assertEqual(results["mid"].restrictor_pct, 0)

    def test_dominant_outlier_gets_adjusted(self):
        cars = [_car("a", power=400), _car("b", power=410), _car("c", power=800)]
        results = {r.car_id: r for r in bop.compute_class(cars)}
        self.assertTrue(results["c"].ballast_kg > 0 or results["c"].restrictor_pct > 0)
        self.assertEqual(results["a"].ballast_kg, 0)

    def test_never_buffs_a_slow_car(self):
        cars = [_car("a", power=200), _car("b", power=900)]
        results = {r.car_id: r for r in bop.compute_class(cars)}
        self.assertEqual(results["a"].ballast_kg, 0)
        self.assertEqual(results["a"].restrictor_pct, 0)

    def test_single_car_class_untouched(self):
        cars = [_car("solo", power=500)]
        results = {r.car_id: r for r in bop.compute_class(cars)}
        self.assertEqual(results["solo"].ballast_kg, 0)


class TestBopBlock(unittest.TestCase):
    def test_as_bop_block_keys(self):
        cars = [_car("a", power=400), _car("b", power=800)]
        results = {r.car_id: r for r in bop.compute_class(cars)}
        block = results["b"].as_bop_block()
        self.assertEqual(set(block.keys()),
                         {"ballast_kg", "restrictor_pct", "real_ptw", "balanced_ptw"})


if __name__ == "__main__":
    unittest.main()
