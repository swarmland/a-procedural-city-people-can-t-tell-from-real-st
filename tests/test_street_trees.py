import unittest

import numpy as np

from render_street import Camera, StreetTrees, StreetUtilities, build


class StreetTreeTest(unittest.TestCase):
    def test_pits_and_connected_branches_clear_stoops_and_utility_line(self):
        for seed, narrow in ((177, False), (179, True)):
            with self.subTest(seed=seed, narrow=narrow):
                half, block = build(
                    seed, narrow, varied_stoops=True, recessed_windows=True
                )
                utilities = StreetUtilities(seed, half, block)
                trees = StreetTrees(seed, half, block, utilities)
                self.assertEqual(trees.side, -utilities.side)
                pits = [
                    (lo, hi)
                    for lo, hi, mat in block.boxes
                    if mat.name == "Tree pit soil"
                ]
                self.assertGreaterEqual(len(pits), 3)
                roots = []
                for lo, hi in pits:
                    self.assertGreater(min(abs(lo[0]), abs(hi[0])), half + 0.13)
                    self.assertGreater(half + 2.35 - max(abs(lo[0]), abs(hi[0])), 1.4)
                    root = (lo + hi) / 2
                    root[2] = hi[2]
                    self.assertAlmostEqual(root[1] % 2, 0)
                    roots.append(root)
                    for step_lo, step_hi, mat in block.frontages[trees.side]:
                        if mat.name == "Limestone" and step_hi[0] - step_lo[0] > 0.25:
                            self.assertTrue(hi[1] <= step_lo[1] or lo[1] >= step_hi[1])

                previous = []
                for start, end, radius in trees.branches:
                    self.assertTrue(
                        any(np.allclose(start, root) for root in roots)
                        or any(self.connected(start, a, b) for a, b in previous)
                    )
                    for tip in (start, end):
                        self.assertGreater(trees.side * tip[0] - radius, 0)
                        self.assertLess(abs(tip[0]) + radius, half + 2.35)
                    previous.append((start, end))

    @staticmethod
    def connected(point, start, end):
        line = end - start
        t = np.clip((point - start) @ line / (line @ line), 0, 1)
        return np.allclose(point, start + t * line)

    def test_branch_depth_and_projected_shadow(self):
        half, block = build(177, False)
        trees = StreetTrees(177, half, block, StreetUtilities(177, half, block))
        camera = Camera(half, 30)
        frame = np.zeros((camera.height, camera.width, 3), dtype=np.uint8)
        depth = np.full(frame.shape[:2], np.inf)
        trees.draw(camera, frame, depth)
        self.assertGreater(np.count_nonzero(frame), 100)
        near_depth = np.full_like(depth, 0.05)
        obscured = np.zeros_like(frame)
        trees.draw(camera, obscured, near_depth)
        self.assertFalse(obscured.any())

        start, end, _ = trees.projected[7]
        point = (start + end) / 2
        ground = np.array([(*point, 0), (500, 500, 0)])
        np.testing.assert_array_equal(trees.shadow_mask(ground), [True, False])
