"""Procedural curbside fire hydrants seated on the original sidewalk."""

import math
import random
from itertools import pairwise

import numpy as np

from parked_cars import cap_ring, draw_mesh, join_rings

HYDRANT_DECK = 0.14
HYDRANT_EXTENT = 0.205
HYDRANT_HEIGHT = 0.665


def hydrant_mesh(side, paint):
    angles = np.arange(12) * math.tau / 12
    cosine, sine = np.cos(angles), np.sin(angles)
    mesh = []
    seam = tuple(round(0.75 * value) for value in paint)

    def upright(z, radius):
        return np.column_stack((radius * cosine, radius * sine, np.full(12, z)))

    body = [
        upright(z, radius)
        for z, radius in (
            (0, 0.125),
            (0.035, 0.135),
            (0.073, 0.130),
            (0.092, 0.095),
            (0.445, 0.095),
            (0.475, 0.124),
            (0.503, 0.124),
            (0.554, 0.105),
            (0.594, 0.071),
            (0.604, 0.038),
        )
    ]
    cap_ring(mesh, body[0][::-1], seam)
    for i, (lower, upper) in enumerate(pairwise(body)):
        join_rings(mesh, lower, upper, seam if i in (1, 5) else paint)
    cap_ring(mesh, body[-1], paint)

    nut = [upright(z, r) for z, r in ((0.594, 0.035), (0.629, 0.035), (0.648, 0.024))]
    cap_ring(mesh, nut[0][::-1], seam)
    for lower, upper in pairwise(nut):
        join_rings(mesh, lower, upper, seam)
    cap_ring(mesh, nut[-1], seam)

    for dx, dy in ((-side, 0), (0, -1), (0, 1)):
        direction = np.array((dx, dy, 0))
        across = np.array((-dy, dx, 0))
        radial = cosine[:, None] * across + sine[:, None] * (0, 0, 1)
        center = np.array((0, 0, 0.338))
        end = 0.190 if dx else 0.170
        outlet = [
            center + distance * direction + radius * radial
            for distance, radius in (
                (0.063, 0.049),
                (end - 0.040, 0.049),
                (end - 0.024, 0.059),
                (end, 0.053),
            )
        ]
        cap_ring(mesh, outlet[0][::-1], paint)
        for i, (inner, outer) in enumerate(pairwise(outlet)):
            join_rings(mesh, inner, outer, seam if i == 1 else paint)
        cap_ring(mesh, outlet[-1], paint)
    return mesh


class CurbHydrants:
    """Two original painted castings placed on clear, level concrete."""

    def __init__(self, seed, half, block, *, trees=None, bicycles=None):
        rng = random.Random(f"curb-hydrants:{seed}")
        slabs = [
            (low[:2], high[:2])
            for low, high, mat in block.boxes
            if mat.name == "Sidewalk slabs" and high[2] == HYDRANT_DECK
        ]
        occupied = [(low, high) for low, high, _ in block.boxes]
        tubes = [] if trees is None else list(trees.branches)
        if bicycles is not None:
            tubes.extend(
                (a, b, radius) for parts in bicycles.bikes for a, b, radius, _ in parts
            )
        occupied.extend(
            (np.minimum(a, b) - radius, np.maximum(a, b) + radius)
            for a, b, radius in tubes
        )
        lows, highs = np.asarray(occupied).transpose(1, 0, 2)

        self.sites = []
        self.triangles = []
        self.shadow_masses = []
        for side, station in ((-1, 32), (1, 66)):
            x = side * (half + 0.54)
            candidates = list(range(station - 10, station + 11, 2))
            rng.shuffle(candidates)
            for y in candidates:
                origin = np.array((x, y, HYDRANT_DECK))
                low = origin - (HYDRANT_EXTENT, HYDRANT_EXTENT, 0)
                high = origin + (HYDRANT_EXTENT, HYDRANT_EXTENT, HYDRANT_HEIGHT)
                on_slab = any(
                    np.all(first <= low[:2]) and np.all(high[:2] <= last)
                    for first, last in slabs
                )
                overlap = np.minimum(highs, high) - np.maximum(lows, low)
                if not on_slab or np.any((overlap > 1e-9).all(axis=1)):
                    continue
                self.sites.append((x, y))
                paint = rng.choice(((153, 53, 43), (166, 62, 44)))
                self.triangles.extend(
                    (origin + triangle, rgb)
                    for triangle, rgb in hydrant_mesh(side, paint)
                )
                self.shadow_masses.extend(
                    (origin - (radius, radius, 0), origin + (radius, radius, height))
                    for radius, height in ((0.13, 0.085), (0.098, 0.604))
                )
                break

    def draw(self, camera, frame, depth, sun):
        draw_mesh(self.triangles, camera, frame, depth, sun)
