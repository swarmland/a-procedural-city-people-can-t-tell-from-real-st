import unittest

import numpy as np

from render_street import REVEAL_DEPTH, WINDOW_SPAN, RoofShadows, build


class RecessedWindowTest(unittest.TestCase):
    def test_window_openings_are_closed_by_recessed_sashes_and_brick_backing(self):
        for seed, narrow in ((163, False), (167, True)):
            with self.subTest(seed=seed, narrow=narrow):
                half, block = build(
                    seed, narrow, varied_stoops=True, recessed_windows=True
                )
                wall = half + 2.35
                for side, boxes in block.frontages.items():
                    panes = [
                        (low, high)
                        for low, high, mat in boxes
                        if mat.name == "Window glass"
                        and min(abs(low[0]), abs(high[0])) > wall
                    ]
                    self.assertGreater(len(panes), 100)
                    for low, high in panes[::17]:
                        front = min(abs(low[0]), abs(high[0])) - wall
                        back = max(abs(low[0]), abs(high[0])) - wall
                        self.assertAlmostEqual(front, 0.21)
                        self.assertLess(back, REVEAL_DEPTH)
                        center = (low[1] + high[1]) / 2
                        height = low[2] + 0.3

                        def materials(
                            depth,
                            along,
                            side=side,
                            wall=wall,
                            height=height,
                            boxes=boxes,
                        ):
                            point = np.array((side * (wall + depth), along, height))
                            return [
                                mat
                                for lo, hi, mat in boxes
                                if np.all(point >= lo) and np.all(point <= hi)
                            ]

                        # The frontal ray enters the opening. A sufficiently oblique ray
                        # reaches the same pane only after crossing a pier at the face.
                        self.assertEqual(materials(0.01, center), [])
                        self.assertTrue(
                            any(mat.brick for mat in materials(0.01, center + 0.63))
                        )
                        self.assertEqual(
                            [mat.name for mat in materials(0.22, center)],
                            ["Window glass"],
                        )
                        self.assertTrue(
                            any(mat.brick for mat in materials(0.3, center))
                        )
                        for edge in (-1, 1):
                            rail = center + edge * (WINDOW_SPAN / 2 - 0.04)
                            for depth in (0.17, 0.22):
                                self.assertEqual(
                                    [mat.name for mat in materials(depth, rail)],
                                    ["Painted wood"],
                                )

                _, default = build(seed, narrow, varied_stoops=True)
                default_masses = RoofShadows(default).masses
                recessed_masses = RoofShadows(block).masses
                np.testing.assert_array_equal(recessed_masses, default_masses)
