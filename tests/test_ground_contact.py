import unittest

import numpy as np

from render_street import Block, GroundContactShade, Material, build, shade


class GroundContactTest(unittest.TestCase):
    def test_falloff_is_compact_and_overlapping_anchors_do_not_stack(self):
        brick = Material("Brick", (0.34, 0.15, 0.1), brick=True)
        block = Block()
        block.box(brick, 2, 2, 0, 4, 4, 7)
        step = 0.58 / 4
        points = np.array([(4 + index * step, 2, 0.14) for index in range(6)])
        expected = GroundContactShade(block).sample(points)
        self.assertAlmostEqual(expected[0], 0.17)
        np.testing.assert_allclose(expected[-2:], (0, 0), atol=1e-13)
        self.assertTrue((np.diff(expected[:5]) < 0).all())
        block.box(brick, 2, 2, 0, 4, 4, 7)
        np.testing.assert_array_equal(
            GroundContactShade(block).sample(points), expected
        )
        corner = np.array([[4 + 0.58 / 2**0.5, 4 + 0.58 / 2**0.5, 0.14]])
        self.assertAlmostEqual(GroundContactShade(block).sample(corner)[0], 0.0)

    def test_lowest_existing_steps_are_selected_at_both_widths(self):
        for narrow in (False, True):
            _, block = build(
                757,
                narrow,
                varied_stoops=True,
                stoop_weathering=True,
                front_gardens=True,
                recessed_windows=True,
            )
            footprints = GroundContactShade(block).anchors
            saw = {
                (tuple(low), tuple(high))
                for low, high, _, strength in footprints
                if strength == 0.19
            }
            expected = {
                (tuple(low[:2]), tuple(high[:2]))
                for index in block.stoop_steps
                for low, high, _ in [block.boxes[index]]
                if low[2] == 0.14
            }
            self.assertGreater(len(expected), 30)
            self.assertEqual(saw, expected)

    def test_zero_contact_retains_existing_shadow_lighting(self):
        stone = Material("Sidewalk slabs", (0.42, 0.38, 0.32))
        points = np.array([[4, 10, 0.14], [5, 11, 0.14], [6, 12, 0.14]])
        roof = np.array([0.0, 0.4, 1.0])
        old = shade(stone, points, 2, 1, 4.3, shadowed=roof)
        softened = shade(
            stone,
            points,
            2,
            1,
            4.3,
            shadowed=roof,
            contact_shade=np.array([0.16, 0, 0.16]),
        )
        np.testing.assert_array_equal(softened[1], old[1])
        self.assertTrue((softened[[0, 2]] < old[[0, 2]]).all())
