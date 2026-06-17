import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools import perf_model as pm


def _car(cid="x", cls="GT2", year=1998, power=450, weight=1100, drive="RWD",
         engine="4.0L V8"):
    return {
        "id": cid,
        "display_name": cid,
        "class": cls,
        "year": year,
        "specs": {
            "power_hp": power,
            "weight_kg": weight,
            "drivetrain": drive,
            "engine": engine,
        },
    }


class TestPowerToWeight(unittest.TestCase):
    def test_basic_ratio(self):
        p = pm.compute(_car(power=600, weight=1200))
        self.assertAlmostEqual(p.power_to_weight, 500.0, places=1)

    def test_more_power_is_quicker(self):
        slow = pm.compute(_car(power=300, weight=1100))
        fast = pm.compute(_car(power=600, weight=1100))
        self.assertLess(fast.accel_0_100_s, slow.accel_0_100_s)

    def test_accel_has_floor(self):
        # An absurd power-to-weight still cannot beat the traction floor.
        p = pm.compute(_car(power=2000, weight=600))
        self.assertGreaterEqual(p.accel_0_100_s, pm._ACCEL_MIN_S)

    def test_fwd_is_penalised(self):
        rwd = pm.compute(_car(power=300, weight=1000, drive="RWD"))
        fwd = pm.compute(_car(power=300, weight=1000, drive="FWD"))
        self.assertGreater(fwd.accel_0_100_s, rwd.accel_0_100_s)


class TestTopSpeed(unittest.TestCase):
    def test_more_power_more_speed_same_class(self):
        a = pm.compute(_car(cls="GT1", power=500))
        b = pm.compute(_car(cls="GT1", power=650))
        self.assertGreater(b.top_speed_kph, a.top_speed_kph)

    def test_calibration_anchor_gt_one(self):
        # The headline P1 anchor should land near its real ~340 km/h.
        p = pm.compute(_car(cls="P1", year=1999, power=600, weight=900))
        self.assertTrue(335 <= p.top_speed_kph <= 345, p.top_speed_kph)

    def test_draggier_class_is_slower(self):
        proto = pm.compute(_car(cls="P1", power=600))
        gts = pm.compute(_car(cls="GTS", power=600))
        self.assertGreater(proto.top_speed_kph, gts.top_speed_kph)


class TestStats(unittest.TestCase):
    def test_stats_in_range(self):
        for cls in pm.CLASSES:
            p = pm.compute(_car(cls=cls))
            for v in (p.downforce, p.handling, p.braking):
                self.assertGreaterEqual(v, 0)
                self.assertLessEqual(v, 100)

    def test_prototype_outhandles_gtu_absolute(self):
        proto = pm.compute(_car(cls="P1", year=1999, power=600, weight=900))
        gtu = pm.compute(_car(cls="GTU", year=1998, power=250, weight=1100))
        self.assertGreater(proto.handling, gtu.handling)

    def test_lighter_car_handles_better_same_class(self):
        heavy = pm.compute(_car(cls="GTU", weight=1200, power=250))
        light = pm.compute(_car(cls="GTU", weight=700, power=250))
        self.assertGreater(light.handling, heavy.handling)

    def test_downforce_grows_with_era(self):
        early = pm.compute(_car(cls="GT1", year=1995))
        late = pm.compute(_car(cls="GT1", year=2000))
        self.assertGreater(late.downforce, early.downforce)


class TestRelativeMode(unittest.TestCase):
    def test_each_class_uses_its_band(self):
        cars = [
            _car("a", cls="GTU", weight=700, power=250),
            _car("b", cls="GTU", weight=1200, power=250),
        ]
        profs = [pm.compute(c) for c in cars]
        pm.rescale_relative(profs)
        lo, hi = pm._REL_BAND["GTU"]
        handlings = sorted(p.handling for p in profs)
        # Best-in-class lands at the top of the band, worst at the bottom.
        self.assertAlmostEqual(handlings[-1], hi, delta=1)
        self.assertAlmostEqual(handlings[0], lo, delta=1)

    def test_relative_does_not_touch_downforce_spread(self):
        # Two same-class same-era cars have identical downforce; relative mode
        # must not invent a spread from nothing.
        cars = [_car("a", cls="GT2", year=1998, weight=1000),
                _car("b", cls="GT2", year=1998, weight=1200)]
        profs = [pm.compute(c) for c in cars]
        before = [p.downforce for p in profs]
        pm.rescale_relative(profs)
        after = [p.downforce for p in profs]
        self.assertEqual(before, after)


class TestAnomalies(unittest.TestCase):
    def test_flags_lotus_elise_naming(self):
        cars = [_car("lotus_elise_gt1", cls="GTU", power=190, weight=700)]
        cars[0]["display_name"] = "Lotus Elise GT1"
        issues = pm.find_anomalies(cars)
        self.assertTrue(any("Lotus Elise" in i for i in issues))

    def test_does_not_flag_legit_gt1_suffix_in_p1(self):
        cars = [_car("nissan_r390_gt1", cls="P1", power=560, weight=920)]
        cars[0]["display_name"] = "Nissan R390 GT1"
        issues = pm.find_anomalies(cars)
        self.assertFalse(any("R390" in i and "name contains" in i for i in issues))


if __name__ == "__main__":
    unittest.main()
