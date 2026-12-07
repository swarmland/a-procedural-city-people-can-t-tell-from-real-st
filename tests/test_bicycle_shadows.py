import unittest
from types import SimpleNamespace

import numpy as np

from render_street import (
    BicycleShade,
    Material,
    ParkedBicycles,
    RoofShadows,
    build,
    daylight_direction,
    shade,
)


class BicycleShadowsTest(unittest.TestCase):
    def test_half_ray_rejects_capsules_behind_the_receiver(self):
        start, end = np.array((0, 0, 0.4)), np.array((0, 0, 0.9))
        objects = SimpleNamespace(bikes=[[(start, end, 0.04, None)]])
        shadow = BicycleShade(objects, (0, 0, 1))
        points = np.array(((0, 0, 0.14), (0, 0, 0.92), (0, 0, 0.96), (0.08, 0, 0.14)))
        np.testing.assert_array_equal(shadow.mask(points), (True, True, False, False))
        unit = np.array(daylight_direction(103, 39))
        midpoint = (start + end) / 2
        ray = midpoint - 0.75 * unit
        self.assertTrue(BicycleShade(objects, unit).mask(ray[None, :])[0])

    def test_bicycle_and_roof_occlusion_combine_once_per_sun_sample(self):
        for narrow in (False, True):
            half, block = build(829, narrow)
            bikes = ParkedBicycles(829, half, block)
            sun = daylight_direction(255, 43)
            plain = RoofShadows(block, sun=sun, soft=True)
            combined = RoofShadows(block, sun=sun, soft=True, bicycles=bikes)
            x, y = bikes.sites[1]
            gx, gy = np.meshgrid(
                np.linspace(x - 1.7, x + 1.7, 135), np.linspace(y - 2, y + 2, 156)
            )
            points = np.column_stack((gx.ravel(), gy.ravel(), np.full(gx.size, 0.14)))
            expected = np.mean(
                [
                    plain.blocked(points, direction)
                    | BicycleShade(bikes, direction).mask(points)
                    for direction in plain.samples
                ],
                axis=0,
            )
            actual = combined.pavement_shade(points)
            np.testing.assert_array_equal(actual, expected)
            self.assertTrue(((actual > 0) & (actual < 1)).any())
            self.assertTrue((actual > plain.pavement_shade(points)).any())

    def test_standalone_shadow_preserves_the_original_fallback_away_from_bikes(self):
        points = np.array([[4, 20, 0], [-4, 20, 0]])
        asphalt = Material("Weathered asphalt", (0.08, 0.078, 0.074))
        untouched = shade(asphalt, points, 2, 1, 4.3)
        bike_only = shade(
            asphalt, points, 2, 1, 4.3, local_shadowed=np.array([True, False])
        )
        one_shadow = shade(asphalt, points[:1], 2, 1, 4.3, shadowed=np.array([True]))
        np.testing.assert_array_equal(bike_only[:1], one_shadow)
        np.testing.assert_array_equal(bike_only[1:], untouched[1:])
