import unittest

import numpy as np

from render_street import StreetUtilities, build, weather_stoop


class StoopWeatheringTest(unittest.TestCase):
    def test_only_existing_stair_boxes_are_tagged(self):
        for narrow in (False, True):
            options = {
                "varied_stoops": True,
                "recessed_windows": True,
                "front_gardens": True,
                "door_details": True,
                "stoop_railings": True,
            }
            half, base = build(751, narrow, **options)
            _, worn = build(751, narrow, stoop_weathering=True, **options)
            expected = [(tuple(lo), tuple(hi), mat) for lo, hi, mat in base.boxes]
            self.assertEqual(
                [(tuple(lo), tuple(hi), mat) for lo, hi, mat in worn.boxes],
                expected,
            )
            self.assertGreater(len(worn.stoop_steps), 120)
            self.assertFalse(base.stoop_steps)
            for index in worn.stoop_steps:
                lo, hi, material = worn.boxes[index]
                self.assertEqual(material.name, "Limestone")
                self.assertGreater(hi[0] - lo[0], 0.24)
                self.assertGreater(hi[1] - lo[1], 1.05)
                self.assertGreaterEqual(lo[2], 0.14)
                self.assertLessEqual(hi[2], 0.66)
            self.assertEqual(
                StreetUtilities(751, half, base).poles,
                StreetUtilities(751, half, worn).poles,
            )

    def test_nose_joins_the_riser_and_filters_to_a_fainter_band(self):
        base = np.full((1, 3), 120, dtype=np.uint8)
        footprint = np.full((1, 3), 0.012)
        broad = np.full((1, 3), 0.32)
        for side in (-1, 1):
            with self.subTest(side=side):
                lo = np.array((-5.4, 9, 0.14) if side < 0 else (5, 9, 0.14))
                hi = np.array((-5, 10, 0.31) if side < 0 else (5.4, 10, 0.31))
                x = hi[0] if side < 0 else lo[0]
                nose = np.array([[x, 9.5, hi[2]]])
                tread = weather_stoop(base, nose, lo, hi, 2, footprint)
                riser = weather_stoop(base, nose, lo, hi, 0, footprint)
                np.testing.assert_array_equal(tread, riser)
                faded = weather_stoop(base, nose, lo, hi, 2, broad)
                self.assertTrue((tread > faded).all())
                self.assertTrue((faded > base).all())
