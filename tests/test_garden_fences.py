import unittest

import numpy as np

from render_street import build


class GardenFencesTest(unittest.TestCase):
    def test_ironwork_sits_on_caps_with_paths_and_plants_unchanged(self):
        for narrow in (False, True):
            with self.subTest(narrow=narrow):
                settings = {
                    "varied_stoops": True,
                    "garden_shrubs": True,
                    "stoop_railings": True,
                    "recessed_windows": True,
                }
                _, original = build(739, narrow, **settings)
                _, new = build(739, narrow, garden_fences=True, **settings)
                fence = []
                unchanged = []
                for low, high, material in new.boxes:
                    if material.name == "Garden fence iron":
                        fence.append((low, high))
                    else:
                        unchanged.append((tuple(low), tuple(high), material))
                self.assertEqual(
                    unchanged,
                    [
                        (tuple(low), tuple(high), mat)
                        for low, high, mat in original.boxes
                    ],
                )
                self.assertGreater(len(fence), 60)
                caps = [
                    (low, high)
                    for low, high, mat in original.boxes
                    if mat.name == "Garden wall cap"
                ]
                paths = [
                    (low, high)
                    for low, high, mat in original.boxes
                    if mat.name == "Garden path"
                ]
                shrubs = [
                    (center - radii, center + radii)
                    for center, radii, _ in new.shrubs.leaves
                ]
                rails = [
                    (np.minimum(a, b) - radius, np.maximum(a, b) + radius)
                    for a, b, radius in new.railings.segments
                ]
                for low, high in fence:
                    supporting = [
                        cap_high[2]
                        for cap_low, cap_high in caps
                        if np.all(cap_low[:2] <= low[:2])
                        and np.all(high[:2] <= cap_high[:2])
                    ]
                    self.assertEqual(len(supporting), 1)
                    self.assertGreaterEqual(low[2], supporting[0])
                    self.assertLess(high[2], 0.86)
                    for block_low, block_high in paths + shrubs + rails:
                        overlap = np.minimum(high, block_high) - np.maximum(
                            low, block_low
                        )
                        self.assertFalse((overlap > 1e-10).all())
                self.assertTrue(any(low[2] == 0.365 for low, _ in fence))
