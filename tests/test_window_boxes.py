import unittest

import numpy as np

from render_street import WINDOW_SILL, build


class WindowBoxesTest(unittest.TestCase):
    def test_planters_are_supported_without_overlapping_existing_trim(self):
        for narrow in (False, True):
            for recessed in (False, True):
                with self.subTest(narrow=narrow, recessed=recessed):
                    options = {
                        "varied_stoops": True,
                        "recessed_windows": recessed,
                        "front_gardens": True,
                        "garden_fences": True,
                        "entry_lanterns": True,
                        "stoop_railings": True,
                    }
                    _, old = build(781, narrow, **options)
                    _, new = build(781, narrow, window_boxes=True, **options)
                    pieces = []
                    unchanged = []
                    for low, high, mat in new.boxes:
                        if mat.name.startswith("Window box "):
                            pieces.append((low, high, mat))
                        else:
                            unchanged.append((tuple(low), tuple(high), mat))
                    self.assertEqual(
                        unchanged,
                        [
                            (tuple(low), tuple(high), mat)
                            for low, high, mat in old.boxes
                        ],
                    )
                    self.assertGreater(len(pieces), 25)
                    lo = np.array([low for low, _, _ in old.boxes])
                    hi = np.array([high for _, high, _ in old.boxes])
                    for low, high, material in pieces:
                        extent = np.minimum(hi, high) - np.maximum(lo, low)
                        contact = np.flatnonzero((extent > 1e-10).all(axis=1))
                        if material.name == "Window box bracket":
                            self.assertEqual(len(contact), 1)
                            self.assertTrue(old.boxes[contact[0]][2].brick)
                            self.assertAlmostEqual(extent[contact[0], 0], 0.002)
                        else:
                            self.assertEqual(len(contact), 0)
                        self.assertLess(high[2], WINDOW_SILL)
                    for group in range(len(pieces) // 5):
                        left, right, body, _, soil = pieces[5 * group : 5 * group + 5]
                        for low, high, _ in (left, right):
                            self.assertAlmostEqual(high[2], body[0][2])
                            self.assertTrue(
                                (
                                    np.minimum(high[:2], body[1][:2])
                                    > np.maximum(low[:2], body[0][:2])
                                ).all()
                            )
                        for center, radii, _ in new.window_box_leaves[
                            6 * group : 6 * group + 6
                        ]:
                            self.assertLess(center[2] + radii[2], WINDOW_SILL)
                            self.assertLess(center[2] - radii[2], soil[1][2])
                            self.assertTrue((soil[0][:2] < center[:2]).all())
                            self.assertTrue((center[:2] < soil[1][:2]).all())
