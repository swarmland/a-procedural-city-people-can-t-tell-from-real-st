import unittest

import numpy as np

from render_street import Block, Material, RoofShadows, daylight_direction, shade


class DaylightTest(unittest.TestCase):
    def test_cardinal_and_overhead_sun_cast_shadows_in_expected_directions(self):
        block = Block()
        block.box(Material("Masonry", (0.3, 0.3, 0.3), brick=True), 0, 0, 0, 2, 2, 2)
        samples = np.array([(-2, 0, 0), (2, 0, 0), (0, -2, 0), (0, 2, 0), (0, 0, 0)])
        cases = ((90, 40, 0), (270, 40, 1), (0, 40, 2), (180, 40, 3), (27, 90, None))
        for bearing, altitude, shadow in cases:
            with self.subTest(bearing=bearing, altitude=altitude):
                direction = daylight_direction(bearing, altitude)
                mask = RoofShadows(block, sun=direction).mask(samples)
                self.assertEqual(
                    np.flatnonzero(mask).tolist(),
                    [4] if shadow is None else [shadow, 4],
                )

    def test_facade_light_tracks_the_same_direction(self):
        stone = Material("Stone", (0.4, 0.38, 0.34))
        point = np.array([[0, 0, 1]])
        east = daylight_direction(90, 40)
        west = daylight_direction(270, 40)
        bright_east = shade(stone, point, 0, 1, 4.3, sun=east)
        dim_east = shade(stone, point, 0, 1, 4.3, sun=west)
        np.testing.assert_array_equal(
            bright_east, shade(stone, point, 0, -1, 4.3, sun=west)
        )
        np.testing.assert_array_equal(
            dim_east, shade(stone, point, 0, -1, 4.3, sun=east)
        )
        self.assertTrue(np.all(bright_east > dim_east))

    def test_angles_wrap_and_invalid_elevation_is_rejected(self):
        self.assertIsNone(daylight_direction(None, None))
        self.assertEqual(daylight_direction(-90, 40), daylight_direction(270, 40))
        for bearing, altitude in (
            (0, 0),
            (0, 91),
            (0, float("nan")),
            (float("inf"), None),
        ):
            with (
                self.subTest(bearing=bearing, altitude=altitude),
                self.assertRaises(ValueError),
            ):
                daylight_direction(bearing, altitude)
