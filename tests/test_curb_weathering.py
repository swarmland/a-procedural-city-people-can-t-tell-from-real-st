import unittest

import numpy as np

from render_street import CROSS_STREET_FAR, SIDEWALK_SLABS, build, weather_curb


class CurbWeatheringTest(unittest.TestCase):
    def test_only_roadside_limestone_is_marked_on_both_blocks(self):
        for narrow in (False, True):
            with self.subTest(narrow=narrow):
                half, block = build(811, narrow, varied_stoops=True, curb_ramps=True)
                expected = {}
                for i, (low, high, material) in enumerate(block.boxes):
                    on_left = np.isclose(high[0], -half)
                    on_right = np.isclose(low[0], half)
                    if (
                        material.name == "Limestone"
                        and (on_left or on_right)
                        and low[2] == 0
                        and high[2] == 0.155
                        and np.isclose(high[0] - low[0], 0.13)
                    ):
                        expected[i] = 1 if on_left else -1
                self.assertEqual(len(expected), 2 * (len(SIDEWALK_SLABS) + 2))
                self.assertEqual(block.curb_boxes, expected)
                self.assertEqual(len(block.curb_ramps), 4)
                self.assertEqual(
                    sum(block.boxes[i][0][1] == CROSS_STREET_FAR for i in expected), 2
                )

    def test_base_band_fades_and_world_tone_has_no_slab_boundary(self):
        world = np.array(
            [
                [4.3, 0.3, 0.009],
                [4.3, 0.3, 0.155],
                [4.3, 0.3, 0.009],
                [4.3, 0.99999, 0.155],
                [4.3, 1.00001, 0.155],
            ]
        )
        footprints = np.full(world.shape, 0.01)
        footprints[2, 2] = 0.32
        stone = np.full(world.shape, 180, dtype=np.uint8)
        rgb = weather_curb(stone, world, footprints)
        self.assertTrue((rgb[0] < rgb[1] - 20).all())
        np.testing.assert_array_equal(rgb[1], rgb[2])
        np.testing.assert_array_equal(rgb[3], rgb[4])
