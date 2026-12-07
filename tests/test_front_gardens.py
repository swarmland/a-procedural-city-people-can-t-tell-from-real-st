import unittest

import numpy as np

from render_street import build


class FrontGardenTest(unittest.TestCase):
    def test_door_paths_connect_without_crossing_the_public_sidewalk(self):
        for seed, narrow in ((204, False), (209, True)):
            for varied in (False, True):
                with self.subTest(seed=seed, narrow=narrow, varied=varied):
                    half, block = build(
                        seed,
                        narrow,
                        varied_stoops=varied,
                        recessed_windows=True,
                        front_gardens=True,
                    )
                    self.assert_paths(half + 2.35, block)

    def assert_paths(self, walk_edge, block):
        paths = []
        for frontage in block.frontages.values():
            sidewalk_paths = [
                (lo, hi) for lo, hi, mat in frontage if mat.name == "Garden path"
            ]
            paths.extend(sidewalk_paths)
            walls = [
                (lo, hi)
                for lo, hi, mat in frontage
                if mat.name.startswith("Garden ") and mat.name != "Garden path"
            ]
            for low, high in walls:
                self.assertGreaterEqual(
                    min(abs(low[0]), abs(high[0])) + 1e-9, walk_edge
                )
            for low, high in sidewalk_paths:
                self.assertAlmostEqual(min(abs(low[0]), abs(high[0])), walk_edge)
                self.assertAlmostEqual(high[2], 0.14)
                center = (high[1] + low[1]) / 2
                house_face = max(abs(low[0]), abs(high[0]))
                stairs = [
                    (lo, hi)
                    for lo, hi, mat in frontage
                    if mat.name == "Limestone"
                    and hi[0] - lo[0] > 0.25
                    and lo[1] < center < hi[1]
                ]
                self.assertIn(len(stairs), (3, 4))
                for lo, hi in stairs:
                    self.assertAlmostEqual((lo[1] + hi[1]) / 2, center)
                    self.assertGreater(lo[1], low[1])
                    self.assertLess(hi[1], high[1])
                    self.assertGreater(min(abs(lo[0]), abs(hi[0])), walk_edge)
                    self.assertAlmostEqual(max(abs(lo[0]), abs(hi[0])), house_face)
                self.assertAlmostEqual(min(lo[2] for lo, _ in stairs), high[2])
                door = [
                    (lo, hi)
                    for lo, hi, mat in frontage
                    if mat.name.startswith("Door ") and lo[1] < center < hi[1]
                ]
                self.assertEqual(len(door), 1)
                self.assertAlmostEqual(max(hi[2] for _, hi in stairs), door[0][0][2])
                self.assertTrue(
                    any(
                        np.isclose(wall_low[1], high[1])
                        or np.isclose(wall_high[1], low[1])
                        for wall_low, wall_high in walls
                    )
                )
                self.assertFalse(
                    any(
                        wall_low[1] + 1e-9 < high[1] and low[1] + 1e-9 < wall_high[1]
                        for wall_low, wall_high in walls
                    )
                )
        self.assertEqual(len(paths), 14)
