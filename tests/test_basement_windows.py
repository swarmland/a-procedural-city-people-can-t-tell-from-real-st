import unittest

import numpy as np

from render_street import RoofShadows, build


def box_signature(box):
    low, high, material = box
    return tuple(low), tuple(high), material


class BasementWindowsTest(unittest.TestCase):
    def test_recesses_stay_inside_selected_foundations_and_clear_stoops(self):
        for narrow in (False, True):
            for recessed in (False, True):
                with self.subTest(narrow=narrow, recessed=recessed):
                    options = {
                        "varied_stoops": True,
                        "stoop_weathering": True,
                        "recessed_windows": recessed,
                        "front_gardens": True,
                        "open_cross_street": True,
                    }
                    _, base = build(971, narrow, **options)
                    _, detail = build(971, narrow, basement_windows=True, **options)
                    self.assertEqual(base.stoop_steps, detail.stoop_steps)
                    self.assertEqual(
                        [box_signature(b) for b in base.shadow_envelopes],
                        [box_signature(b) for b in detail.shadow_envelopes],
                    )
                    for side in (-1, 1):
                        self.assertEqual(
                            list(map(box_signature, base.frontages[side])),
                            list(map(box_signature, detail.frontages[side])),
                        )
                    for a, b in zip(
                        RoofShadows(base).masses,
                        RoofShadows(detail).masses,
                        strict=True,
                    ):
                        np.testing.assert_array_equal(a, b)

                    openings = []
                    for before, after in zip(base.boxes, detail.boxes):
                        if box_signature(before) == box_signature(after):
                            continue
                        low, high, stone = before
                        self.assertEqual(stone.name, "Limestone")
                        self.assertAlmostEqual(high[0] - low[0], 0.07)
                        self.assertEqual(low[2], 0.14)
                        self.assertAlmostEqual(high[2], 0.56)
                        openings.append(before)
                    self.assertGreater(len(openings), 10)
                    self.assertLess(len(openings), 40)
                    additions = detail.boxes[len(base.boxes) :]
                    self.assertEqual(len(additions), 9 * len(openings))
                    for index, (low, high, _) in enumerate(openings):
                        pieces = additions[9 * index : 9 * (index + 1)]
                        for first, last, _ in pieces:
                            self.assertTrue(np.all(first >= low))
                            self.assertTrue(np.all(last <= high))
                            self.assertTrue(np.all(first < last))
                        glass_lo, glass_hi, pane = pieces[3]
                        self.assertEqual(pane.name, "Basement glass")
                        self.assertAlmostEqual(glass_hi[2] - glass_lo[2], 0.25)
                        self.assertGreater(glass_lo[2], low[2])
                        self.assertLess(glass_hi[2], high[2])

                        stairs = (base.boxes[i] for i in base.stoop_steps)
                        for step_lo, step_hi, _ in stairs:
                            same_side = (step_lo[0] < 0) == (low[0] < 0)
                            if same_side:
                                gap = max(
                                    glass_lo[1] - step_hi[1], step_lo[1] - glass_hi[1]
                                )
                                self.assertGreater(gap, 0.39)
