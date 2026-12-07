import math
import unittest

import numpy as np

from render_street import filtered_asphalt_grain


class AsphaltFilteringTest(unittest.TestCase):
    @staticmethod
    def integrate(x, y, width, length):
        x0, x1 = x - width / 2, x + width / 2
        y0, y1 = y - length / 2, y + length / 2
        total = 0
        for ax in range(math.floor(x0), math.ceil(x1)):
            for ay in range(math.floor(y0), math.ceil(y1)):
                area = (min(x1, ax + 1) - max(x0, ax)) * (min(y1, ay + 1) - max(y0, ay))
                value = (
                    2 * ((math.sin(ax * 12.9898 + ay * 78.233) * 43758.5453) % 1) - 1
                )
                total += area * value
        weight = min(1, max(0, 3 - max(width, length)))
        return total / (width * length) * weight**2 * (3 - 2 * weight)

    def test_integrates_known_cells_including_negative_boundaries(self):
        entries = (
            (0.4, 0.5, 0.2, 0.3),
            (1.0, -0.55, 0.48, 0.23),
            (-1.11, -2.56, 2.97, 2.64),
            (6.31, -3.54, 1.88, 2.44),
            (3.0, 2.0, 2.0, 1.0),
        )
        x, y, width, length = np.array(entries).T
        points = np.column_stack((x / 40, y / 40, np.zeros(len(entries))))
        footprint = np.column_stack((width / 40, length / 40))
        actual = filtered_asphalt_grain(points, footprint, 40)
        expected = [self.integrate(*entry) for entry in entries]
        np.testing.assert_allclose(actual, expected, atol=1e-11, rtol=0)

    def test_grain_fades_continuously_to_zero_at_three_cells(self):
        widths = np.array((1.99999, 2, 2.00001, 2.95, 2.99999, 3, 3.01, 90))
        points = np.tile((0.014, 0.027, 0), (len(widths), 1))
        footprints = np.column_stack((widths / 40, np.full(len(widths), 0.045)))
        result = filtered_asphalt_grain(points, footprints, 40)
        self.assertLess(np.max(np.abs(result[:3] - result[1])), 1e-5)
        self.assertLess(abs(result[4]), abs(result[3]))
        np.testing.assert_array_equal(result[-3:], np.zeros(3))
