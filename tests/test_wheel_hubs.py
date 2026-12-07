import unittest
from collections import Counter

import numpy as np

from parked_cars import ParkedCars, car_mesh


def mesh_signature(mesh):
    return Counter((tuple(map(tuple, triangle)), color) for triangle, color in mesh)


def boundary_edges(triangles):
    edges = Counter()
    for a, b, c in triangles:
        for edge in ((a, b), (b, c), (c, a)):
            edges[tuple(sorted(edge))] += 1
    return {edge for edge, count in edges.items() if count == 1}, max(edges.values())


class WheelHubTest(unittest.TestCase):
    def test_only_four_hub_discs_are_replaced_and_boundaries_match(self):
        original = mesh_signature(car_mesh(1.71, 4.07, (79, 95, 85)))
        detailed = mesh_signature(car_mesh(1.71, 4.07, (79, 95, 85), wheel_hubs=True))
        removed = original - detailed
        added = detailed - original
        self.assertEqual(removed.total(), 48)
        self.assertEqual({color for _, color in removed}, {(135, 139, 136)})
        self.assertEqual(added.total(), 432)

        prior_edges, _ = boundary_edges(vertices for vertices, _ in removed.elements())
        new_edges, max_uses = boundary_edges(
            vertices for vertices, _ in added.elements()
        )
        self.assertEqual(len(prior_edges), 48)
        self.assertEqual(new_edges, prior_edges)
        self.assertEqual(max_uses, 2)

        for vertices, _ in added:
            triangle = np.asarray(vertices)
            normal = np.cross(triangle[1] - triangle[0], triangle[2] - triangle[0])
            self.assertGreater(normal[0] * triangle[0, 0], 0)
            self.assertGreater(np.min(np.abs(triangle[:, 0])), 1.71 / 2 - 0.018)
            self.assertLessEqual(
                np.max(np.abs(triangle[:, 0])), 1.71 / 2 - 0.012 + 1e-12
            )

    def test_hub_details_preserve_parking_and_shadows(self):
        for half in (2.8, 4.3):
            with self.subTest(half=half):
                kwargs = {"varied": True, "bumper_details": True, "side_mirrors": True}
                original = ParkedCars(1031, half, **kwargs)
                detailed = ParkedCars(1031, half, wheel_hubs=True, **kwargs)
                self.assertEqual(original.sites, detailed.sites)
                np.testing.assert_array_equal(
                    original.shadow_masses, detailed.shadow_masses
                )
                removed = mesh_signature(original.triangles) - mesh_signature(
                    detailed.triangles
                )
                self.assertEqual(removed.total(), 4 * 48)
                self.assertEqual({color for _, color in removed}, {(135, 139, 136)})
