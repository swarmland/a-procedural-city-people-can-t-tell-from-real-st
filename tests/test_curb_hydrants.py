import unittest
from collections import Counter

import numpy as np

from curb_hydrants import HYDRANT_DECK, CurbHydrants, hydrant_mesh
from render_street import ParkedBicycles, StreetTrees, StreetUtilities, build


class CurbHydrantsTest(unittest.TestCase):
    def test_parts_have_closed_outward_surfaces_and_seated_outlets(self):
        for side in (-1, 1):
            with self.subTest(side=side):
                mesh = hydrant_mesh(side, (153, 53, 43))
                self.assertEqual(len(mesh), 600)
                for first, last in (
                    (0, 240),
                    (240, 312),
                    (312, 408),
                    (408, 504),
                    (504, 600),
                ):
                    edges = Counter()
                    volume = 0
                    for triangle, _ in mesh[first:last]:
                        a, b, c = map(tuple, triangle)
                        for edge in ((a, b), (b, c), (c, a)):
                            edges[tuple(sorted(edge))] += 1
                        volume += triangle[0] @ np.cross(triangle[1], triangle[2]) / 6
                    self.assertEqual(set(edges.values()), {2})
                    self.assertGreater(volume, 0)
                for first in (312, 408, 504):
                    start = mesh[first][0][0]
                    self.assertLess(np.linalg.norm(start[:2]), 0.095)
                    self.assertTrue(0.092 < start[2] < 0.445)
                self.assertAlmostEqual(mesh[240][0][0, 2], 0.594)

    def test_grounded_sites_clear_existing_boxes_and_rack_tubes(self):
        for seed, narrow in ((1471, False), (1481, True), (1493, False)):
            with self.subTest(seed=seed, narrow=narrow):
                half, block = build(
                    seed,
                    narrow,
                    varied_stoops=True,
                    front_gardens=True,
                    sidewalk_slabs=narrow,
                    curb_ramps=True,
                )
                utilities = StreetUtilities(seed, half, block, lamps=True, drops=True)
                trees = StreetTrees(
                    seed, half, block, utilities, leaf_on=True, second_block=True
                )
                bicycles = ParkedBicycles(seed, half, block)
                original = block.boxes[:]
                hydrants = CurbHydrants(
                    seed, half, block, trees=trees, bicycles=bicycles
                )
                self.assertEqual(len(hydrants.sites), 2)
                for before, after in zip(original, block.boxes, strict=True):
                    self.assertIs(before, after)
                for i, (x, y) in enumerate(hydrants.sites):
                    vertices = np.concatenate(
                        [tri for tri, _ in hydrants.triangles[i * 600 : (i + 1) * 600]]
                    )
                    low, high = vertices.min(axis=0), vertices.max(axis=0)
                    self.assertAlmostEqual(low[2], HYDRANT_DECK)
                    self.assertGreater(
                        abs(x) - max(x - low[0], high[0] - x), half + 0.30
                    )
                    self.assertTrue(
                        any(
                            mat.name == "Sidewalk slabs"
                            and hi[2] == HYDRANT_DECK
                            and np.all(lo[:2] <= low[:2])
                            and np.all(high[:2] <= hi[:2])
                            for lo, hi, mat in original
                        )
                    )
                    obstacles = [(lo, hi) for lo, hi, _ in original]
                    obstacles.extend(
                        (np.minimum(a, b) - radius, np.maximum(a, b) + radius)
                        for parts in bicycles.bikes
                        for a, b, radius, _ in parts
                    )
                    for lo, hi in obstacles:
                        self.assertFalse(
                            (np.minimum(hi, high) - np.maximum(lo, low) > 1e-9).all()
                        )
                    self.assertEqual(y % 2, 0)
