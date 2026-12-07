import unittest

import numpy as np

from render_street import build


class DoorNumbersTest(unittest.TestCase):
    def test_number_plates_fit_on_the_leaf_and_follow_lot_order(self):
        settings = {
            "varied_stoops": True,
            "recessed_windows": True,
            "door_details": True,
            "front_gardens": True,
        }
        for seed in (571, 577):
            for narrow in (False, True):
                with self.subTest(seed=seed, narrow=narrow):
                    _, block = build(seed, narrow, door_numbers=True, **settings)
                    _, base = build(seed, narrow, **settings)
                    plates = []
                    unchanged = []
                    for low, high, mat in block.boxes:
                        if mat.name in block.door_numbers.labels:
                            plates.append((low, high, mat))
                        else:
                            unchanged.append((tuple(low), tuple(high), mat))
                    self.assertEqual(
                        unchanged,
                        [
                            (tuple(low), tuple(high), mat)
                            for low, high, mat in base.boxes
                        ],
                    )
                    numbers = {1: [], -1: []}
                    doors = [
                        (low, high)
                        for low, high, mat in base.boxes
                        if mat.name.startswith("Door ") and mat.name[-1].isdigit()
                    ]
                    self.assertEqual(len(plates), len(doors))
                    for (low, high, mat), (door_low, door_high) in zip(
                        plates, doors, strict=True
                    ):
                        side = -1 if low[0] < 0 else 1
                        numbers[side].append((low[1], int(mat.name.split()[-1])))
                        self.assertAlmostEqual(
                            high[0] if side > 0 else low[0],
                            door_low[0] if side > 0 else door_high[0],
                        )
                        self.assertTrue(np.all(door_low[1:] <= low[1:]))
                        self.assertTrue(np.all(door_high[1:] >= high[1:]))
                        self.assertGreater(low[2], 1.512)
                        self.assertLess(high[2], 1.66)
                    for side, row in numbers.items():
                        sequence = [number for _, number in sorted(row)]
                        self.assertEqual(sequence, sorted(set(sequence)))
                        self.assertTrue(all(n % 2 == (side < 0) for n in sequence))
                        self.assertEqual(
                            np.diff(sequence).tolist(), [2] * (len(row) - 1)
                        )

    def test_numbers_read_from_the_road_on_both_sides(self):
        _, block = build(571, False, door_numbers=True)
        checked = set()
        for low, high, material in block.boxes:
            bitmap = block.door_numbers.labels.get(material.name)
            if bitmap is None:
                continue
            sign = 1 if low[0] < 0 else -1
            if sign in checked:
                continue
            checked.add(sign)
            u, v = np.meshgrid(
                np.linspace(0, 1, bitmap.shape[0]),
                np.linspace(0, 1, bitmap.shape[1]),
                indexing="ij",
            )
            points = np.tile(low, (u.size, 1))
            points[:, 0] = high[0] if sign > 0 else low[0]
            points[:, 1] += (high[1] - low[1]) * (
                u.ravel() if sign > 0 else 1 - u.ravel()
            )
            points[:, 2] = high[2] - (high[2] - low[2]) * v.ravel()
            flat = np.full((len(points), 3), 55, dtype=np.uint8)
            painted = block.door_numbers.color(
                flat, points, material, low, high, 0, sign
            )
            expected = flat + bitmap.ravel()[:, None] * (2.45 * 55 + 37 - 55)
            np.testing.assert_allclose(painted, expected, atol=1.01, rtol=0)
            np.testing.assert_array_equal(
                block.door_numbers.color(flat, points, material, low, high, 0, -sign),
                flat,
            )
        self.assertEqual(checked, {-1, 1})
