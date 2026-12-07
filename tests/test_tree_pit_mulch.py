import unittest

import numpy as np

from render_street import StreetTrees, TreePitMulch, build


class TreePitMulchTest(unittest.TestCase):
    def test_pieces_are_seeded_inside_existing_pits_on_both_blocks(self):
        for narrow in (False, True):
            with self.subTest(narrow=narrow):
                half, block = build(919, narrow, open_cross_street=True)
                self.assertFalse(TreePitMulch(919, block).chips)
                StreetTrees(919, half, block, None, second_block=True)
                mulch = TreePitMulch(919, block)
                expected = {
                    i
                    for i, (_, _, mat) in enumerate(block.boxes)
                    if mat.name == "Tree pit soil"
                }
                self.assertEqual(mulch.chips.keys(), expected)
                self.assertEqual(len(expected), 7)
                self.assertEqual(mulch.chips, TreePitMulch(919, block).chips)
                self.assertNotEqual(mulch.chips, TreePitMulch(920, block).chips)
                for i, pieces in mulch.chips.items():
                    low, high, _ = block.boxes[i]
                    xy = np.asarray(pieces)[:, :2]
                    self.assertTrue(np.all((xy >= low[:2]) & (xy <= high[:2])))

    def test_mixed_near_tones_fade_back_to_the_original_soil(self):
        half, block = build(919, False)
        StreetTrees(919, half, block, None)
        mulch = TreePitMulch(919, block)
        i = next(iter(mulch.chips))
        low, high, _ = block.boxes[i]
        x, y = np.meshgrid(
            np.linspace(low[0], high[0], 50), np.linspace(low[1], high[1], 50)
        )
        points = np.column_stack((x.ravel(), y.ravel(), np.full(x.size, high[2])))
        soil = np.full((len(points), 3), (104, 82, 66), np.uint8)
        close = mulch.color(soil, points, np.full_like(points, 0.004), i)
        middle = mulch.color(soil, points, np.full_like(points, 0.14), i)
        distant = mulch.color(soil, points, np.full_like(points, 0.24), i)
        self.assertLess(close[:, 0].min(), 104)
        self.assertGreater(close[:, 0].max(), 112)
        self.assertLess(np.ptp(middle[:, 0]), np.ptp(close[:, 0]))
        np.testing.assert_array_equal(distant, soil)
