import unittest

import numpy as np

from render_street import Block, FacadePlot, FacadeReflections, Material


class SetbackReflectionTest(unittest.TestCase):
    def test_reflection_uses_the_near_surface_on_each_side(self):
        left = Material("Left wall", (0.6, 0.2, 0.2))
        setback = Material("Setback wall", (0.2, 0.2, 0.6))
        right = Material("Right wall", (0.2, 0.6, 0.2))
        marker = Material("Inset shutter", (0.7, 0.55, 0.1))
        plots = [
            FacadePlot(0, 3, 6, 5.4, left),
            FacadePlot(3, 7, 7.5, 7.2, setback),
            FacadePlot(7, 10, 6, 5.4, right),
        ]
        for side in (-1, 1):
            with self.subTest(side=side):
                block = Block()
                for plot in plots:
                    block.box(
                        plot.material,
                        side * (plot.depth + 0.5),
                        (plot.start + plot.end) / 2,
                        0,
                        1,
                        plot.end - plot.start,
                        plot.height,
                    )
                block.box(marker, side * 7.475, 4.6, 1.65, 0.05, 0.35, 0.6)
                block.frontages[side] = block.boxes
                block.setback_plots[side] = plots
                reflections = FacadeReflections(block, wall=6)
                points = np.array(
                    (
                        (-4 * side, 0, 2),
                        (-4 * side, 2.6, 2),
                        (-4 * side, 0, 8),
                        (-4 * side, 1, 2),
                        (-4 * side, 6.4, 2),
                        (-4 * side, 2.6, 6),
                    )
                )
                rays = np.array(
                    (
                        (side, 0.4, 0),
                        (side, 0.4, 0),
                        (side, 0.4, 0),
                        (side, 0, 0),
                        (side, -0.31, 0),
                        (side, 0.4, 0),
                    )
                )
                sample, hit = reflections.setbacks[side].sample(
                    points, rays, reflections.elevations[side], reflections.density
                )
                facade_light = 0.76 + 0.53 * max(0, -side * 0.68)
                right_wall_light = 0.76 + 0.53 * 0.36
                np.testing.assert_array_equal(
                    hit, [True, True, False, True, True, False]
                )
                np.testing.assert_allclose(
                    sample[0], np.array(marker.color) * facade_light
                )
                np.testing.assert_allclose(
                    sample[1], np.array(right.color) * right_wall_light
                )
                np.testing.assert_allclose(
                    sample[3], np.array(left.color) * facade_light
                )
                np.testing.assert_allclose(sample[4], np.array(left.color) * 0.76)
