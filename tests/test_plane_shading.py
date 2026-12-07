import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

import render_street


class GroundShadingTest(unittest.TestCase):
    def test_road_surface_samples_have_exact_zero_height(self):
        shade = render_street.shade
        ground_points = 0

        def inspect(mat, points, axis, sign, half):
            nonlocal ground_points
            if mat.name == "Weathered asphalt" and axis == 2 and sign == 1:
                ground_points += len(points)
                self.assertTrue(np.all(points[:, 2] == 0))
            return shade(mat, points, axis, sign, half)

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(render_street, "shade", inspect),
        ):
            render_street.render(33, False, Path(tmp) / "frontage.png", 82)
        self.assertGreater(ground_points, 0)
