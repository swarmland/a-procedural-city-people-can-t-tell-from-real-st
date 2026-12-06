"""CPU street renderer. Geometry is in metres, with positive Z pointing up."""

import argparse
import math
import random
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image


@dataclass(frozen=True)
class Material:
    name: str
    color: tuple
    variation: int = 0
    brick: bool = False


class Block:
    def __init__(self):
        self.boxes = []

    def box(self, mat, x, y, z, dx, dy, dz):
        low = np.array((x - dx / 2, y - dy / 2, z))
        high = np.array((x + dx / 2, y + dy / 2, z + dz))
        self.boxes.append((low, high, mat))


def build(seed, narrow):
    rng = random.Random(seed)
    block = Block()
    road = Material("Weathered asphalt", (0.080, 0.078, 0.074), 40)
    concrete = Material("Sidewalk slabs", (0.42, 0.38, 0.32), 9)
    stone = Material("Limestone", (0.55, 0.48, 0.38), 18)
    wood = Material("Painted wood", (0.76, 0.70, 0.58), 16)
    iron = Material("Iron", (0.036, 0.047, 0.046))
    pane = Material("Window glass", (0.12, 0.19, 0.21))
    bricks = [
        Material(f"Brick {i}", c, brick=True)
        for i, c in enumerate(
            (
                (0.36, 0.12, 0.066),
                (0.48, 0.18, 0.105),
                (0.31, 0.092, 0.052),
                (0.49, 0.28, 0.16),
            )
        )
    ]
    doors = [
        Material(f"Door {i}", c)
        for i, c in enumerate(
            (
                (0.08, 0.15, 0.12),
                (0.14, 0.106, 0.075),
                (0.19, 0.075, 0.06),
                (0.11, 0.15, 0.19),
            )
        )
    ]
    half = 2.8 if narrow else 4.3
    walk = 2.35
    block.box(road, 0, 48, -0.3, 250, 250, 0.3)
    for side in (-1, 1):
        wall = half + walk
        for j in range(-10, 62):
            block.box(concrete, side * (half + walk / 2), 2 * j, 0, walk, 1.985, 0.14)
            block.box(stone, side * (half + 0.065), 2 * j, 0, 0.13, 1.99, 0.155)

        def detail(mat, depth, y, z, thickness, span, tall, side=side, wall=wall):
            block.box(mat, side * (wall - depth), y, z, thickness, span, tall)

        start = -18
        while start < 119:
            width = rng.uniform(4.25, 5.6)
            floors = rng.choice((2, 2, 2, 3))
            height = 0.5 + 2.85 * floors
            mid = start + width / 2
            block.box(rng.choice(bricks), side * (wall + 3.5), mid, 0, 7, width, height)

            detail(stone, 0.035, mid, 0.14, 0.07, width, 0.42)
            for z, proj, tall in (
                (height - 0.32, 0.10, 0.14),
                (height - 0.17, 0.16, 0.12),
                (height - 0.05, 0.21, 0.10),
            ):
                detail(wood, proj / 2, mid, z, proj, width, tall)
            for floor in range(floors):
                for bay in range(3):
                    y = start + width * (bay + 0.5) / 3
                    if floor == 0 and bay == 0:
                        detail(wood, 0.06, y, 0.64, 0.12, 1.12, 2.21)
                        detail(rng.choice(doors), 0.135, y, 0.65, 0.035, 0.94, 2.02)
                        detail(pane, 0.159, y, 1.66, 0.02, 0.58, 0.73)
                        for step in range(3):
                            depth = (3 - step) * 0.29
                            detail(
                                stone,
                                depth / 2,
                                y,
                                0.14 + step * 0.17,
                                depth,
                                1.24,
                                0.17,
                            )
                        continue
                    z = 1.01 + floor * 2.85
                    detail(wood, 0.055, y, z, 0.11, 1.02, 1.60)
                    detail(pane, 0.117, y, z + 0.075, 0.018, 0.86, 1.45)
                    detail(wood, 0.132, y, z + 0.77, 0.027, 0.88, 0.05)
                    detail(stone, 0.09, y, z - 0.075, 0.19, 1.17, 0.075)
                    detail(stone, 0.06, y, z + 1.60, 0.12, 1.14, 0.105)
            detail(iron, 0.08, start + 0.12, 0.14, 0.11, 0.11, height - 0.4)
            start += width
    # A cross street closes the distant view.
    for j in range(-5, 6):
        block.box(rng.choice(bricks), j * 5, 128, 0, 5, 7, rng.uniform(6, 10))
    return half, block


class Camera:
    def __init__(self, half, heading):
        self.eye = np.array((-(half + 1), 0, 1.79))
        self.forward = np.array((0.32, 1.0, 0.018))
        if heading is not None:
            angle = math.radians(heading)
            self.forward = np.array((math.sin(angle), math.cos(angle), 0.018))
        self.forward /= np.linalg.norm(self.forward)
        self.right = np.cross(self.forward, (0, 0, 1))
        self.right /= np.linalg.norm(self.right)
        self.up = np.cross(self.right, self.forward)
        self.width, self.height = 1440, 810
        self.focal = self.width / (2 * math.tan(math.radians(34)))
        y, x = np.mgrid[: self.height, : self.width]
        self.rays = (
            self.forward
            + (x[:, :, None] + 0.5 - self.width / 2) / self.focal * self.right
            - (y[:, :, None] + 0.5 - self.height / 2) / self.focal * self.up
        )

    def bounds(self, low, high):
        corners = (
            np.array(
                [
                    (x, y, z)
                    for x in (low[0], high[0])
                    for y in (low[1], high[1])
                    for z in (low[2], high[2])
                ]
            )
            - self.eye
        )
        depth = corners @ self.forward
        if max(depth) < 0.01:
            return None
        if min(depth) <= 0.01:
            return np.s_[:, :]
        px = self.width / 2 + self.focal * (corners @ self.right) / depth
        py = self.height / 2 - self.focal * (corners @ self.up) / depth
        x0, x1 = max(0, math.floor(min(px))), min(self.width, math.ceil(max(px)))
        y0, y1 = max(0, math.floor(min(py))), min(self.height, math.ceil(max(py)))
        return np.s_[y0:y1, x0:x1] if x1 > x0 and y1 > y0 else None


def shade(mat, points, axis, sign, half):
    x, y, z = points.T
    color = np.array(mat.color)
    brightness = np.ones(len(x))
    if mat.brick:
        row = np.floor(z / 0.073)
        course = (y if axis == 0 else x) / 0.21 + 0.5 * (row % 2)
        brick = np.floor(course)
        brightness *= 0.72 + 0.25 * np.sin(brick * 65.13 + row * 15.712) ** 2
        mortar = ((course % 1) < 0.036) | ((z % 0.073) < 0.006)
        color = np.where(
            mortar[:, None], (0.38, 0.32, 0.26), brightness[:, None] * color
        )
        brightness[:] = 1
    elif mat.name == "Window glass":
        brightness *= 0.72 + 0.48 * np.clip((z + 0.4 * np.sin(y * 2)) / 7, 0, 1)
    if mat.variation or mat.brick:
        cell = np.floor(points * (mat.variation or 18))
        phase = cell[:, 0] * 12.9898 + cell[:, 1] * 78.233 + cell[:, 2] * 37.719
        grain = 2 * np.mod(np.sin(phase) * 43758.5453, 1) - 1
        brightness *= 1 + 0.10 * grain + 0.035 * np.sin(y * 3.2 + x * 4.8 + z * 0.8)
    # Directional daylight and a soft shadow from the sunward row on the pavement.
    light = 0.76 + 0.53 * max(0, sign * (0.68, -0.36, 0.64)[axis])
    if axis == 2 and sign > 0:
        edge = half + 2.35 - 4.7 + 0.23 * np.sin(y * 0.53)
        brightness *= 0.74 + 0.26 * np.clip((edge - x + 0.2) / 0.4, 0, 1)
    return np.uint8(
        np.clip((color * brightness[:, None] * light) ** (1 / 2.2) * 255, 0, 255)
    )


def render(seed, narrow, output, heading):
    half, block = build(seed, narrow)
    camera = Camera(half, heading)
    elevation = np.clip(camera.rays[:, :, 2], 0, 0.5) * 2
    sky = np.array((221, 225, 223)) + elevation[:, :, None] * np.array((-66, -34, -9))
    frame = sky.astype(np.uint8)
    depth = np.full(elevation.shape, np.inf)
    # Project each box to bound the ray/plane tests. Depth resolves all occlusions.
    for low, high, mat in block.boxes:
        rect = camera.bounds(low, high)
        if rect is None:
            continue
        rays = camera.rays[rect]
        for axis in range(3):
            if low[axis] > camera.eye[axis]:
                plane, sign = low[axis], -1
            elif high[axis] < camera.eye[axis]:
                plane, sign = high[axis], 1
            else:
                continue
            with np.errstate(divide="ignore"):
                t = (plane - camera.eye[axis]) / rays[:, :, axis]
            visible = (t > 0.01) & (t < depth[rect])
            for other in ((axis + 1) % 3, (axis + 2) % 3):
                coord = camera.eye[other] + t * rays[:, :, other]
                visible &= (coord >= low[other]) & (coord <= high[other])
            if visible.any():
                points = camera.eye + t[visible, None] * rays[visible]
                # The hit lies exactly on this face. A tiny negative Z at the road
                # would floor into the grain cell below the ground plane.
                points[:, axis] = plane
                frame[rect][visible] = shade(mat, points, axis, sign, half)
                depth[rect][visible] = t[visible]
    output.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(frame).resize((960, 540), Image.Resampling.LANCZOS).save(
        output, format="PNG"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", required=True, type=int)
    parser.add_argument("--narrow", action="store_true")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument(
        "--heading",
        type=float,
        help="View angle in degrees from the street axis toward the opposite sidewalk",
    )
    args = parser.parse_args()
    if args.heading is not None and not math.isfinite(args.heading):
        parser.error("--heading must be finite")
    render(args.seed, args.narrow, args.output, args.heading)
