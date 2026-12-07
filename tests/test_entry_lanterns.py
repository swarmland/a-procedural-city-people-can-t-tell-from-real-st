import unittest

import numpy as np

from render_street import build


class EntryLanternsTest(unittest.TestCase):
    def test_lanterns_seat_on_intact_masonry_clear_of_old_fixtures(self):
        for narrow in (False, True):
            for recessed in (False, True):
                with self.subTest(narrow=narrow, recessed=recessed):
                    options = {
                        "varied_stoops": True,
                        "recessed_windows": recessed,
                        "front_gardens": True,
                        "door_details": True,
                        "door_numbers": True,
                        "stoop_railings": True,
                    }
                    half, original = build(697, narrow, **options)
                    _, new = build(697, narrow, entry_lanterns=True, **options)
                    original_boxes = [
                        (tuple(low), tuple(high), mat)
                        for low, high, mat in original.boxes
                    ]
                    self.assertEqual(
                        [
                            (tuple(low), tuple(high), mat)
                            for low, high, mat in new.boxes
                            if not mat.name.startswith("Entry lantern ")
                        ],
                        original_boxes,
                    )
                    lows = np.array([low for low, _, _ in original.boxes])
                    highs = np.array([high for _, high, _ in original.boxes])
                    supports = []
                    for low, high, mat in new.boxes:
                        if not mat.name.startswith("Entry lantern "):
                            continue
                        overlap = np.minimum(highs, high) - np.maximum(lows, low)
                        contacts = np.flatnonzero((overlap > 1e-10).all(axis=1))
                        if mat.name == "Entry lantern mount":
                            self.assertEqual(len(contacts), 1)
                            start = contacts[0]
                            self.assertTrue(original.boxes[start][2].brick)
                            self.assertAlmostEqual(overlap[start, 0], 0.002)
                            supports.append(abs(low[0] + high[0]) / 2)
                        else:
                            self.assertEqual(len(contacts), 0)
                    self.assertGreater(len(supports), 12)
                    self.assertLess(min(supports), half + 2.35)
                    self.assertGreater(max(supports), half + 3.35)
