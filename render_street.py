"""CPU street renderer. Geometry is in metres, with positive Z pointing up."""

import argparse
import math
import random
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

STOREY_HEIGHT = 2.85
WINDOW_SILL = 1.01
WINDOW_SPAN = 1.02
WINDOW_HEIGHT = 1.60
WINDOW_INTERIOR = (0.028, 0.033, 0.035)
REVEAL_DEPTH = 0.24
SUN = (0.68, -0.36, 0.64)
BRICK_COURSE = 0.073
BRICK_WIDTH = 0.21
MORTAR_BED = 0.006
BRICK_MORTAR_COLOR = (0.38, 0.32, 0.26)
MORTAR_HEAD = 0.036
DOWNSPOUT_RADIUS = 0.047
SIDEWALK_SLABS = range(-10, 62)
CROSS_STREET_NEAR = 126.0
CROSS_STREET_FAR = 136.5
SECOND_BLOCK_END = 200.0
FAR_ROAD_END = 430.0
DETAILED_STREET_FLAGS = (
    "glazing",
    "road_repairs",
    "roof_shadows",
    "varied_stoops",
    "street_utilities",
    "masonry_weathering",
    "recessed_windows",
    "leaf_off_trees",
    "front_gardens",
    "varied_cars",
    "facade_shadows",
    "brick_filtering",
    "sidewalk_slabs",
    "door_details",
    "varied_rooflines",
    "directional_clouds",
    "stoop_railings",
    "window_shades",
)


def daylight_direction(azimuth, altitude):
    """Return a vector pointing toward the sun for optional degree angles."""
    if azimuth is None and altitude is None:
        return None
    if azimuth is None:
        azimuth = math.degrees(math.atan2(SUN[0], SUN[1]))
    if altitude is None:
        altitude = math.degrees(math.atan2(SUN[2], math.hypot(*SUN[:2])))
    if (
        not math.isfinite(azimuth)
        or not math.isfinite(altitude)
        or not 1 <= altitude <= 90
    ):
        raise ValueError(
            "Sun azimuth must be finite and altitude must be between 1 and 90 degrees"
        )
    bearing, height = math.radians(azimuth % 360), math.radians(altitude)
    length = math.cos(height)
    components = (
        math.sin(bearing) * length,
        math.cos(bearing) * length,
        math.sin(height),
    )
    return tuple(
        0.0 if abs(component) < 1e-12 else component for component in components
    )


@dataclass(frozen=True)
class Material:
    name: str
    color: tuple
    variation: int = 0
    brick: bool = False
    mortar_color: tuple = BRICK_MORTAR_COLOR


@dataclass(frozen=True)
class FacadePlot:
    start: float
    end: float
    depth: float
    height: float
    material: Material


@dataclass(frozen=True)
class CurbRamp:
    left: float
    right: float
    sidewalk_y: float
    road_y: float
    material: Material

    @property
    def slope(self):
        return 0.14 / (self.sidewalk_y - self.road_y)

    def draw(self, camera, frame, depth, half, lighting, shadows, sidewalk):
        near, far = sorted((self.sidewalk_y, self.road_y))
        rect = camera.bounds((self.left, near, 0), (self.right, far, 0.14))
        if rect is None:
            return
        rays = camera.rays[rect]
        slope = self.slope
        denominator = rays[..., 2] - slope * rays[..., 1]
        t = np.divide(
            slope * (camera.eye[1] - self.road_y) - camera.eye[2],
            denominator,
            out=np.zeros_like(denominator),
            where=denominator < 0,
        )
        x = camera.eye[0] + t * rays[..., 0]
        y = camera.eye[1] + t * rays[..., 1]
        visible = (
            (t > 0.01)
            & (t < depth[rect])
            & (x >= self.left)
            & (x <= self.right)
            & (y >= near)
            & (y <= far)
        )
        if not visible.any():
            return
        points = np.column_stack(
            (x[visible], y[visible], slope * (y[visible] - self.road_y))
        )
        length = math.hypot(1, slope)
        shading = {**lighting, "normal": (0, -slope / length, 1 / length)}
        if shadows is not None:
            shading["shadowed"] = shadows.pavement_shade(points)
        color = shade(self.material, points, 2, 1, half, **shading)
        if sidewalk is not None:
            color = sidewalk.color(color, points)
        frame[rect][visible] = color
        depth[rect][visible] = t[visible]


@dataclass(frozen=True)
class MarketAwning:
    x: float
    wall_y: float

    width = 3.84
    reach = 0.56
    rear_height = 2.73
    front_height = 2.53
    valance_bottom = 2.49
    stripe = 0.24

    @property
    def slope(self):
        return (self.rear_height - self.front_height) / self.reach

    def shadow(self, points, sun):
        sx, sy, sz = sun
        denominator = sz - self.slope * sy
        if denominator <= 1e-10:
            return np.zeros(len(points), dtype=bool)
        x, y, z = points.T
        distance = (self.rear_height + self.slope * (y - self.wall_y) - z) / denominator
        return (
            (distance > 1e-6)
            & (abs(x + sx * distance - self.x) <= self.width / 2)
            & (y + sy * distance >= self.wall_y - self.reach)
            & (y + sy * distance <= self.wall_y)
        )

    def add_brackets(self, block):
        frame = Material("Market awning frame", (0.093, 0.080, 0.067))
        dark = Material("Market awning dark canvas", (0.35, 0.115, 0.082), 9)
        light = Material("Market awning pale canvas", (0.69, 0.55, 0.36), 9)
        block.box(frame, self.x, self.wall_y - 0.014, 2.715, 3.92, 0.034, 0.030)
        for side in (-1, 1):
            block.box(
                frame,
                self.x + side * 1.77,
                self.wall_y - 0.276,
                2.514,
                0.034,
                0.56,
                0.022,
            )
        for i in range(16):
            stripe_x = self.x - self.width / 2 + (i + 0.5) * self.stripe
            block.box(
                dark if i % 2 == 0 else light,
                stripe_x,
                self.wall_y - self.reach,
                self.valance_bottom,
                self.stripe,
                0.024,
                self.front_height - self.valance_bottom,
            )

    def draw(self, camera, frame, depth, sun):
        left, right = self.x - self.width / 2, self.x + self.width / 2
        forward = self.wall_y - self.reach
        rect = camera.bounds(
            (left, forward, self.front_height), (right, self.wall_y, self.rear_height)
        )
        if rect is None:
            return
        normal = np.array((0, -self.slope, 1))
        rays = camera.rays[rect]
        denominator = rays @ normal
        distance = np.divide(
            self.rear_height
            + self.slope * (camera.eye[1] - self.wall_y)
            - camera.eye[2],
            denominator,
            out=np.zeros_like(denominator),
            where=abs(denominator) > 1e-10,
        )
        x = camera.eye[0] + distance * rays[..., 0]
        y = camera.eye[1] + distance * rays[..., 1]
        hit = (
            (distance > 0.01)
            & (distance < depth[rect])
            & (x >= left)
            & (x <= right)
            & (y >= forward)
            & (y <= self.wall_y)
        )
        if not hit.any():
            return
        step = rays[..., 0][hit] / denominator[hit]
        dx = abs(camera.right[0] - step * (camera.right @ normal))
        dy = abs(camera.up[0] - step * (camera.up @ normal))
        footprint = np.maximum(1e-8, (dx + dy) * distance[hit] / camera.focal)
        dark = periodic_coverage(x[hit] - left, footprint, 2 * self.stripe, 0.5)
        color = np.array((224, 204, 169)) + dark[:, None] * np.array((-61, -107, -88))
        direct = (normal @ sun) / np.linalg.norm(normal)
        sky = np.where(denominator[hit] < 0, 0.77 + 0.23 * max(0, direct), 0.76)
        texture = 0.99 + 0.017 * np.sin(24 * x[hit] + 41 * y[hit])
        frame[rect][hit] = np.uint8(np.clip(color * (sky * texture)[:, None], 0, 255))
        depth[rect][hit] = distance[hit]


class Block:
    def __init__(self):
        self.boxes = []
        self.frontages = {}
        self.shadow_envelopes = []
        self.setback_plots = {}
        self.railings = None
        self.shrubs = None
        self.curb_ramps = []
        self.curb_boxes = {}
        self.door_numbers = None
        self.stoop_steps = set()
        self.downspouts = {}
        self.brick_arches = {}
        self.window_box_leaves = []
        self.storefront_label = None
        self.storefront_display = []
        self.market_awning = None

    def box(self, mat, x, y, z, dx, dy, dz, *, shadow_only=False):
        low = np.array((x - dx / 2, y - dy / 2, z))
        high = np.array((x + dx / 2, y + dy / 2, z + dz))
        boxes = self.shadow_envelopes if shadow_only else self.boxes
        boxes.append((low, high, mat))

    def curb(self, stone, side, half, y, span):
        self.curb_boxes[len(self.boxes)] = -side
        self.box(stone, side * (half + 0.065), y, 0, 0.13, span, 0.155)


def masonry_front(detail, brick, start, width, height, floors, door_bay):
    def fill(left, right, bottom, top):
        detail(
            brick,
            -REVEAL_DEPTH / 2,
            (left + right) / 2,
            bottom,
            REVEAL_DEPTH,
            right - left,
            top - bottom,
        )

    end = start + width
    bottom = 0
    for floor in range(floors):
        sill = WINDOW_SILL + floor * STOREY_HEIGHT
        lintel = sill + WINDOW_HEIGHT
        fill(start, end, bottom, sill)
        left = start
        for bay in range(3):
            if floor == 0 and bay == door_bay:
                continue
            center = start + width * (bay + 0.5) / 3
            fill(left, center - WINDOW_SPAN / 2, sill, lintel)
            left = center + WINDOW_SPAN / 2
        fill(left, end, sill, lintel)
        bottom = lintel
    fill(start, end, bottom, height)


def recessed_sash(detail, wood, pane, y, z):
    rail = 0.075
    # The rear of the frame overlaps the glass so oblique rays cannot see a slit.
    depth = -0.19
    thickness = 0.09
    for offset in (0, WINDOW_HEIGHT - rail):
        detail(wood, depth, y, z + offset, thickness, WINDOW_SPAN, rail)
    for side in (-1, 1):
        detail(
            wood,
            depth,
            y + side * (WINDOW_SPAN - rail) / 2,
            z + rail,
            thickness,
            rail,
            WINDOW_HEIGHT - 2 * rail,
        )
    detail(
        pane, -0.22, y, z + rail, 0.02, WINDOW_SPAN - 2 * rail, WINDOW_HEIGHT - 2 * rail
    )
    detail(wood, depth, y, z + 0.77, thickness, WINDOW_SPAN - 2 * rail, 0.05)


def add_basement_windows(block, openings):
    """Cut shallow openings in the visible facing while retaining its façade records."""
    sash = Material("Basement sash", (0.14, 0.125, 0.10), 13)
    glass = Material("Basement glass", (0.040, 0.048, 0.050), 7)
    for index, center, width in openings:
        low, high, stone = block.boxes[index]
        left, right = center - width / 2, center + width / 2
        sill, lintel = 0.225, 0.475

        def section(material, x_bounds, y0, y1, z0, z1):
            x0, x1 = x_bounds
            return np.array((x0, y0, z0)), np.array((x1, y1, z1)), material

        face = low[0], high[0]
        block.boxes[index] = section(stone, face, low[1], left, low[2], high[2])
        block.boxes.extend(
            (
                section(stone, face, right, high[1], low[2], high[2]),
                section(stone, face, left, right, low[2], sill),
                section(stone, face, left, right, lintel, high[2]),
            )
        )
        streetward = 1 if low[0] < 0 else -1
        wall = low[0] if streetward > 0 else high[0]
        pane_x = sorted((wall + streetward * 0.003, wall + streetward * 0.012))
        rail_x = sorted((wall + streetward * 0.010, wall + streetward * 0.030))
        rail = 0.031
        block.boxes.extend(
            (
                section(glass, pane_x, left, right, sill, lintel),
                section(sash, rail_x, left, right, sill, sill + rail),
                section(sash, rail_x, left, right, lintel - rail, lintel),
                section(sash, rail_x, left, left + rail, sill + rail, lintel - rail),
                section(sash, rail_x, right - rail, right, sill + rail, lintel - rail),
                section(sash, rail_x, center - 0.011, center + 0.011, sill, lintel),
            )
        )


def add_window_units(block, placements, recessed):
    """Seat condenser housings on the lower edge of selected upper sashes."""
    grille = Material("Window AC grille", (0.11, 0.13, 0.125), 9)
    louvers = Material("Window AC louvers", (0.26, 0.28, 0.27))
    back = -0.205 if recessed else 0.085
    front = 0.265
    for side, wall, y, sill, width, tone in placements:
        housing = Material("Window AC housing", (tone, 0.98 * tone, 0.92 * tone), 12)
        pieces = [
            (housing, (back + front) / 2, 0, front - back, width, 0.315),
            (grille, 0.270, 0.050, 0.018, width - 0.10, 0.212),
        ]
        pieces.extend(
            (louvers, 0.280, z, 0.006, width - 0.10, 0.009)
            for z in (0.081, 0.118, 0.155, 0.192, 0.229)
        )
        for mat, depth, bottom, thickness, span, height in pieces:
            block.box(
                mat, side * (wall - depth), y, sill + bottom, thickness, span, height
            )


def add_downspout_straps(block):
    strap = Material("Downspout strap", (0.075, 0.085, 0.080), 14)
    for index, heights in block.downspouts.items():
        low, high, _ = block.boxes[index]
        x, y = (low[:2] + high[:2]) / 2
        side = -1 if x < 0 else 1
        for height in heights:
            block.box(strap, x + side * 0.052, y, height - 0.022, 0.064, 0.046, 0.044)


def garden_fence(detail, depth, center, span, cap_top):
    """Place open ironwork along the centerline of a stone wall cap."""
    if span < 0.32:
        return
    iron = Material("Garden fence iron", (0.041, 0.046, 0.043), 8)
    length = span - 0.12
    intervals = max(2, math.ceil(length / 0.16))
    for index in range(intervals + 1):
        y = center + length * (index / intervals - 0.5)
        end = index in (0, intervals)
        thickness, height = (0.037, 0.49) if end else (0.019, 0.455)
        detail(iron, depth, y, cap_top, thickness, thickness, height)
    for height in (0.095, 0.410):
        detail(iron, depth, center, cap_top + height, 0.024, length, 0.021)


def front_garden(
    detail, start, width, setback, doorway, stair_width, *, plant=None, fence=False
):
    path = Material("Garden path", (0.42, 0.38, 0.32), 9)
    soil = Material("Garden soil", (0.14, 0.106, 0.068), 14)
    planting = Material("Garden groundcover", (0.135, 0.188, 0.081), 13)
    wall = Material("Garden retaining wall", (0.30, 0.275, 0.226), 18)
    cap = Material("Garden wall cap", (0.45, 0.405, 0.33), 18)
    soil_top, cover_depth = 0.26, 0.035
    path_width = stair_width + 0.14
    detail(path, setback / 2, doorway, 0, setback, path_width, 0.14)
    for left, right in (
        (start + 0.04, doorway - path_width / 2),
        (doorway + path_width / 2, start + width - 0.04),
    ):
        span = right - left
        if span < 0.18:
            continue
        center = (left + right) / 2
        detail(soil, (setback - 0.22) / 2, center, 0, setback - 0.22, span, soil_top)
        detail(
            planting,
            (setback - 0.22) / 2,
            center,
            soil_top,
            setback - 0.22,
            span,
            cover_depth,
        )
        if plant is not None:
            plant(setback - 0.22, left, right, soil_top + cover_depth)
        detail(wall, setback - 0.11, center, 0, 0.22, span, 0.31)
        detail(cap, setback - 0.11, center, 0.31, 0.22, span, 0.055)
        if fence:
            garden_fence(detail, setback - 0.11, center, span, 0.365)


def door_millwork(detail, paint, center, divided, latch_side, brass):
    """Set shallow panel profiles and a latch on the front of the existing leaf."""
    panel = Material("Door panel", tuple(channel * 0.82 for channel in paint.color))
    molding = Material("Door molding", tuple(channel * 1.16 for channel in paint.color))
    hardware = Material(
        "Door hardware", (0.34, 0.205, 0.075) if brass else (0.07, 0.062, 0.052)
    )
    centers, width = (
        ((center - 0.166, center + 0.166), 0.27) if divided else ((center,), 0.60)
    )
    for y in centers:
        detail(panel, 0.153, y, 0.83, 0.005, width, 0.66)
        for z in (0.81, 1.49):
            detail(molding, 0.158, y, z, 0.016, width + 0.044, 0.022)
        for edge in (y - width / 2 - 0.011, y + width / 2 + 0.011):
            detail(molding, 0.158, edge, 0.832, 0.016, 0.022, 0.658)
    latch_y = center + latch_side * 0.373
    detail(hardware, 0.157, latch_y, 1.40, 0.014, 0.068, 0.14)
    detail(hardware, 0.181, latch_y, 1.466, 0.035, 0.055, 0.052)


def add_door_transoms(block, placements):
    """Seat short divided glass panels in the original entrance heads."""
    frame = Material("Transom frame", (0.52, 0.46, 0.36), 16)
    bottom, height, rail = 2.50, 0.275, 0.038
    for side, wall, center, width, divisions, tint in placements:
        pane = Material("Transom glass", tint, 5)
        clear = width - 2 * rail
        pieces = [
            (frame, 0.150, center, bottom, 0.072, width, rail),
            (frame, 0.150, center, bottom + height - rail, 0.072, width, rail),
            (
                pane,
                0.166,
                center,
                bottom + rail - 0.006,
                0.014,
                clear + 0.012,
                height - 2 * rail + 0.012,
            ),
        ]
        pieces.extend(
            (
                frame,
                0.150,
                center + sign * (width - rail) / 2,
                bottom + rail,
                0.072,
                rail,
                height - 2 * rail,
            )
            for sign in (-1, 1)
        )
        pieces.extend(
            (
                frame,
                0.175,
                center + clear * (i / divisions - 0.5),
                bottom + rail,
                0.022,
                0.021,
                height - 2 * rail,
            )
            for i in range(1, divisions)
        )
        for mat, depth, y, z, thickness, span, rise in pieces:
            block.box(mat, side * (wall - depth), y, z, thickness, span, rise)


def add_entry_lantern(detail, center):
    metal = Material("Entry lantern metal", (0.044, 0.043, 0.037), 15)
    glass = Material("Entry lantern glass", (0.15, 0.13, 0.104), 6)
    mount = Material("Entry lantern mount", (0.038, 0.037, 0.032), 15)
    detail(mount, 0.016, center, 1.797, 0.036, 0.106, 0.20)
    detail(metal, 0.066, center, 1.823, 0.079, 0.030, 0.037)
    detail(metal, 0.127, center, 1.809, 0.107, 0.128, 0.024)
    detail(glass, 0.127, center, 1.833, 0.087, 0.105, 0.114)
    for offset in (-0.054, 0.054):
        detail(metal, 0.127, center + offset, 1.831, 0.101, 0.010, 0.123)
    for depth, z, thickness, span, height in (
        (0.127, 1.947, 0.111, 0.130, 0.026),
        (0.127, 1.973, 0.091, 0.105, 0.023),
        (0.127, 1.996, 0.062, 0.077, 0.018),
    ):
        detail(metal, depth, center, z, thickness, span, height)


def add_window_box(detail, side, wall, y, z, rng, leaves):
    iron = Material("Window box bracket", (0.055, 0.051, 0.049), 12)
    wood = Material(
        "Window box wood",
        rng.choice(((0.15, 0.20, 0.15), (0.23, 0.13, 0.09), (0.193, 0.18, 0.15))),
        13,
    )
    soil = Material("Window box soil", (0.088, 0.065, 0.044), 17)
    bottom = z - 0.14
    for offset in (-0.24, 0.24):
        detail(iron, 0.129, y + offset, bottom - 0.08, 0.262, 0.026, 0.08)
    detail(wood, 0.265, y, bottom, 0.150, 0.78, 0.075)
    detail(wood, 0.267, y, z - 0.066, 0.156, 0.82, 0.013)
    detail(soil, 0.266, y, z - 0.065, 0.126, 0.73, 0.008)
    for offset in (-0.28, -0.16, -0.04, 0.08, 0.20, 0.29):
        depth = rng.uniform(0.238, 0.278)
        center = np.array(
            (side * (wall - depth), y + offset, z - rng.uniform(0.038, 0.047))
        )
        radii = np.array(
            (
                rng.uniform(0.025, 0.047),
                rng.uniform(0.049, 0.070),
                rng.uniform(0.022, 0.034),
            )
        )
        tone = rng.uniform(0.77, 1.14)
        leaves.append((center, radii, tone * np.array((0.105, 0.165, 0.054))))


class GardenShrubs:
    """Clusters of small leaf volumes above the existing groundcover."""

    def __init__(self, seed):
        self.rng = random.Random(f"garden-shrubs:{seed}")
        self.leaves = []

    def plant(self, side, wall, bed_depth, left, right, ground):
        span = right - left
        if span < 0.54 or self.rng.random() >= 0.78:
            return
        radius = min(self.rng.uniform(0.19, 0.29), 0.35 * span, 0.35 * bed_depth)
        height = self.rng.uniform(0.23, 0.39)
        x = side * (wall - bed_depth / 2)
        y = self.rng.uniform(left + radius, right - radius)
        angle = self.rng.uniform(0, 2 * math.pi)
        rgb = np.asarray(
            self.rng.choice(
                ((0.062, 0.127, 0.044), (0.084, 0.144, 0.056), (0.078, 0.115, 0.041))
            )
        )
        for turn in range(4):
            direction = angle + turn * math.pi / 2
            center = np.asarray(
                (
                    x + 0.35 * radius * math.cos(direction),
                    y + 0.35 * radius * math.sin(direction),
                    ground + 0.43 * height,
                )
            )
            radii = np.asarray((0.59 * radius, 0.61 * radius, 0.46 * height))
            self.leaves.append((center, radii, rgb * self.rng.uniform(0.84, 1.15)))
        self.leaves.append(
            (
                np.array((x, y, ground + 0.65 * height)),
                np.array((0.60 * radius, 0.59 * radius, 0.43 * height)),
                rgb,
            )
        )

    def draw(self, camera, frame, depth, sun):
        draw_leaf_volumes(self.leaves, camera, frame, depth, sun)


def draw_leaf_volumes(leaves, camera, frame, depth, sun):
    for center, radii, rgb in leaves:
        rect = camera.bounds(center - radii, center + radii)
        if rect is None:
            continue
        origin = (camera.eye - center) / radii
        rays = camera.rays[rect] / radii
        ray_sq = np.sum(rays * rays, axis=-1)
        slope = rays @ origin
        discriminant = slope * slope - ray_sq * (origin @ origin - 1)
        distance = (-slope - np.sqrt(np.maximum(0, discriminant))) / ray_sq
        visible = (discriminant >= 0) & (distance > 0.01) & (distance < depth[rect])
        scaled = origin + rays[visible] * distance[visible, None]
        normals = scaled / radii
        normals /= np.linalg.norm(normals, axis=1, keepdims=True)
        light = 0.59 + 0.41 * np.maximum(0, normals @ sun)
        x, y, z = scaled.T
        fine = 0.9 + 0.13 * np.sin(17 * x + 23 * y) * np.cos(21 * z - 6 * y)
        frame[rect][visible] = np.uint8(
            (rgb * (light * fine)[:, None]) ** (1 / 2.2) * 255
        )
        depth[rect][visible] = distance[visible]


class StoopRailings:
    """Paired rails with posts placed at tread centers."""

    post_radius = 0.015
    rail_radius = 0.022

    def __init__(self):
        self.segments = []

    def add(self, side, wall, doorway, steps, tread, rise, stair_width):
        inset = stair_width / 2 - 0.042
        for y in (doorway - inset, doorway + inset):
            tops = []
            for step in range(steps):
                x = side * (wall - (steps - step - 0.5) * tread)
                bottom = np.array((x, y, 0.14 + (step + 1) * rise))
                top = bottom + (0, 0, 0.81)
                self.segments.append((bottom, top, self.post_radius))
                tops.append(top)
            self.segments.append((tops[0], tops[-1], self.rail_radius))

    def draw(self, camera, frame, depth, sun):
        for start, end, radius in self.segments:
            hit = segment_hit(camera, depth, start, end, radius)
            if hit is None:
                continue
            rect, visible, distance, gap = hit
            ambient = np.clip(gap[visible] @ sun / radius, -0.7, 0.9)
            brightness = 43 + 13 * ambient
            frame[rect][visible] = np.uint8(brightness[:, None] * (1, 0.98, 0.94))
            depth[rect][visible] = distance[visible]


def add_corner_storefront(detail, threshold):
    millwork = Material("Storefront painted wood", (0.062, 0.126, 0.102), 11)
    glazing = Material("Storefront display glass", (0.074, 0.111, 0.119))
    brass = Material("Storefront brass", (0.28, 0.181, 0.082))
    fascia = Material("Storefront fascia", (0.095, 0.164, 0.133), 9)
    sill = Material("Storefront threshold", threshold.color, threshold.variation)
    detail(millwork, 0, 0.285, 0.092, 0.094, 3.88, 2.10)
    detail(sill, 0, 0.14, 0.33, 0.33, 1.16, 0.145)
    detail(glazing, 0, 0.41, 0.112, 0.027, 0.76, 1.57)
    detail(millwork, 0, 1.05, 0.126, 0.03, 0.79, 0.059)
    detail(brass, 0.29, 1.08, 0.146, 0.026, 0.048, 0.18)
    panes = []
    for x in (-1.18, 1.18):
        panes.append(detail(glazing, x, 0.762, 0.110, 0.025, 1.27, 1.32))
        detail(millwork, x, 0.742, 0.13, 0.035, 1.33, 0.055)
        detail(millwork, x, 0.793, 0.124, 0.03, 0.040, 1.25)
    detail(fascia, 0, 2.151, 0.129, 0.041, 3.72, 0.277)
    detail(millwork, 0, 2.428, 0.151, 0.064, 3.86, 0.053)
    return panes


def second_block_openings(
    block, origin, axis, sign, width, floors, door_bay, stone, *, storefront=False
):
    """Place shallow window and door details against either frontage axis."""
    glass = Material("Distant glazing", (0.068, 0.082, 0.085))
    frame = Material("Distant window frame", (0.49, 0.43, 0.35), 8)
    door = Material("Distant door", (0.085, 0.128, 0.116), 9)
    threshold = Material("Distant threshold", stone.color, stone.variation)

    def detail(mat, along, z, projection, depth, span, height):
        center = list(origin)
        sizes = [span, span]
        center[axis] += sign * (projection - depth / 2)
        center[1 - axis] += along
        sizes[axis] = depth
        block.box(mat, *center, z, *sizes, height)
        return len(block.boxes) - 1

    if storefront:
        block.storefront_display = add_corner_storefront(detail, threshold)
        label = Image.new("L", (320, 46))
        draw = ImageDraw.Draw(label)
        draw.text(
            (160, 22),
            "CORNER MARKET",
            fill=255,
            font=ImageFont.load_default(size=34),
            anchor="mm",
        )
        block.storefront_label = np.asarray(label).T / 255
    for bay in range(3):
        along = (bay - 1) * width * 0.29
        for floor in range(1 if storefront else 0, floors):
            if floor == 0 and bay == door_bay:
                detail(frame, along, 0.29, 0.09, 0.09, 1.10, 2.10)
                detail(door, along, 0.29, 0.105, 0.035, 0.91, 1.99)
                detail(glass, along, 1.74, 0.118, 0.028, 0.65, 0.44)
                detail(threshold, along, 0.14, 0.38, 0.38, 1.14, 0.15)
                continue
            z = WINDOW_SILL + floor * STOREY_HEIGHT
            detail(frame, along, z, 0.085, 0.085, 0.97, 1.49)
            detail(glass, along, z + 0.066, 0.104, 0.031, 0.82, 1.35)
            detail(frame, along, z + 0.72, 0.117, 0.026, 0.84, 0.044)
            detail(stone, along, z - 0.075, 0.142, 0.142, 1.04, 0.075)


def build_cross_street(
    block,
    half,
    walk,
    concrete,
    stone,
    bricks,
    rng,
    recessed,
    curb_ramps,
    storefront_side,
    market_awning,
):
    """Build corner frontages around an open crossing and a second block."""
    wall = half + walk
    frontage = CROSS_STREET_FAR + walk

    def masonry(x, y, width, depth, height):
        block.box(rng.choice(bricks), x, y, 0, width, depth, height)
        if recessed:
            block.shadow_envelopes.append(block.boxes[-1])

    near_walk_end = 2 * SIDEWALK_SLABS[-1] + 0.99
    near_span = CROSS_STREET_NEAR - near_walk_end
    far_span = SECOND_BLOCK_END - CROSS_STREET_FAR
    for side in (-1, 1):
        walk_x = side * (half + walk / 2)
        for y, span, road_y, direction in (
            (near_walk_end + near_span / 2, near_span, CROSS_STREET_NEAR, -1),
            (CROSS_STREET_FAR + far_span / 2, far_span, CROSS_STREET_FAR, 1),
        ):
            if curb_ramps:
                ramp_run = 1.35
                ramp_y = road_y + direction * ramp_run / 2
                walk_end = road_y + direction * ramp_run
                inner, outer = 0.84, walk - 0.18
                block.box(
                    concrete,
                    walk_x,
                    y + direction * ramp_run / 2,
                    0,
                    walk,
                    span - ramp_run,
                    0.14,
                )
                # Leave a level strip under the curb and corner signpost.
                for first, last in ((0, inner), (outer, walk)):
                    x = side * (half + (first + last) / 2)
                    block.box(concrete, x, ramp_y, 0, last - first, ramp_run, 0.14)
                left, right = sorted((side * (half + inner), side * (half + outer)))
                block.curb_ramps.append(
                    CurbRamp(left, right, walk_end, road_y, concrete)
                )
            else:
                block.box(concrete, walk_x, y, 0, walk, span, 0.14)
            block.curb(stone, side, half, y, span)
        block.box(
            concrete, side * (wall + 10), CROSS_STREET_FAR + walk / 2, 0, 20, walk, 0.14
        )
        for index in range(4):
            x = side * (wall + (index + 0.5) * 5)
            floors = rng.choice((2, 2, 3))
            height = 0.5 + floors * STOREY_HEIGHT
            masonry(x, frontage + 3.5, 5, 7, height)
            block.box(stone, x, frontage - 0.05, height - 0.16, 5, 0.10, 0.16)
            storefront = side == storefront_side and index == 0
            second_block_openings(
                block,
                (x, frontage),
                1,
                -1,
                5,
                floors,
                index % 3,
                stone,
                storefront=storefront,
            )
            if storefront and market_awning:
                block.market_awning = MarketAwning(x, frontage)
                block.market_awning.add_brackets(block)

        start = frontage + 7
        index = 0
        while start < SECOND_BLOCK_END - 5:
            width = rng.uniform(4.35, 5.45)
            y = start + width / 2
            floors = rng.choice((2, 2, 3))
            height = 0.5 + floors * STOREY_HEIGHT
            masonry(side * (wall + 3.5), y, 7, width, height)
            block.box(stone, side * (wall - 0.05), y, height - 0.16, 0.10, width, 0.16)
            second_block_openings(
                block, (side * wall, y), 0, -side, width, floors, index % 3, stone
            )
            start += width
            index += 1


def build_background_blocks(block, seed, half, walk, concrete, recessed):
    """Keep the far sightline open between two lower-detail city blocks."""
    rng = random.Random(f"background-blocks:{seed}")
    colors = (
        (0.25, 0.183, 0.165),
        (0.29, 0.222, 0.191),
        (0.225, 0.19, 0.174),
        (0.275, 0.222, 0.212),
    )
    materials = [Material("Background masonry", rgb, brick=True) for rgb in colors]
    for first, last in ((219, 272), (293, 348)):
        for side in (-1, 1):
            block.box(
                concrete,
                side * (half + walk / 2),
                (first + last) / 2,
                0,
                walk,
                last - first,
                0.14,
            )
            start = first + rng.uniform(0.35, 3.1)
            while start < last - 6:
                lot = min(rng.uniform(5.6, 10), last - start)
                depth = rng.uniform(8.0, 11.5)
                setback = rng.uniform(0.4, 1.75)
                height = rng.uniform(6.8, 11.8)
                x = side * (half + walk + setback + depth / 2)
                block.box(
                    rng.choice(materials), x, start + lot / 2, 0, depth, lot, height
                )
                if recessed:
                    block.shadow_envelopes.append(block.boxes[-1])
                start += lot


def build(
    seed,
    narrow,
    *,
    varied_stoops=False,
    stoop_weathering=False,
    recessed_windows=False,
    brick_window_arches=False,
    painted_rowhouses=False,
    basement_windows=False,
    front_gardens=False,
    sidewalk_slabs=False,
    door_details=False,
    door_transoms=False,
    entry_lanterns=False,
    rounded_downspouts=False,
    window_boxes=False,
    window_units=False,
    varied_rooflines=False,
    stoop_railings=False,
    open_cross_street=False,
    corner_storefront=False,
    market_awning=False,
    garden_shrubs=False,
    garden_fences=False,
    curb_ramps=False,
    door_numbers=False,
):
    corner_storefront = corner_storefront or market_awning
    open_cross_street = open_cross_street or curb_ramps or corner_storefront
    rng = random.Random(seed)
    entrance_rng = random.Random(f"stoops:{seed}")
    door_rng = random.Random(f"door-details:{seed}") if door_details else None
    transom_rng = random.Random(f"door-transoms:{seed}") if door_transoms else None
    lantern_rng = random.Random(f"entry-lanterns:{seed}") if entry_lanterns else None
    box_sites = random.Random(f"window-boxes:{seed}") if window_boxes else None
    box_planting = random.Random(f"window-box-foliage:{seed}") if window_boxes else None
    unit_rng = random.Random(f"window-units:{seed}") if window_units else None
    roof_rng = random.Random(f"varied-rooflines:{seed}") if varied_rooflines else None
    arch_rng = (
        random.Random(f"brick-window-arches:{seed}") if brick_window_arches else None
    )
    basement_rng = (
        random.Random(f"basement-windows:{seed}") if basement_windows else None
    )
    basement_openings = []
    unit_placements = []
    transom_placements = []
    block = Block()
    if stoop_railings:
        block.railings = StoopRailings()
    if garden_shrubs:
        block.shrubs = GardenShrubs(seed)
    if door_numbers:
        block.door_numbers = DoorNumbers(seed)
    road = Material("Weathered asphalt", (0.080, 0.078, 0.074), 40)
    concrete = Material("Sidewalk slabs", (0.42, 0.38, 0.32), 9)
    stone = Material("Limestone", (0.55, 0.48, 0.38), 18)
    wood = Material("Painted wood", (0.76, 0.70, 0.58), 16)
    iron = Material("Iron", (0.036, 0.047, 0.046))
    pane = Material("Window glass", (0.12, 0.19, 0.21))
    chimney_stack = Material("Chimney masonry", (0.34, 0.14, 0.084), brick=True)
    chimney_cap = Material("Chimney cap", (0.33, 0.30, 0.26), 14)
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
    painted_bricks = (
        [
            Material(
                f"Painted brick {name}",
                color,
                brick=True,
                mortar_color=tuple(0.66 * channel for channel in color),
            )
            for name, color in (
                ("cream", (0.64, 0.56, 0.44)),
                ("sage", (0.235, 0.33, 0.265)),
                ("blue", (0.219, 0.308, 0.388)),
            )
        ]
        if painted_rowhouses
        else []
    )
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
    walk_edge = half + walk
    garden_groups = {}
    if front_gardens or garden_shrubs or garden_fences:
        layout_rng = random.Random(f"front-gardens:{seed}")
        garden_side = layout_rng.choice((-1, 1))
        first_garden = layout_rng.randint(2, 4)
        garden_groups[garden_side] = (
            (
                range(first_garden, first_garden + 8),
                layout_rng.choice((1.40, 1.65, 1.80)),
            ),
            (range(15, 21), layout_rng.choice((1.40, 1.65, 1.80))),
        )
    road_end = FAR_ROAD_END if open_cross_street else 173
    block.box(road, 0, (road_end - 77) / 2, -0.3, 250, road_end + 77, 0.3)
    for side in (-1, 1):
        if sidewalk_slabs:
            center = SIDEWALK_SLABS[0] + SIDEWALK_SLABS[-1]
            span = 2 * len(SIDEWALK_SLABS)
            block.box(concrete, side * (half + walk / 2), center, 0, walk, span, 0.14)
        for j in SIDEWALK_SLABS:
            if not sidewalk_slabs:
                block.box(
                    concrete, side * (half + walk / 2), 2 * j, 0, walk, 1.985, 0.14
                )
            block.curb(stone, side, half, 2 * j, 1.99)

        paint_rng = (
            random.Random(f"painted-rowhouses:{seed}:{side}")
            if painted_rowhouses
            else None
        )
        painted_lot = -1
        first_house = len(block.boxes)
        start = -18
        lot = 0
        groups = garden_groups.get(side, ())
        plots = []
        while start < 119:
            width = rng.uniform(4.25, 5.6)
            floors = rng.choice((2, 2, 2, 3))
            height = 0.5 + STOREY_HEIGHT * floors
            if roof_rng is not None:
                height += roof_rng.uniform(0.02, 0.34)
            mid = start + width / 2
            brick = rng.choice(bricks)
            if paint_rng is not None:
                # Leave bare brick between painted houses, including across groups.
                if lot % 5 == 0:
                    painted_lot = lot + paint_rng.randrange(4)
                if lot == painted_lot:
                    brick = paint_rng.choice(painted_bricks)
            if varied_stoops:
                door_bay = entrance_rng.choice((0, 2))
                steps = entrance_rng.choice((3, 4))
                tread = entrance_rng.choice((0.26, 0.29))
                stair_width = entrance_rng.choice((1.08, 1.16, 1.24))
                rise = (0.65 - 0.14) / steps
            else:
                door_bay, steps, tread, stair_width, rise = 0, 3, 0.29, 1.24, 0.17

            setback = next((depth for lots, depth in groups if lot in lots), 0)
            wall = walk_edge + setback
            if groups:
                plots.append(FacadePlot(start, start + width, wall, height, brick))

            def detail(mat, depth, y, z, thickness, span, tall, side=side, wall=wall):
                block.box(mat, side * (wall - depth), y, z, thickness, span, tall)

            if setback:
                doorway = start + width * (door_bay + 0.5) / 3

                def plant(bed_depth, left, right, ground, side=side, wall=wall):
                    block.shrubs.plant(side, wall, bed_depth, left, right, ground)

                front_garden(
                    detail,
                    start,
                    width,
                    setback,
                    doorway,
                    stair_width,
                    plant=plant if block.shrubs is not None else None,
                    fence=garden_fences,
                )
            first_wall = len(block.boxes)
            block.box(
                brick,
                side * (wall + 3.5),
                mid,
                0,
                7,
                width,
                height,
                shadow_only=recessed_windows,
            )
            if recessed_windows:
                block.box(
                    brick,
                    side * (wall + (7 + REVEAL_DEPTH) / 2),
                    mid,
                    0,
                    7 - REVEAL_DEPTH,
                    width,
                    height,
                )
                masonry_front(detail, brick, start, width, height, floors, door_bay)

            if arch_rng is not None and arch_rng.random() < 0.49:
                for index in range(first_wall, len(block.boxes)):
                    low, high, mat = block.boxes[index]
                    face = low[0] if side > 0 else high[0]
                    if (
                        mat.brick
                        and abs(face - side * wall) < 1e-10
                        and low[1] < mid - 0.64 < mid + 0.64 < high[1]
                        and low[2] < BrickArch.bottom < BrickArch.top < high[2]
                    ):
                        block.brick_arches[index] = BrickArch(mid, -side)
                        break

            if roof_rng is not None and roof_rng.random() < 0.48:
                stack_x = side * (wall + roof_rng.uniform(0.80, 1.55))
                stack_y = start + roof_rng.choice((0.21, 0.78)) * width
                stack_height = roof_rng.uniform(0.68, 1.15)
                for mat, z, thick, span, tall in (
                    (chimney_stack, height, 0.52, 0.62, stack_height),
                    (chimney_cap, height + stack_height, 0.61, 0.70, 0.07),
                ):
                    block.box(mat, stack_x, stack_y, z, thick, span, tall)
                    if recessed_windows:
                        block.box(
                            mat,
                            stack_x,
                            stack_y,
                            z,
                            thick,
                            span,
                            tall,
                            shadow_only=True,
                        )

            if basement_rng is not None and basement_rng.random() < 0.44:
                bay = basement_rng.choice([bay for bay in range(3) if bay != door_bay])
                center = start + width * (bay + 0.5) / 3
                basement_openings.append(
                    (len(block.boxes), center, basement_rng.uniform(0.62, 0.78))
                )
            detail(stone, 0.035, mid, 0.14, 0.07, width, 0.42)
            if unit_rng is not None and unit_rng.random() < 0.34:
                bay = unit_rng.randrange(3)
                unit_placements.append(
                    (
                        side,
                        wall,
                        start + width * (bay + 0.5) / 3,
                        WINDOW_SILL + STOREY_HEIGHT,
                        unit_rng.uniform(0.60, 0.72),
                        unit_rng.choice((0.48, 0.55)),
                    )
                )
            for z, proj, tall in (
                (height - 0.32, 0.10, 0.14),
                (height - 0.17, 0.16, 0.12),
                (height - 0.05, 0.21, 0.10),
            ):
                detail(wood, proj / 2, mid, z, proj, width, tall)
            for floor in range(floors):
                for bay in range(3):
                    y = start + width * (bay + 0.5) / 3
                    if floor == 0 and bay == door_bay:
                        detail(wood, 0.06, y, 0.64, 0.12, 1.12, 2.21)
                        paint = rng.choice(doors)
                        detail(paint, 0.135, y, 0.65, 0.035, 0.94, 2.02)
                        detail(pane, 0.159, y, 1.66, 0.02, 0.58, 0.73)
                        if transom_rng is not None and transom_rng.random() < 0.42:
                            transom_placements.append(
                                (
                                    side,
                                    wall,
                                    y,
                                    transom_rng.uniform(0.80, 0.88),
                                    transom_rng.choice((2, 3)),
                                    transom_rng.choice(
                                        ((0.125, 0.175, 0.19), (0.16, 0.18, 0.17))
                                    ),
                                )
                            )
                        if door_rng is not None:
                            door_millwork(
                                detail,
                                paint,
                                y,
                                divided=door_rng.choice((False, True)),
                                latch_side=door_rng.choice((-1, 1)),
                                brass=door_rng.choice((False, True)),
                            )
                        if block.door_numbers is not None:
                            block.door_numbers.add(detail, side, lot, y)
                        if lantern_rng is not None and lantern_rng.random() < 0.55:
                            add_entry_lantern(
                                detail, y + (0.70 if door_bay == 0 else -0.70)
                            )
                        for step in range(steps):
                            depth = (steps - step) * tread
                            if stoop_weathering:
                                block.stoop_steps.add(len(block.boxes))
                            detail(
                                stone,
                                depth / 2,
                                y,
                                0.14 + step * rise,
                                depth,
                                stair_width,
                                rise,
                            )
                        if block.railings is not None:
                            block.railings.add(
                                side, wall, y, steps, tread, rise, stair_width
                            )
                        continue
                    z = WINDOW_SILL + floor * STOREY_HEIGHT
                    if recessed_windows:
                        recessed_sash(detail, wood, pane, y, z)
                    else:
                        detail(wood, 0.055, y, z, 0.11, WINDOW_SPAN, WINDOW_HEIGHT)
                        detail(pane, 0.117, y, z + 0.075, 0.018, 0.86, 1.45)
                        detail(wood, 0.132, y, z + 0.77, 0.027, 0.88, 0.05)
                    detail(stone, 0.09, y, z - 0.075, 0.19, 1.17, 0.075)
                    if (
                        box_sites is not None
                        and floor == 0
                        and box_sites.random() < 0.38
                    ):
                        add_window_box(
                            detail,
                            side,
                            wall,
                            y,
                            z,
                            box_planting,
                            block.window_box_leaves,
                        )
                    detail(stone, 0.06, y, z + WINDOW_HEIGHT, 0.12, 1.14, 0.105)
            if rounded_downspouts:
                block.downspouts[len(block.boxes)] = (
                    0.86,
                    0.14 + 0.57 * (height - 0.4),
                )
            detail(iron, 0.08, start + 0.12, 0.14, 0.11, 0.11, height - 0.4)
            start += width
            lot += 1
        block.frontages[side] = block.boxes[first_house:]
        if plots:
            block.setback_plots[side] = plots
    if open_cross_street:
        build_cross_street(
            block,
            half,
            walk,
            concrete,
            stone,
            bricks,
            rng,
            recessed_windows,
            curb_ramps,
            (-1 if seed % 2 else 1) if corner_storefront else None,
            market_awning,
        )
        build_background_blocks(block, seed, half, walk, concrete, recessed_windows)
    else:
        # Buildings across the far street close the original view.
        for j in range(-5, 6):
            block.box(rng.choice(bricks), j * 5, 128, 0, 5, 7, rng.uniform(6, 10))
            if recessed_windows:
                block.shadow_envelopes.append(block.boxes[-1])
    # The original frontages still serve reflections, trim shadows and site placement.
    if basement_openings:
        add_basement_windows(block, basement_openings)
    if unit_placements:
        add_window_units(block, unit_placements, recessed_windows)
    if block.downspouts:
        add_downspout_straps(block)
    if transom_placements:
        add_door_transoms(block, transom_placements)
    return half, block


class Camera:
    @staticmethod
    def check_framing(height, pitch, horizontal_fov, *, along=0):
        if not -12 <= along <= 116:
            raise ValueError(
                "Camera position must be between -12 and 116 m along the sidewalk"
            )
        if not 0.9 <= height <= 2.2:
            raise ValueError("Camera height must be between 0.9 and 2.2 m")
        if pitch is not None and not -15 <= pitch <= 15:
            raise ValueError("Camera pitch must be between -15 and 15 degrees")
        if not 40 <= horizontal_fov <= 95:
            raise ValueError(
                "Horizontal field of view must be between 40 and 95 degrees"
            )

    def __init__(
        self,
        half,
        heading,
        *,
        height=1.79,
        pitch=None,
        horizontal_fov=68,
        along=0,
        sidewalk="left",
    ):
        self.check_framing(height, pitch, horizontal_fov, along=along)
        if sidewalk not in ("left", "right"):
            raise ValueError("Camera sidewalk must be left or right")
        side = -1 if sidewalk == "left" else 1
        self.eye = np.array((side * (half + 1), along, height))
        self.forward = np.array((0.32, 1.0, 0.018))
        if heading is not None:
            angle = math.radians(heading)
            self.forward = np.array((math.sin(angle), math.cos(angle), 0.018))
        self.forward[0] *= -side
        if pitch is not None:
            tilt = math.radians(pitch)
            self.forward[:2] *= math.cos(tilt) / np.linalg.norm(self.forward[:2])
            self.forward[2] = math.sin(tilt)
        self.forward /= np.linalg.norm(self.forward)
        self.right = np.cross(self.forward, (0, 0, 1))
        self.right /= np.linalg.norm(self.right)
        self.up = np.cross(self.right, self.forward)
        self.width, self.height = 1440, 810
        self.focal = self.width / (2 * math.tan(math.radians(horizontal_fov / 2)))
        y, x = np.mgrid[: self.height, : self.width]
        self.rays = (
            self.forward
            + (x[:, :, None] + 0.5 - self.width / 2) / self.focal * self.right
            - (y[:, :, None] + 0.5 - self.height / 2) / self.focal * self.up
        )
        self.sky_direction_z = self.rays[..., 2]
        if pitch is not None or horizontal_fov != 68:
            self.sky_direction_z = self.sky_direction_z / np.linalg.norm(
                self.rays, axis=2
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

    def pixel_footprint(self, rays, distance, axis):
        # Differentiate the ray/plane intersection along each screen axis.
        slope = rays / rays[:, axis, None]
        dx = self.right - slope * self.right[axis]
        dy = self.up - slope * self.up[axis]
        return (np.abs(dx) + np.abs(dy)) * (distance / self.focal)[:, None]

    def brick_footprint(self, rays, distance, axis):
        span = self.pixel_footprint(rays, distance, axis)
        return tuple(
            np.clip(span[:, coordinate], 1e-8, 1000) for coordinate in (1 - axis, 2)
        )


def periodic_coverage(center, span, period, duty):
    """Average a repeating interval of length period*duty over a footprint."""

    def integral(phase):
        cell = np.floor(phase)
        return cell * duty + np.minimum(phase - cell, duty)

    left = (center - span / 2) / period
    right = (center + span / 2) / period
    return (integral(right) - integral(left)) / (span / period)


class BrickArch:
    """A segmental brick course painted into the existing wall face."""

    bottom = WINDOW_SILL + STOREY_HEIGHT + WINDOW_HEIGHT + 0.12
    rise = 0.143
    thickness = 0.079
    top = bottom + rise + thickness
    span = 0.57
    radius = (span**2 + rise**2) / (2 * rise)
    angle = math.asin(span / radius)

    def __init__(self, center, normal):
        self.center = center
        self.normal = normal

    def mask(self, points):
        return (
            (abs(points[:, 1] - self.center) < 0.64)
            & (points[:, 2] >= self.bottom)
            & (points[:, 2] < self.top + 0.055)
        )

    def color(
        self,
        shaded,
        points,
        footprint,
        brick,
        sun,
        trim_shadowed,
        *,
        mortar_color=BRICK_MORTAR_COLOR,
    ):
        u = points[:, 1] - self.center
        v = points[:, 2] - (self.bottom + self.rise - self.radius)
        radius = np.hypot(u, v)
        angle = np.arctan2(u, v)
        width, height = footprint
        radial = (abs(u) * width + abs(v) * height) / radius
        tangent = (abs(v) * width + abs(u) * height) / radius
        radial_low = np.maximum(radius - radial / 2, self.radius)
        radial_high = np.minimum(radius + radial / 2, self.radius + self.thickness)
        span = tangent / radius
        angle_low = np.maximum(angle - span / 2, -self.angle)
        angle_high = np.minimum(angle + span / 2, self.angle)
        radial_coverage = np.maximum(0, radial_high - radial_low)
        alpha = radial_coverage / radial
        alpha *= np.maximum(0, angle_high - angle_low) / span

        pitch = 2 * self.angle / 9
        mortar = np.clip(
            periodic_coverage(
                (angle_low + angle_high) / 2 + self.angle + pitch * 0.03,
                np.maximum(1e-8, angle_high - angle_low),
                pitch,
                0.06,
            ),
            0,
            1,
        )
        inner_joint = np.maximum(
            0, np.minimum(radial_high, self.radius + 0.006) - radial_low
        )
        outer_joint = np.maximum(
            0,
            radial_high - np.maximum(radial_low, self.radius + self.thickness - 0.006),
        )
        edge_joint = (inner_joint + outer_joint) / np.maximum(radial_coverage, 1e-8)
        mortar = 1 - (1 - mortar) * (1 - edge_joint)
        sector = np.floor((angle + self.angle) / pitch)
        variation = np.clip(1 - tangent / 0.13, 0, 1)
        strength = 0.68 + 0.10 * variation * np.sin(2.3 * sector + self.center)
        linear = (1 - mortar[:, None]) * strength[:, None] * brick
        linear += mortar[:, None] * mortar_color
        light = 0.76 + 0.53 * max(0, self.normal * sun[0])
        if trim_shadowed is not None:
            light = np.where(trim_shadowed, 0.76, light)[:, None]
        rgb = (linear * light) ** (1 / 2.2) * 255
        return np.uint8(np.rint(shaded + alpha[:, None] * (rgb - shaded)))


def mortar_coverage(along, height, width, rise):
    """Integrate staggered head joints and horizontal beds in wall coordinates."""
    height_solid = (BRICK_COURSE - MORTAR_BED) / (2 * BRICK_COURSE)
    even = periodic_coverage(height - MORTAR_BED, rise, 2 * BRICK_COURSE, height_solid)
    odd = periodic_coverage(
        height - MORTAR_BED - BRICK_COURSE, rise, 2 * BRICK_COURSE, height_solid
    )
    head_even = periodic_coverage(along, width, BRICK_WIDTH, MORTAR_HEAD)
    head_odd = periodic_coverage(
        along + BRICK_WIDTH / 2, width, BRICK_WIDTH, MORTAR_HEAD
    )
    return np.clip(1 - even * (1 - head_even) - odd * (1 - head_odd), 0, 1)


def grain_value(phase):
    return 2 * np.mod(np.sin(phase) * 43758.5453, 1) - 1


def filtered_asphalt_grain(points, footprint, frequency):
    """Integrate the fine stone grain for small footprints and fade distant grain."""
    spans = np.maximum(footprint * frequency, 1e-6)
    width = np.max(spans, axis=1)
    usable = width < 3
    grain = np.zeros(len(points))
    if not usable.any():
        return grain
    sample_spans = spans[usable]
    low = points[usable, :2] * frequency - sample_spans / 2
    high = low + sample_spans
    cells = np.floor(low)[..., None] + np.arange(4)
    overlap = np.minimum(high[..., None], cells + 1) - np.maximum(low[..., None], cells)
    weights = np.maximum(overlap, 0) / sample_spans[..., None]
    z = np.floor(points[usable, 2] * frequency)
    phase = (
        cells[:, 0, :, None] * 12.9898
        + cells[:, 1, None, :] * 78.233
        + z[:, None, None] * 37.719
    )
    local = grain_value(phase)
    fade = np.clip(3 - width[usable], 0, 1)
    grain[usable] = np.einsum("ni,nij,nj->n", weights[:, 0], local, weights[:, 1]) * (
        fade**2 * (3 - 2 * fade)
    )
    return grain


def shade(
    mat,
    points,
    axis,
    sign,
    half,
    *,
    shadowed=None,
    local_shadowed=None,
    sun=None,
    trim_shadowed=None,
    brick_footprint=None,
    normal=None,
    contact_shade=None,
    asphalt_footprint=None,
):
    x, y, z = points.T
    color = np.array(mat.color)
    brightness = np.ones(len(x))
    if mat.brick:
        along = y if axis == 0 else x
        row = np.floor(z / BRICK_COURSE)
        course = along / BRICK_WIDTH + 0.5 * (row % 2)
        brick = np.floor(course)
        brightness *= 0.72 + 0.25 * np.sin(brick * 65.13 + row * 15.712) ** 2
        if brick_footprint is None:
            mortar = ((course % 1) < MORTAR_HEAD) | ((z % BRICK_COURSE) < MORTAR_BED)
            color = np.where(
                mortar[:, None], mat.mortar_color, brightness[:, None] * color
            )
        else:
            width, rise = brick_footprint
            mortar = mortar_coverage(along, z, width, rise)[:, None]
            detail = np.clip(
                1.10 - np.maximum(width / BRICK_WIDTH, rise / BRICK_COURSE), 0, 1
            )
            average = 0.72 + 0.25 / 2
            brick_tone = average + (brightness - average) * detail
            color = (
                mortar * mat.mortar_color + (1 - mortar) * brick_tone[:, None] * color
            )
        brightness[:] = 1
    elif mat.name == "Window glass":
        brightness *= 0.72 + 0.48 * np.clip((z + 0.4 * np.sin(y * 2)) / 7, 0, 1)
    if mat.variation or mat.brick:
        ripple = np.sin(y * 3.2 + x * 4.8 + z * 0.8)
        if asphalt_footprint is None:
            cell = np.floor(points * (mat.variation or 18))
            phase = cell[:, 0] * 12.9898 + cell[:, 1] * 78.233 + cell[:, 2] * 37.719
            grain = grain_value(phase)
        else:
            grain = filtered_asphalt_grain(points, asphalt_footprint, mat.variation)
            ripple *= np.sinc(asphalt_footprint[:, 0] * 4.8 / math.tau) * np.sinc(
                asphalt_footprint[:, 1] * 3.2 / math.tau
            )
        if brick_footprint is not None:
            span = np.maximum(*brick_footprint) * (mat.variation or 18)
            grain *= np.clip(1.25 - span, 0, 1)
        brightness *= 1 + 0.10 * grain + 0.035 * ripple
    # Directional daylight and a soft shadow from the sunward row on the pavement.
    direction = SUN if sun is None else sun
    incidence = sign * direction[axis] if normal is None else np.dot(normal, direction)
    light = 0.76 + 0.53 * max(0, incidence)
    if trim_shadowed is not None:
        light = np.where(trim_shadowed, 0.76, light)[:, None]
    if shadowed is not None:
        brightness *= 1 - (1 - 0.69) * np.asarray(shadowed)
    elif sun is None and axis == 2 and sign > 0:
        edge = half + 2.35 - 4.7 + 0.23 * np.sin(y * 0.53)
        fallback_shade = 0.74 + 0.26 * np.clip((edge - x + 0.2) / 0.4, 0, 1)
        if local_shadowed is not None:
            fallback_shade = np.where(local_shadowed, 0.69, fallback_shade)
        brightness *= fallback_shade
    if contact_shade is not None:
        brightness *= 1 - contact_shade
    return np.uint8(
        np.clip((color * brightness[:, None] * light) ** (1 / 2.2) * 255, 0, 255)
    )


def sky_color(vertical_direction):
    elevation = np.clip(vertical_direction, 0, 0.5) * 2
    return np.array((221, 225, 223)) + elevation[..., None] * np.array((-66, -34, -9))


def apply_daylight_haze(frame, depth, rays):
    """Blend distant visible surfaces toward the daylight horizon in linear light."""
    # Convert the ray parameter to metres before computing transmission.
    distance = depth * np.linalg.norm(rays, axis=2)
    distant = np.isfinite(distance) & (distance > 27)
    transmission = np.exp(-(distance[distant] - 27) / 540)[:, None]
    horizon = (sky_color(0) / 255) ** 2.2
    surface = (frame[distant] / 255) ** 2.2
    radiance = transmission * surface + (1 - transmission) * horizon
    frame[distant] = np.uint8(np.rint(radiance ** (1 / 2.2) * 255))


def sample_field(field, horizontal, vertical):
    x0 = np.floor(horizontal).astype(int)
    z0 = np.floor(vertical).astype(int)
    fx, fz = horizontal - x0, vertical - z0
    x = fx * fx * (3 - 2 * fx)
    z = fz * fz * (3 - 2 * fz)
    width, height = field.shape
    left, right = x0 % width, (x0 + 1) % width
    bottom, top = z0 % height, (z0 + 1) % height
    lower = (1 - x) * field[left, bottom] + x * field[right, bottom]
    upper = (1 - x) * field[left, top] + x * field[right, top]
    return (1 - z) * lower + z * upper


class DirectionalClouds:
    """Thin cloud cover in a fixed basis shared by sky and glass rays."""

    def __init__(self, seed):
        rng = np.random.default_rng(
            random.Random(f"directional-clouds:{seed}").getrandbits(64)
        )
        self.fields = rng.uniform(-1, 1, (2, 64, 64))

    def color(self, directions):
        unit = directions / np.linalg.norm(directions, axis=-1, keepdims=True)
        elevation = unit[..., 2]
        background = sky_color(elevation)
        above_horizon = elevation > 0.035
        x, y, z = unit[above_horizon].T
        # Project onto an elevated layer, with finer variation across the wisps.
        scale = 1 / (z + 0.34)
        along = (0.91 * x + 0.41 * y) * 2.9 * scale
        across = (0.91 * y - 0.41 * x) * 7.2 * scale
        broad = sample_field(self.fields[0], along, across)
        fine = sample_field(self.fields[1], 2.65 * along, 2.65 * across)
        density = np.clip((0.76 * broad + 0.24 * fine - 0.21) / 0.56, 0, 1)
        fade = np.clip((z - 0.035) / 0.14, 0, 1)
        alpha = 0.64 * density**2 * (3 - 2 * density) * fade**2 * (3 - 2 * fade)
        background[above_horizon] += alpha[:, None] * (
            np.array((239, 241, 242)) - background[above_horizon]
        )
        return background


def weather_stoop(shaded, points, low, high, axis, footprint):
    """Blend a worn nose and sheltered stone in local step coordinates."""
    outward = 1 if low[0] < 0 else -1
    edge_x = high[0] if outward > 0 else low[0]
    x, y, z = points.T
    if axis == 2:
        distance = outward * (edge_x - x)
        radius = 0.5 * footprint[:, 0]
    else:
        distance = high[2] - z
        radius = 0.5 * footprint[:, 2]
    start = np.maximum(0, distance - radius)
    end = np.maximum(start + 1e-8, distance + radius)
    nose = np.maximum(0, np.minimum(end, 0.049) - start) / (end - start)
    across = (2 * y - low[1] - high[1]) / (high[1] - low[1])
    worn = 0.12 * np.maximum(0, 1 - (across / 0.83) ** 2)
    recess = -0.045 * np.abs(across)
    if axis == 0:
        streak = np.maximum(0, np.sin(19 * y + 9 * high[2] + 0.4 * edge_x))
        recess -= 0.14 * streak**3 * np.clip(distance / 0.13, 0, 1)
    tone = 1 + nose * worn + (1 - nose) * recess
    return np.uint8(np.clip(shaded * tone[:, None] + 0.5, 0, 255))


def weather_curb(shaded, points, footprint):
    """Add stone variation and a dark band close to the pavement."""
    x, y, z = points.T
    span = footprint[:, 1]
    broad = np.sin(1.7 * y + 1.2 * x) * np.sinc(1.7 * span / math.tau)
    fine = np.sin(8.2 * y + 4.4 * x) * np.sinc(8.2 * span / math.tau)
    at_base = np.clip(1 - z / 0.095, 0, 1)
    band = at_base**2 * (3 - 2 * at_base)
    band *= np.clip(1 - footprint[:, 2] / 0.22, 0, 1)
    tone = 0.985 + 0.051 * broad + 0.021 * fine - (0.19 + 0.038 * broad) * band
    return np.uint8(np.clip(shaded * tone[:, None] + 0.5, 0, 255))


class GroundContactShade:
    """Compact diffuse darkening beside grounded walls and step bases."""

    def __init__(self, block):
        self.anchors = [
            (low[:2], high[:2], 0.58, 0.17)
            for low, high, mat in (block.shadow_envelopes or block.boxes)
            if mat.brick and low[2] == 0 and np.all(high[:2] - low[:2] > 2)
        ]
        for low, high, mat in block.boxes:
            if mat.name == "Garden retaining wall" and low[2] == 0:
                self.anchors.append((low[:2], high[:2], 0.35, 0.15))
            elif (
                mat.name == "Limestone"
                and low[2] == 0.14
                and high[0] - low[0] > 0.24
                and high[1] - low[1] > 1.05
            ):
                self.anchors.append((low[:2], high[:2], 0.40, 0.19))

    def sample(self, points):
        x, y = points[:, :2].T
        result = np.zeros(len(points))
        for low, high, radius, strength in self.anchors:
            nearby = (
                (x > low[0] - radius)
                & (x < high[0] + radius)
                & (y > low[1] - radius)
                & (y < high[1] + radius)
            )
            if not nearby.any():
                continue
            delta = np.maximum(low - points[nearby, :2], points[nearby, :2] - high)
            distance = np.linalg.norm(np.maximum(delta, 0), axis=1)
            proximity = np.clip(1 - distance / radius, 0, 1)
            falloff = strength * proximity**2 * (3 - 2 * proximity)
            result[nearby] = np.maximum(result[nearby], falloff)
        return result


class SidewalkSlabs:
    """Tone and recessed-looking joints on a continuous concrete surface."""

    def __init__(self, seed, half):
        self.curb_edge = half + 0.13
        rng = random.Random(f"sidewalk-slabs:{seed}")
        self.tones = np.array(
            [[rng.uniform(-0.045, 0.045) for _ in SIDEWALK_SLABS] for _ in range(2)]
        )

    def color(self, shaded, points):
        x, y, _ = points.T
        slab = np.floor((y + 1) / 2).astype(int)
        joint_distance = 1 - np.abs(y - 2 * slab)
        joint = np.clip(1 - joint_distance / 0.042, 0, 1)
        curb_distance = np.abs(x) - self.curb_edge
        dirt = np.clip(1 - curb_distance / 0.38, 0, 1)
        dirt *= 0.055 + 0.018 * np.sin(y * 1.8) + 0.012 * np.sin(y * 5.1 + x * 3)
        index = np.clip(slab - SIDEWALK_SLABS.start, 0, len(SIDEWALK_SLABS) - 1)
        tone = 1 + self.tones[(x > 0).astype(int), index] - 0.18 * joint - dirt
        return np.uint8(np.clip(shaded * tone[:, None] + 0.5, 0, 255))


class SidewalkServiceLids:
    """Small, filtered cast-iron fittings on original sidewalk slab tops."""

    radius = 0.148

    def __init__(self, seed, half, block):
        rng = random.Random(f"sidewalk-service-lids:{seed}")
        self.sites = []
        for side in (-1, 1):
            for candidates in curbside_sites(block, side, (6, 26, 48, 74, 98), 0.50):
                if candidates:
                    x = side * (half + rng.uniform(1.11, 1.25))
                    y = rng.choice(candidates) + rng.uniform(-0.24, 0.24)
                    self.sites.append((x, y))

    def color(self, shaded, points, footprint):
        x, y = points[:, :2].T
        widths, lengths = np.maximum(footprint[:, :2], 1e-8).T
        scale = np.maximum(widths, lengths)
        radii = self.radius - np.array((0, 0.010, 0.026))
        output = shaded.copy()
        for cx, cy in self.sites:
            dx, dy = x - cx, y - cy
            nearby = (
                (abs(dx) < self.radius + widths / 2)
                & (abs(dy) < self.radius + lengths / 2)
                & (scale < 0.28)
            )
            if not nearby.any():
                continue
            dx, dy = dx[nearby], dy[nearby]
            sx, sy = widths[nearby], lengths[nearby]
            distance = np.hypot(dx, dy)
            span = np.divide(
                abs(dx) * sx + abs(dy) * sy,
                distance,
                out=np.maximum(sx, sy),
                where=distance > 1e-8,
            )

            opacity = 0.5 + (radii[:, None] - distance) / span
            outer, rim, center = np.clip(opacity, 0, 1)
            ribs = periodic_coverage(dx + 0.004, sx, 0.042, 0.19)
            grips = ribs * np.clip(1 - abs(dy) / 0.065, 0, 1)
            plate = (1 - 0.24 * grips[:, None]) * np.array((93, 90, 82))
            metal = (
                (outer - rim)[:, None] * np.array((64, 59, 51))
                + (rim - center)[:, None] * np.array((109, 93, 75))
                + center[:, None] * plate
            )
            concrete = shaded[nearby]
            light = np.clip(concrete.mean(axis=1) / 170, 0.40, 1.35)
            fade = np.clip(1 - scale[nearby] / 0.28, 0, 1)
            delta = metal * light[:, None] - outer[:, None] * concrete
            output[nearby] = np.uint8(
                np.clip(np.rint(concrete + fade[:, None] * delta), 0, 255)
            )
        return output


class MasonryWeathering:
    """Brick coloration anchored to wall-scale coordinates rather than pixels."""

    sample = staticmethod(sample_field)

    def __init__(self, seed):
        rng = np.random.default_rng(
            random.Random(f"masonry-weathering:{seed}").getrandbits(64)
        )
        self.fields = rng.uniform(-1, 1, size=(2, 96, 32))

    def color(self, shaded, points, axis):
        along = points[:, 1 - axis]
        height = points[:, 2]
        broad = self.sample(self.fields[0], along / 2.7, height / 1.3)
        smaller = self.sample(self.fields[1], along / 0.74, height / 0.46)
        near_walk = np.clip(1 - height / 1.65, 0, 1)
        damp = near_walk * (0.04 + 0.17 * np.clip(0.5 + broad / 2, 0, 1))
        tone = 1 + 0.15 * broad + 0.05 * smaller - damp
        return np.uint8(np.clip(shaded * tone[:, None] + 0.5, 0, 255))


def sample_elevation(elevation, reflected_y, reflected_z, density):
    start, image = elevation
    x = np.floor((reflected_y - start) * density).astype(int)
    y = np.floor(reflected_z * density).astype(int)
    sample = image[np.clip(y, 0, image.shape[0] - 1), np.clip(x, 0, image.shape[1] - 1)]
    on_wall = (
        (x >= 0)
        & (x < image.shape[1])
        & (y >= 0)
        & (y < image.shape[0])
        & (sample[:, 0] >= 0)
    )
    return sample, on_wall


class SetbackFacades:
    """The street-facing planes and exposed party walls of a setback row."""

    def __init__(self, plots, side, sun=SUN):
        self.side = side
        self.start = plots[0].start
        self.ends = np.array([plot.end for plot in plots])
        self.depths = np.array([plot.depth for plot in plots])
        self.heights = np.array([plot.height for plot in plots])
        self.planes = np.unique(self.depths)
        self.party_walls = []
        for left, right in pairwise(plots):
            if left.depth == right.depth:
                continue
            shallow, deep = sorted((left, right), key=lambda plot: plot.depth)
            normal = 1 if shallow is left else -1
            light = 0.76 + 0.53 * max(0, normal * sun[1])
            self.party_walls.append(
                (
                    left.end,
                    shallow,
                    deep.depth,
                    normal,
                    np.array(shallow.material.color) * light,
                )
            )

    def sample(self, points, direction, elevation, density):
        px, py, pz = points.T
        dx, dy, dz = direction.T
        toward = (dx * self.side) > 1e-12
        distance = np.full(len(points), np.inf)
        colors = np.zeros((len(points), 3), dtype=np.float32)
        for plane in self.planes:
            t = (self.side * plane - px) / np.where(toward, dx, 1.0)
            y, z = py + t * dy, pz + t * dz
            plot = np.searchsorted(self.ends, y, side="right").clip(
                max=len(self.ends) - 1
            )
            texels, valid = sample_elevation(elevation, y, z, density)
            hit = (
                toward
                & (t > 0)
                & (t < distance)
                & (y >= self.start)
                & (y < self.ends[-1])
                & (self.depths[plot] == plane)
                & (z < self.heights[plot])
                & valid
            )
            distance[hit] = t[hit]
            colors[hit] = texels[hit]

        crosses_y = abs(dy) > 1e-12
        for y, shallow, deep, normal, color in self.party_walls:
            t = (y - py) / np.where(crosses_y, dy, 1.0)
            x, z = self.side * (px + t * dx), pz + t * dz
            hit = (
                toward
                & (normal * dy < -1e-12)
                & (t > 0)
                & (t < distance)
                & (x >= shallow.depth)
                & (x <= deep)
                & (z >= 0)
                & (z < shallow.height)
            )
            distance[hit] = t[hit]
            colors[hit] = color
        return colors, np.isfinite(distance)


class WindowShades:
    """Seeded fabric seen through the pane at a small interior setback."""

    def __init__(self, seed):
        self.seed = seed

    def backing(self, points, eye, low, high):
        if high[2] - low[2] < 1:
            return None
        location = ":".join(f"{coordinate:.5f}" for coordinate in low)
        rng = random.Random(f"window-shades:{self.seed}:{location}")
        drop = rng.choice((0, 0, 0, 0.36, 0.52, 0.73, 0.93))
        distance = abs(points[0, 0] - eye[0])
        if drop == 0 or distance < 1e-7:
            return None
        cloth = rng.choice(((0.17, 0.15, 0.12), (0.15, 0.15, 0.14), (0.12, 0.11, 0.09)))
        through = points + (points - eye) * (0.13 / distance)
        y, z = through[:, 1:].T
        bottom = high[2] - drop * (high[2] - low[2])
        edge = np.minimum.reduce(
            (y - low[1] - 0.024, high[1] - y - 0.024, z - bottom, high[2] - z)
        )
        opacity = np.clip(edge / 0.024 + 0.5, 0, 1)
        weave = 0.92 + 0.04 * np.cos((high[2] - z) * 44) + 0.03 * np.cos(y * 57)
        return WINDOW_INTERIOR + opacity[:, None] * (
            np.asarray(cloth) * weave[:, None] - WINDOW_INTERIOR
        )


class FacadeReflections:
    """Low-resolution orthographic elevations for the glass reflection pass."""

    density = 32  # texels per metre

    def __init__(self, block, wall, sun=SUN, *, clouds=None):
        self.wall = wall
        self.clouds = clouds
        self.elevations = {}
        self.setbacks = {
            side: SetbackFacades(plots, side, sun)
            for side, plots in block.setback_plots.items()
        }
        for side, boxes in block.frontages.items():
            start = min(low[1] for low, _, _ in boxes)
            end = max(high[1] for _, high, _ in boxes)
            top = max(high[2] for _, high, _ in boxes)
            image = np.full(
                (
                    math.ceil(top * self.density) + 1,
                    math.ceil((end - start) * self.density) + 1,
                    3,
                ),
                -1,
                dtype=np.float32,
            )

            # Paint the wall first, then successively closer sash, pane and sill faces.
            def distance(box):
                low, high, _ = box
                return min(abs(low[0]), abs(high[0]))

            for low, high, mat in sorted(boxes, key=distance, reverse=True):
                # Keep the door leaf as the coarse reflection of its small trim.
                if mat.name in ("Door panel", "Door molding", "Door hardware"):
                    continue
                x0, x1 = np.rint(
                    (np.array((low[1], high[1])) - start) * self.density
                ).astype(int)
                y0, y1 = np.rint(np.array((low[2], high[2])) * self.density).astype(int)
                daylight = 0.76 + 0.53 * max(0, -side * sun[0])
                image[y0:y1, x0:x1] = np.array(mat.color) * daylight
            self.elevations[side] = (start, image)

    def color(self, points, eye, side, *, backing=None):
        incident = points - eye
        length = np.linalg.norm(incident, axis=1)
        cos_angle = abs(incident[:, 0]) / length
        # Reflection flips X while preserving the Y/Z components on a vertical pane.
        elevation = self.elevations[side]
        if side in self.setbacks:
            reflection = incident * (-1, 1, 1)
            sample, on_wall = self.setbacks[side].sample(
                points, reflection, elevation, self.density
            )
        else:
            distance = (side * self.wall - points[:, 0]) / -incident[:, 0]
            reflected_y = points[:, 1] + distance * incident[:, 1]
            reflected_z = points[:, 2] + distance * incident[:, 2]
            sample, on_wall = sample_elevation(
                elevation, reflected_y, reflected_z, self.density
            )
        sky = sky_color(incident[:, 2] / length)
        if self.clouds is not None:
            sky_visible = ~on_wall & (incident[:, 2] > 0)
            sky[sky_visible] = self.clouds.color(incident[sky_visible] * (-1, 1, 1))
        sky = (sky / 255) ** 2.2
        light = np.where(on_wall[:, None], sample, sky)
        light[(~on_wall) & (incident[:, 2] < 0)] = (0.12, 0.115, 0.105)
        reflectance = (0.04 + 0.96 * (1 - cos_angle) ** 5)[:, None]
        interior = WINDOW_INTERIOR if backing is None else backing
        radiance = reflectance * light + (1 - reflectance) * interior
        return np.uint8(np.clip(radiance, 0, 1) ** (1 / 2.2) * 255)


class MarketDisplay:
    """A display recess seen through an existing shop pane."""

    def __init__(self, seed, bay, low, high):
        rng = random.Random(f"market-display:{seed}:{bay}")
        self.origin = low
        self.width = high[0] - low[0]
        self.recess_low = np.array((-0.04, 0.0, -0.05))
        self.recess_high = np.array((self.width + 0.04, 0.86, high[2] - low[2] + 0.12))
        self.objects = []
        wood = (0.114, 0.077, 0.048)
        palette = (
            (0.126, 0.080, 0.035),
            (0.122, 0.052, 0.039),
            (0.141, 0.132, 0.100),
            (0.070, 0.104, 0.086),
            (0.059, 0.088, 0.103),
        )
        for z in (0.15, 0.57, 0.96):
            self.objects.append(
                (
                    np.array((0.02, 0.23, z - 0.06)),
                    np.array((self.width - 0.02, 0.67, z)),
                    wood,
                )
            )
            for slot in (0.16, 0.38, 0.61, 0.83):
                if rng.random() < 0.18:
                    continue
                x = slot * self.width + rng.uniform(-0.02, 0.02)
                y = rng.uniform(0.28, 0.48)
                half = rng.uniform(0.064, 0.102)
                self.objects.append(
                    (
                        np.array((x - half, y, z)),
                        np.array((x + half, y + 0.12, z + rng.uniform(0.14, 0.24))),
                        rng.choice(palette),
                    )
                )

    def interior(self, points, rays):
        local = points - self.origin
        moving = np.abs(rays) > 1e-12
        walls = np.where(rays > 0, self.recess_high, self.recess_low)
        nearest = np.divide(
            walls - local, rays, out=np.full_like(rays, np.inf), where=moving
        )
        wall = nearest.argmin(axis=1)
        depth = nearest.min(axis=1)
        radiance = np.array(
            ((0.025, 0.023, 0.020), (0.037, 0.036, 0.031), (0.045, 0.039, 0.030))
        )[wall]
        face_light = np.array((0.78, 1.0, 1.10))
        for low, high, color in self.objects:
            stationary = ((low <= local) & (local <= high)) | moving
            start = np.divide(
                low - local, rays, out=np.full_like(rays, -np.inf), where=moving
            )
            end = np.divide(
                high - local, rays, out=np.full_like(rays, np.inf), where=moving
            )
            near = np.minimum(start, end)
            enter = near.max(axis=1)
            leave = np.maximum(start, end).min(axis=1)
            visible = (
                stationary.all(axis=1)
                & (enter > 0)
                & (enter <= leave)
                & (enter < depth)
            )
            depth[visible] = enter[visible]
            radiance[visible] = face_light[near[visible].argmax(axis=1), None] * color
        return radiance

    def color(self, points, rays, in_awning_shadow):
        interior = self.interior(points, rays)
        unit = rays / np.linalg.norm(rays, axis=1)[:, None]
        sky = (sky_color(unit[:, 2]) / 255) ** 2.2
        # Lower reflected rays pick up the street rather than the open sky.
        pavement = np.clip(-unit[:, 2] * 18, 0, 1)[:, None]
        reflected = sky * (1 - pavement) + pavement * (0.10, 0.098, 0.091)
        reflectance = (0.039 + 0.22 * (1 - abs(unit[:, 1])) ** 5)[:, None]
        daylight = np.where(in_awning_shadow, 0.77, 0.94)
        enclosed_light = interior * np.asarray(daylight)[..., None]
        light = (1 - reflectance) * enclosed_light + reflectance * reflected
        return np.uint8(np.clip(light ** (1 / 2.2) * 255, 0, 255))


class RoadRepairs:
    """Seeded asphalt repairs and flush cast-iron covers on the road surface."""

    def __init__(self, seed, half):
        rng = random.Random(f"road-repairs:{seed}")
        self.sites = []
        for station, distance in enumerate((5.5, 11, 18, 26, 39, 55, 74, 98)):
            x = (-1 if station % 2 else 1) * rng.uniform(0.22, 0.52) * half
            y = distance + rng.uniform(-0.65, 0.65)
            self.sites.append((x, y, rng.uniform(0.60, 0.85), station % 3 != 2))

    @staticmethod
    def blend(amount, start, stop):
        fraction = np.clip((amount - start) / (stop - start), 0, 1)
        return fraction * fraction * (3 - 2 * fraction)

    def color(self, shaded, points):
        x, y = points[:, :2].T
        brightness = np.ones(len(points))
        for cx, cy, radius, cover in self.sites:
            nearby = (abs(x - cx) < 1.30 * radius) & (abs(y - cy) < 1.70 * radius)
            if not nearby.any():
                continue
            dx, dy = x[nearby] - cx, y[nearby] - cy
            along, across = dx + 0.10 * dy, dy / 1.22
            angle = np.arctan2(across, along)
            phase = cx * 2.13 + cy * 0.83
            outline = 1 + 0.085 * np.sin(3 * angle + phase)
            outline += 0.055 * np.cos(5 * angle - phase)
            edge = np.hypot(along, across) / radius - outline
            weight = 1 - self.blend(edge, -0.10, 0.04)
            aggregate = (
                0.88
                + 0.026 * np.sin(dx * 12 + dy * 8 + phase)
                + 0.020 * np.cos(dx * 23 - dy * 19)
            )
            seam = 0.034 * np.clip(1 - abs(edge) / 0.08, 0, 1)
            tone = 1 + weight * (aggregate - seam - 1)
            if cover:
                radial = np.hypot(dx, dy)
                collar = 1 - self.blend(radial, 0.342, 0.384)
                tone += collar * (0.64 - tone)
                face = 1 - self.blend(radial, 0.304, 0.333)
                iron = 0.81 + 0.046 * np.sin(dx * 41) * np.sin(dy * 41)
                tone += face * (iron - tone)
            brightness[nearby] *= tone
        return np.uint8(np.clip(shaded * brightness[:, None], 0, 255))


class DampAsphalt:
    """Seeded patches of darker aggregate and a low, sky-tinted sheen."""

    def __init__(self, seed, half):
        rng = random.Random(f"damp-asphalt:{seed}")
        self.patches = []
        for station, distance in enumerate(
            (5, 9, 15, 23, 35, 52, 76, 101, 122, 130, 146, 168)
        ):
            x = (-1 if station % 2 else 1) * rng.uniform(0.16, 0.43) * half
            self.patches.append(
                (
                    x,
                    distance + rng.uniform(-0.56, 0.56),
                    rng.uniform(0.14, 0.23) * half,
                    rng.uniform(1.18, 2.35),
                    rng.uniform(0, math.tau),
                )
            )

    def coverage(self, points, footprint):
        x, y = points[:, :2].T
        wetness = np.zeros(len(points))
        for cx, cy, rx, ry, phase in self.patches:
            dx, dy = x - cx, y - cy
            nearby = (abs(dx) < 1.5 * rx) & (abs(dy) < 1.5 * ry)
            if not nearby.any():
                continue
            a = dx[nearby] / rx + 0.15 * dy[nearby] / ry
            b = dy[nearby] / ry
            angle = np.arctan2(b, a)
            edge = (
                1 + 0.11 * np.sin(3 * angle + phase) + 0.08 * np.cos(5 * angle - phase)
            )
            sx, sy = footprint[nearby].T
            blur = np.clip(0.5 * np.hypot(sx / rx, sy / ry), 0.055, 0.22)
            amount = np.clip((edge - np.hypot(a, b) + blur) / (2 * blur), 0, 1)
            wetness[nearby] = np.maximum(wetness[nearby], amount**2 * (3 - 2 * amount))
        return wetness

    def color(self, shaded, points, rays, footprint):
        wetness = self.coverage(points, footprint)
        active = wetness > 0
        if not active.any():
            return shaded
        rays = rays[active]
        elevation = np.clip(-rays[:, 2] / np.linalg.norm(rays, axis=1), 0, 1)
        x, y = points[active, :2].T
        glint = 0.72 + 0.28 * np.sin(2.1 * x - 1.7 * y) ** 2
        sheen = (0.055 + 0.38 * glint * (1 - elevation) ** 5)[:, None]
        source = shaded[active]
        dark = 0.69 * source
        wet = dark + sheen * (sky_color(elevation) - dark)
        result = shaded.copy()
        result[active] = np.uint8(
            source + 0.91 * wetness[active, None] * (wet - source) + 0.5
        )
        return result


class GutterLeaves:
    """Sparse, filtered leaf shapes scattered in the gutter near tree pits."""

    colors = ((137, 90, 46), (116, 71, 39), (155, 112, 61), (105, 77, 50))

    def __init__(self, seed, half, block):
        rng = random.Random(f"gutter-leaves:{seed}")
        self.half = half
        self.clusters = []
        for low, high, mat in block.boxes:
            if mat.name != "Tree pit soil":
                continue
            x, y, _ = (low + high) / 2
            side = -1 if x < 0 else 1
            leaves = []
            for _ in range(rng.randrange(22, 34)):
                angle = rng.uniform(0, math.tau)
                cx = side * (half - rng.uniform(0.13, 0.50))
                cy = y + rng.triangular(-1.25, 1.48, 0.25)
                leaves.append(
                    (
                        cx,
                        cy,
                        math.cos(angle),
                        math.sin(angle),
                        rng.uniform(0.029, 0.063),
                        rng.uniform(0.017, 0.032),
                        rng.choice(self.colors),
                    )
                )
            self.clusters.append((side, y, leaves))

    @staticmethod
    def coverage(dx, dy, span_x, span_y, cosine, sine, length, width):
        u = dx * cosine + dy * sine
        v = dy * cosine - dx * sine
        footprint_u = 0.5 * (span_x * abs(cosine) + span_y * abs(sine))
        footprint_v = 0.5 * (span_x * abs(sine) + span_y * abs(cosine))
        spread_u = np.minimum(0.12, footprint_u)
        spread_v = np.minimum(0.12, footprint_v)
        bent = v + 0.20 * width * np.minimum(1, (u / length) ** 2)
        shape = abs(u) / (length + spread_u) + abs(bent) / (width + spread_v)
        blend = np.clip(
            (1 - shape) / np.maximum(0.13, spread_u / length + spread_v / width),
            0,
            1,
        )
        density = (length / (length + footprint_u)) * (width / (width + footprint_v))
        return blend * density

    def color(self, shaded, points, footprint):
        x, y = points[:, :2].T
        result = shaded.copy()
        for side, center_y, leaves in self.clusters:
            edge = self.half - side * x
            nearby = (edge > 0) & (edge < 0.72) & (abs(y - center_y) < 1.70)
            if not nearby.any():
                continue
            local_x, local_y = x[nearby], y[nearby]
            sx, sy = footprint[nearby].T
            painted = shaded[nearby].astype(float)
            light = np.clip(painted.mean(axis=1) / 91, 0.52, 1.12)[:, None]
            for cx, cy, cosine, sine, length, width, color in leaves:
                opacity = self.coverage(
                    local_x - cx, local_y - cy, sx, sy, cosine, sine, length, width
                )
                painted += opacity[:, None] * (light * color - painted)
            result[nearby] = np.uint8(np.clip(painted + 0.5, 0, 255))
        return result


class TreePitMulch:
    """Seeded wood fragments shaded into the existing tree-pit soil."""

    def __init__(self, seed, block):
        self.chips = {}
        for box_index, (low, high, mat) in enumerate(block.boxes):
            if mat.name != "Tree pit soil":
                continue
            rng = random.Random(f"tree-pit-mulch:{seed}:{low[0]}:{low[1]}")
            pieces = []
            for _ in range(96):
                angle = rng.uniform(0, math.tau)
                pieces.append(
                    (
                        rng.uniform(low[0], high[0]),
                        rng.uniform(low[1], high[1]),
                        math.cos(angle),
                        math.sin(angle),
                        rng.uniform(0.021, 0.054),
                        rng.uniform(0.007, 0.019),
                        rng.uniform(0.08, 0.29),
                    )
                )
            self.chips[box_index] = pieces

    def color(self, shaded, points, footprint, box_index):
        x, y = points[:, :2].T
        span_x, span_y = footprint[:, :2].T
        detail = np.clip(1 - np.maximum(span_x, span_y) / 0.23, 0, 1)
        if not detail.any():
            return shaded
        relief = np.full(len(points), -0.06)
        for cx, cy, cosine, sine, half_length, half_width, brightness in self.chips[
            box_index
        ]:
            dx, dy = x - cx, y - cy
            along = np.abs(dx * cosine + dy * sine) / half_length
            across = np.abs(dy * cosine - dx * sine) / half_width
            # Crop the corners of the elongated rectangular chip.
            edge = 1 - np.maximum.reduce((along, across, (along + across) / 1.55))
            filter_width = np.maximum(
                0.08, (span_x * abs(sine) + span_y * abs(cosine)) / (2 * half_width)
            )
            coverage = np.clip(0.5 + edge / filter_width, 0, 1)
            coverage *= 1 / np.maximum(1, filter_width)
            relief += coverage * (brightness - relief)
        tone = 1 + detail * relief
        return np.uint8(np.clip(shaded * tone[:, None] + 0.5, 0, 255))


class CrosswalkPaint:
    """Faded pedestrian stripes on the four approaches to the far crossing."""

    def __init__(self, seed, half):
        self.half = half
        self.phase = random.Random(f"crosswalk-paint:{seed}").uniform(0, 2 * math.pi)

    @staticmethod
    def band(center, span, start, stop):
        lower = np.maximum(center - span / 2, start)
        upper = np.minimum(center + span / 2, stop)
        return np.maximum(0, upper - lower) / span

    @staticmethod
    def stripes(center, span, start, stop, phase=0):
        lower = np.maximum(center - span / 2, start)
        upper = np.minimum(center + span / 2, stop)
        inside = np.maximum(0, upper - lower)
        stripe = periodic_coverage(
            (lower + upper) / 2 - phase + 0.23,
            np.maximum(inside, 1e-8),
            0.83,
            0.46 / 0.83,
        )
        return stripe * inside / span

    def color(self, shaded, points, footprint=None):
        x, y = points[:, :2].T
        if footprint is None:
            footprint = np.full((len(points), 2), 0.08)
        span_x, span_y = np.maximum(footprint, 0.08).T
        crossing = (y + span_y / 2 > CROSS_STREET_NEAR) & (
            y - span_y / 2 < CROSS_STREET_FAR
        )
        if not crossing.any():
            return shaded
        x, y = x[crossing], y[crossing]
        span_x, span_y = span_x[crossing], span_y[crossing]
        longitudinal = (
            self.band(y, span_y, CROSS_STREET_NEAR + 0.47, CROSS_STREET_NEAR + 2.43)
            + self.band(y, span_y, CROSS_STREET_FAR - 2.43, CROSS_STREET_FAR - 0.47)
        ) * self.stripes(x, span_x, -self.half + 0.18, self.half - 0.18)
        middle = (CROSS_STREET_NEAR + CROSS_STREET_FAR) / 2
        transverse = (
            self.band(x, span_x, self.half + 0.47, self.half + 2.43)
            + self.band(x, span_x, -self.half - 2.43, -self.half - 0.47)
        ) * self.stripes(
            y, span_y, CROSS_STREET_NEAR + 0.18, CROSS_STREET_FAR - 0.18, middle
        )
        wear = (
            0.62
            + 0.14 * np.sin(x * 22 + y * 17 + self.phase) * np.sin(x * 31 - y * 38)
            + 0.12 * np.cos(x * 5 - y * 6 + self.phase)
        )
        opacity = wear * (longitudinal + transverse)
        source = shaded[crossing]
        pigment = np.minimum(255, source * 1.42 + (92, 89, 82))
        painted = shaded.copy()
        painted[crossing] = np.uint8(source + opacity[:, None] * (pigment - source))
        return painted


class CurbDrains:
    """Flush storm-drain grates on the asphalt at the far crossing."""

    def __init__(self, half):
        self.centers = tuple(
            (side * (half - 0.30), y)
            for side in (-1, 1)
            for y in (CROSS_STREET_NEAR - 0.85, CROSS_STREET_FAR + 0.85)
        )

    @staticmethod
    def overlap(center, span, radius):
        left = np.maximum(center - span / 2, -radius)
        right = np.minimum(center + span / 2, radius)
        return left, np.maximum(right - left, 0)

    def color(self, shaded, points, footprint):
        x, y = points[:, :2].T
        span_x, span_y = np.maximum(footprint, 1e-8).T
        attenuation = np.zeros(len(points))
        for cx, cy in self.centers:
            dx, dy = x - cx, y - cy
            nearby = (abs(dx) < 0.21 + span_x / 2) & (abs(dy) < 0.39 + span_y / 2)
            if not nearby.any():
                continue
            dx, dy = dx[nearby], dy[nearby]
            width, length = span_x[nearby], span_y[nearby]
            _, outer_x = self.overlap(dx, width, 0.21)
            _, outer_y = self.overlap(dy, length, 0.39)
            _, inner_x = self.overlap(dx, width, 0.163)
            start_y, inner_y = self.overlap(dy, length, 0.341)
            slots = periodic_coverage(
                start_y + inner_y / 2, np.maximum(inner_y, 1e-8), 0.062, 0.49
            )
            outer = (outer_x / width) * (outer_y / length)
            inner = (inner_x / width) * (inner_y / length)
            attenuation[nearby] += (
                0.33 * (outer - inner) + (0.15 + 0.53 * slots) * inner
            )
        return np.uint8(shaded * (1 - attenuation[:, None]) + 0.5)


def face_label_opacity(points, bitmap, low, high, axis, sign):
    horizontal = 1 - axis
    across = (points[:, horizontal] - low[horizontal]) / (
        high[horizontal] - low[horizontal]
    )
    rightward = sign if axis == 0 else -sign
    if rightward < 0:
        across = 1 - across
    vertical = (high[2] - points[:, 2]) / (high[2] - low[2])
    return sample_field(
        bitmap, across * (bitmap.shape[0] - 1), vertical * (bitmap.shape[1] - 1)
    )[:, None]


class DoorNumbers:
    """Street-facing number plates on the painted part of each rowhouse door."""

    def __init__(self, seed):
        self.first = 100 * random.Random(f"door-numbers:{seed}").randrange(2, 10)
        self.font = ImageFont.load_default(size=39)
        self.labels = {}

    def add(self, detail, side, lot, y):
        number = self.first + 2 * lot + (side < 0)
        name = f"House number {number}"
        bitmap = Image.new("L", (100, 46))
        draw = ImageDraw.Draw(bitmap)
        draw.rectangle((3, 3, 96, 42), outline=92, width=2)
        draw.text((50, 22), str(number), fill=255, font=self.font, anchor="mm")
        self.labels[name] = np.asarray(bitmap).T / 255
        plate = Material(name, (0.037, 0.034, 0.030))
        detail(plate, 0.155, y, 1.53, 0.005, 0.25, 0.11)

    def color(self, shaded, points, material, low, high, axis, sign):
        bitmap = self.labels.get(material.name)
        if bitmap is None or axis != 0 or sign * low[0] >= 0:
            return shaded
        opacity = face_label_opacity(points, bitmap, low, high, axis, sign)
        text = np.minimum(224, 2.45 * shaded + 37)
        return np.uint8(shaded + opacity * (text - shaded))


class StreetSigns:
    """Two-sided street names above the sidewalk at the far crossing."""

    def __init__(self, seed, half, block):
        rng = random.Random(f"street-signs:{seed}")
        self.names = (
            rng.choice(("LINDEN ST", "MERCER ST", "FIELD ST", "CEDAR ST")),
            rng.choice(("VINE AVE", "WILLOW AVE", "ASH AVE", "HARBOR AVE")),
        )
        font = ImageFont.load_default(size=24)
        plates = []
        self.labels = {}
        for axis, name in enumerate(self.names):
            plate = Material(f"Street sign {name}", (0.074, 0.252, 0.143))
            bitmap = Image.new("L", (176, 52))
            draw = ImageDraw.Draw(bitmap)
            draw.rectangle((5, 5, 170, 46), outline=225, width=2)
            draw.text((88, 26), name, fill=255, font=font, anchor="mm")
            self.labels[plate.name] = (axis, np.asarray(bitmap).T / 255)
            plates.append(plate)

        pole = Material("Street sign post", (0.34, 0.34, 0.31), 12)
        for x, y in (
            (-(half + 0.63), CROSS_STREET_NEAR - 0.67),
            (half + 0.63, CROSS_STREET_FAR + 0.74),
        ):
            block.box(pole, x, y, 0.14, 0.09, 0.09, 2.39)
            block.box(pole, x, y, 2.53, 0.035, 0.035, 0.57)
            block.box(plates[0], x, y, 2.83, 0.048, 1.02, 0.27)
            block.box(plates[1], x, y, 2.53, 1.02, 0.048, 0.27)

    def color(self, shaded, points, material, low, high, axis, sign):
        label = self.labels.get(material.name)
        if label is None or axis != label[0]:
            return shaded
        opacity = face_label_opacity(points, label[1], low, high, axis, sign)
        text = np.minimum(236, 1.6 * np.max(shaded, axis=1, keepdims=True) + 38)
        return np.uint8(shaded + opacity * (text - shaded))


class StopSigns:
    """Two octagonal plates facing the main street approaches."""

    radius = 0.285

    def __init__(self, half, block):
        post = Material("Street sign stop post", (0.30, 0.31, 0.29), 13)
        self.faces = []
        for x, y, toward in (
            (half + 0.43, CROSS_STREET_NEAR - 1.85, -1),
            (-half - 0.43, CROSS_STREET_FAR + 1.85, 1),
        ):
            block.box(post, x, y, 0.14, 0.068, 0.068, 2.34)
            back, front = sorted((y + toward * 0.025, y + toward * 0.046))
            low = np.array((x - self.radius, back, 2.32 - self.radius))
            high = np.array((x + self.radius, front, 2.32 + self.radius))
            self.faces.append((toward, low, high))

        bitmap = Image.new("L", (144, 144))
        font = ImageFont.load_default(size=43)
        ImageDraw.Draw(bitmap).text(
            (72, 72), "STOP", fill=255, font=font, anchor="mm", stroke_width=1
        )
        self.label = np.asarray(bitmap).T / 255

    @staticmethod
    def octagon(x, z, radius):
        return (np.maximum(abs(x), abs(z)) <= radius) & (
            abs(x) + abs(z) <= math.sqrt(2) * radius
        )

    def draw(self, camera, frame, depth, sun):
        for toward, low, high in self.faces:
            rect = camera.bounds(low, high)
            if rect is None:
                continue
            center = (low + high) / 2
            sign = -1 if camera.eye[1] < center[1] else 1
            plane = low[1] if sign < 0 else high[1]
            rays = camera.rays[rect]
            with np.errstate(divide="ignore", invalid="ignore"):
                t = (plane - camera.eye[1]) / rays[..., 1]
                x = camera.eye[0] - center[0] + t * rays[..., 0]
                z = camera.eye[2] - center[2] + t * rays[..., 2]
            visible = (t > 0.01) & (t < depth[rect]) & self.octagon(x, z, self.radius)
            if not visible.any():
                continue
            light = 0.78 + 0.22 * max(0, sign * sun[1])
            if sign == toward:
                interior = self.octagon(x[visible], z[visible], self.radius - 0.018)
                paint = np.where(interior[:, None], (181, 40, 35), (227, 224, 214))
                points = camera.eye + t[visible, None] * rays[visible]
                text = face_label_opacity(points, self.label, low, high, 1, sign)
                color = paint + text * (np.array((233, 230, 219)) - paint)
            else:
                color = np.array((139, 147, 146))
            frame[rect][visible] = np.uint8(np.rint(light * color))
            depth[rect][visible] = t[visible]


class RoofShadows:
    """Trace sun rays from visible pavement into buildings and utility poles."""

    sun_x, sun_y, sun_z = SUN

    def __init__(
        self, block, trees=None, extra_masses=(), sun=SUN, *, soft=False, bicycles=None
    ):
        self.trees = trees
        self.sun = sun
        self.samples = self.sun_samples(sun) if soft else ()
        self.bicycle_shades = (
            [
                BicycleShade(bicycles, direction)
                for direction in (self.samples if len(self.samples) else (sun,))
            ]
            if bicycles is not None
            else []
        )
        self.masses = [
            (low, high)
            for low, high, mat in (block.shadow_envelopes or block.boxes)
            if mat.brick or mat.name == "Chimney cap"
        ]
        self.masses.extend(
            (low, high)
            for low, high, mat in block.boxes
            if mat.name in ("Utility timber", "Garden retaining wall")
            or mat.name.startswith("Street sign ")
        )
        self.masses.extend(extra_masses)

    @staticmethod
    def slab_limits(positions, low, high, direction):
        if direction == 0:
            return -np.inf, np.inf
        if direction < 0:
            low, high = high, low
        return (low - positions) / direction, (high - positions) / direction

    @staticmethod
    def sun_samples(sun):
        center = np.asarray(sun) / np.linalg.norm(sun)
        across = np.cross(center, (0, 1, 0))
        across /= np.linalg.norm(across)
        up = np.cross(center, across)
        radius = min(math.tan(math.radians(1.1)), center[2] / 2)
        directions = np.array(
            (
                center,
                center + radius * across,
                center - radius * across,
                center + radius * up,
                center - radius * up,
            )
        )
        return directions / np.linalg.norm(directions, axis=1, keepdims=True)

    def blocked(self, points, sun):
        x, y, z = points.T
        sx, sy, sz = sun
        x_low, x_high = max(0, sx), min(0, sx)
        y_low, y_high = max(0, sy), min(0, sy)
        shadowed = np.zeros(len(points), dtype=bool)
        for low, high in self.masses:
            max_distance = (high[2] - z) / sz
            # Broad projected bounds avoid slab work for unrelated street samples.
            nearby = (
                (~shadowed)
                & (max_distance >= 0)
                & (x >= low[0] - max_distance * x_low)
                & (x <= high[0] - max_distance * x_high)
                & (y >= low[1] - max_distance * y_low)
                & (y <= high[1] - max_distance * y_high)
            )
            if not nearby.any():
                continue
            px, py = x[nearby], y[nearby]
            enter_x, leave_x = self.slab_limits(px, low[0], high[0], sx)
            enter_y, leave_y = self.slab_limits(py, low[1], high[1], sy)
            enter = np.maximum(np.maximum(enter_x, enter_y), 0)
            leave = np.minimum(np.minimum(leave_x, leave_y), max_distance[nearby])
            shadowed[nearby] = enter <= leave
        return shadowed

    def mask(self, points):
        shadowed = self.blocked(points, self.sun)
        if self.bicycle_shades:
            shadowed |= self.bicycle_shades[0].mask(points)
        if self.trees is not None:
            shadowed |= self.trees.shadow_mask(points)
        return shadowed

    def pavement_shade(self, points):
        if not len(self.samples):
            return self.mask(points)
        occluded = np.zeros(len(points), dtype=np.float64)
        for index, direction in enumerate(self.samples):
            covered = self.blocked(points, direction)
            if self.bicycle_shades:
                covered |= self.bicycle_shades[index].mask(points)
            occluded += covered
        occluded /= len(self.samples)
        if self.trees is not None:
            occluded[self.trees.shadow_mask(points)] = 1
        return occluded


class TrimShadows:
    """Project local trim onto masonry on the sun-facing frontage."""

    def __init__(self, block, sun):
        self.sun = sun
        self.side = -1 if sun[0] > 0 else 1
        trim = {"Limestone", "Painted wood", "Iron"}
        boxes = [
            (low, high)
            for low, high, mat in block.frontages[self.side]
            if mat.name in trim
        ]
        self.bounds = np.array(boxes).reshape(-1, 2, 3)

    def mask(self, points, sign):
        sx, sy, sz = self.sun
        shadowed = np.zeros(len(points), dtype=bool)
        if sx * sign <= 0 or sign != -self.side or not len(points):
            return shadowed

        plane = points[0, 0]
        y, z = points[:, 1:].T
        low, high = self.bounds[:, 0], self.bounds[:, 1]
        start, end = RoofShadows.slab_limits(plane, low[:, 0], high[:, 0], sx)
        start = np.maximum(start, 1e-5)
        # Cull trim whose projected shadow misses the visible part of this face.
        y0 = low[:, 1] - np.maximum(sy * start, sy * end)
        y1 = high[:, 1] - np.minimum(sy * start, sy * end)
        z0 = low[:, 2] - sz * end
        z1 = high[:, 2] - sz * start
        nearby = (
            (end >= start)
            & (y0 <= y.max())
            & (y1 >= y.min())
            & (z0 <= z.max())
            & (z1 >= z.min())
        )
        for i in np.flatnonzero(nearby):
            active = (
                (~shadowed) & (y >= y0[i]) & (y <= y1[i]) & (z >= z0[i]) & (z <= z1[i])
            )
            if not active.any():
                continue
            enter_y, leave_y = RoofShadows.slab_limits(
                y[active], low[i, 1], high[i, 1], sy
            )
            enter_z, leave_z = RoofShadows.slab_limits(
                z[active], low[i, 2], high[i, 2], sz
            )
            enter = np.maximum(np.maximum(enter_y, enter_z), start[i])
            leave = np.minimum(np.minimum(leave_y, leave_z), end[i])
            shadowed[active] = enter <= leave
        return shadowed


def curbside_sites(block, side, stations, clearance):
    stair_ranges = [
        (low[1] - clearance, high[1] + clearance)
        for low, high, mat in block.frontages[side]
        if mat.name == "Limestone" and high[0] - low[0] > 0.25
    ]
    for station in stations:
        yield [
            y
            for y in range(station - 6, station + 7, 2)
            if not any(low < y < high for low, high in stair_ranges)
        ]


def draw_downspout(camera, frame, depth, low, high, mat, heights, sun):
    """Shade and depth test the finite vertical pipe inside its original bounds."""
    rect = camera.bounds(low, high)
    if rect is None:
        return
    rays = camera.rays[rect]
    horizontal = rays[..., :2]
    offset = camera.eye[:2] - (low[:2] + high[:2]) / 2
    a = np.sum(horizontal**2, axis=2)
    b = horizontal @ offset
    c = offset @ offset - DOWNSPOUT_RADIUS**2
    discriminant = b**2 - a * c
    t = np.divide(
        -b - np.sqrt(np.maximum(0, discriminant)), a, out=np.zeros_like(a), where=a > 0
    )
    height = camera.eye[2] + t * rays[..., 2]
    visible = (
        (discriminant >= 0)
        & (t > 0.01)
        & (t < depth[rect])
        & (height >= low[2])
        & (height <= high[2])
    )
    outward = (offset + t[visible, None] * horizontal[visible]) / DOWNSPOUT_RADIUS
    light = 0.76 + 0.53 * np.maximum(0, outward @ sun[:2])
    collar = np.min(np.abs(height[visible, None] - heights), axis=1) < 0.027
    tone = light * np.where(collar, 1.32, 1.0)
    frame[rect][visible] = np.uint8((tone[:, None] * mat.color) ** (1 / 2.2) * 255)
    depth[rect][visible] = t[visible]


def segment_hit(camera, depth, start, end, radius):
    rect = camera.bounds(
        np.minimum(start, end) - radius, np.maximum(start, end) + radius
    )
    if rect is None:
        return None
    rays = camera.rays[rect]
    segment = end - start
    start_from_eye = start - camera.eye
    ray_length_sq = np.sum(rays * rays, axis=-1)
    ray_along = rays @ segment
    ray_start = rays @ start_from_eye
    denom = ray_length_sq * (segment @ segment) - ray_along**2
    # Endpoints close the joints between successive segments.
    along = np.divide(
        ray_along * ray_start - ray_length_sq * (segment @ start_from_eye),
        denom,
        out=np.full_like(denom, 0.5),
        where=denom > 1e-12,
    ).clip(0, 1)
    t = (ray_start + along * ray_along) / ray_length_sq
    gap = start_from_eye + along[..., None] * segment - t[..., None] * rays
    visible = (t > 0.01) & (t < depth[rect]) & (np.sum(gap * gap, axis=-1) <= radius**2)
    return rect, visible, t, gap


class ParkedBicycles:
    """Two curbside bicycles built from shaded tubes and tire rings."""

    deck = 0.14
    tire = 0.016
    wheel_radius = 0.312

    def __init__(self, seed, half, block):
        rng = random.Random(f"parked-bicycles:{seed}")
        self.sites = []
        self.bikes = []
        lows = np.array([low for low, _, _ in block.boxes])
        highs = np.array([high for _, high, _ in block.boxes])
        for side, station in ((-1, 24), (1, 42)):
            x = side * (half + 0.62)
            candidates = []
            for y in range(station - 8, station + 9, 2):
                low = (x - 0.27, y - 0.95, self.deck)
                high = (x + 0.27, y + 0.95, 1.12)
                overlap = np.minimum(highs, high) - np.maximum(lows, low)
                if not (overlap > 1e-9).all(axis=1).any():
                    candidates.append(y)
            if candidates:
                y = rng.choice(candidates)
                paint = rng.choice(((114, 61, 50), (57, 89, 111), (69, 101, 71)))
                self.sites.append((x, y))
                self.bikes.append(self.model(x, y, side, paint))

    def model(self, x, y, side, paint):
        origin = np.array((x, y, self.deck))
        parts = []
        rubber = (44, 43, 41)
        steel = (105, 112, 110)
        rack = (73, 73, 69)
        leather = (57, 53, 48)

        def tube(a, b, radius, rgb):
            parts.append((origin + a, origin + b, radius, np.asarray(rgb)))

        axle = self.wheel_radius + self.tire
        angles = np.arange(25) * math.tau / 24
        wheel_y, wheel_z = np.cos(angles), np.sin(angles)
        for length in (-0.57, 0.57):
            hub = (0, length, axle)
            for radius, thickness, color in (
                (self.wheel_radius, self.tire, rubber),
                (self.wheel_radius - 0.021, 0.007, steel),
            ):
                ring = np.column_stack(
                    (
                        np.zeros(len(angles)),
                        length + radius * wheel_y,
                        axle + radius * wheel_z,
                    )
                )
                for a, b in pairwise(ring):
                    tube(a, b, thickness, color)
            for spoke in ring[:-1:4]:
                tube(hub, spoke, 0.0034, steel)
        rear, front = (0, -0.57, axle), (0, 0.57, axle)
        crank, seat, head = (0, -0.05, 0.36), (0, -0.28, 0.67), (0, 0.34, 0.67)
        for a, b in (
            (rear, crank),
            (rear, seat),
            (seat, crank),
            (seat, head),
            (head, crank),
            (head, front),
        ):
            tube(a, b, 0.018, paint)
        tube(seat, (0, -0.31, 0.78), 0.012, steel)
        tube((0, -0.43, 0.78), (0, -0.22, 0.78), 0.024, leather)
        tube(head, (0, 0.38, 0.80), 0.013, steel)
        tube((-0.23, 0.38, 0.80), (0.23, 0.38, 0.80), 0.012, steel)
        tube((-0.085, crank[1], crank[2]), (0.085, crank[1], crank[2]), 0.012, rubber)
        rack_x, rack_radius = side * 0.060, 0.023
        for end in (-0.24, 0.28):
            tube((rack_x, end, rack_radius), (rack_x, end, 0.67), rack_radius, rack)
        tube((rack_x, -0.24, 0.67), (rack_x, 0.28, 0.67), rack_radius, rack)
        tube((0, -0.10, 0.67), (rack_x, -0.10, 0.67), 0.015, leather)
        return parts

    def draw(self, camera, frame, depth, sun):
        for parts in self.bikes:
            for start, end, radius, rgb in parts:
                hit = segment_hit(camera, depth, start, end, radius)
                if hit is None:
                    continue
                rect, visible, t, gap = hit
                normal = -gap[visible]
                normal /= np.maximum(np.linalg.norm(normal, axis=1), 1e-8)[:, None]
                light = 0.70 + 0.30 * np.maximum(0, normal @ sun)[:, None]
                frame[rect][visible] = rgb * light
                depth[rect][visible] = t[visible]


class BicycleShade:
    """Intersect sunward receiver rays with the rendered bicycle capsules."""

    def __init__(self, bicycles, sun):
        self.sun = np.asarray(sun) / np.linalg.norm(sun)
        axis = np.eye(3)[np.argmin(abs(self.sun))]
        across = np.cross(self.sun, axis)
        across /= np.linalg.norm(across)
        self.axes = np.array((across, np.cross(self.sun, across))).T
        self.groups = []
        for parts in bicycles.bikes:
            tubes = []
            for a, b, radius, _ in parts:
                a2, b2 = a @ self.axes, b @ self.axes
                low = np.minimum(a2, b2) - radius
                high = np.maximum(a2, b2) + radius
                tubes.append((low, high, a, b - a, a2, b2 - a2, radius**2))
            lower = np.min([tube[0] for tube in tubes], axis=0)
            upper = np.max([tube[1] for tube in tubes], axis=0)
            self.groups.append((lower, upper, tubes))

    def mask(self, points):
        projected = points @ self.axes
        shadowed = np.zeros(len(points), dtype=bool)
        for lower, upper, tubes in self.groups:
            in_group = ((projected >= lower) & (projected <= upper)).all(axis=1)
            indices = np.flatnonzero(in_group & ~shadowed)
            cluster = projected[indices]
            for low, high, start, delta, origin, reprojected, radius_sq in tubes:
                nearby = ((cluster >= low) & (cluster <= high)).all(axis=1)
                targets = indices[nearby]
                targets = targets[~shadowed[targets]]
                if not len(targets):
                    continue
                offset = projected[targets] - origin
                length_sq = reprojected @ reprojected
                u = np.clip((offset @ reprojected) / max(length_sq, 1e-18), 0, 1)
                gap = offset - u[:, None] * reprojected
                hits = (gap * gap).sum(axis=1) <= radius_sq
                relative = points[targets] - start
                behind = hits & ((u[:, None] * delta - relative) @ self.sun < 0)
                if behind.any():
                    # The nearest point on a finite sun ray is then its origin.
                    p = relative[behind]
                    u_origin = np.clip((p @ delta) / (delta @ delta), 0, 1)
                    gap_origin = p - u_origin[:, None] * delta
                    hits[behind] = (gap_origin * gap_origin).sum(axis=1) <= radius_sq
                shadowed[targets[hits]] = True
        return shadowed


class StreetUtilities:
    """One timber pole line with two sagging cables, in world coordinates."""

    pole_width = 0.20
    cable_radius = 0.016
    drop_radius = 0.011
    lamp_arm_radius = 0.036
    timber = Material("Utility timber", (0.16, 0.107, 0.063), 15)
    crossarm = Material("Weathered crossarm", (0.10, 0.075, 0.054), 13)

    def __init__(self, seed, half, block, *, lamps=False, drops=False):
        rng = random.Random(f"street-utilities:{seed}")
        side = rng.choice((-1, 1))
        self.side = side
        pole_x = side * (half + 0.28)
        self.poles = []
        for candidates in curbside_sites(block, side, (-8, 14, 34, 56, 80, 104), 0.18):
            if not candidates:
                continue
            y = rng.choice(candidates)
            top = rng.uniform(6.7, 7.5)
            pole = (pole_x, y, top)
            self.poles.append(pole)
            self.add_pole(block, pole)

        self.cables = self.cable_spans(self.poles)
        self.extension_poles = []
        self.extension_cables = []
        self.lamp_arms = []
        if lamps:
            self.add_lamps(block)
        self.drops = self.service_drops(block) if drops else []

    def add_pole(self, block, pole):
        x, y, top = pole
        block.box(self.timber, x, y, 0.14, self.pole_width, self.pole_width, top - 0.14)
        block.box(self.crossarm, x, y, top - 0.10, 0.68, 0.14, 0.10)

    @staticmethod
    def cable_spans(poles):
        cables = []
        along = np.linspace(0, 1, 17)
        for first, last in pairwise(poles):
            start, end = np.array(first), np.array(last)
            center = start + along[:, None] * (end - start)
            center[:, 2] -= (
                4 * along * (1 - along) * min(0.8, (end[1] - start[1]) * 0.03)
            )
            for offset in (-0.24, 0.24):
                cables.append(center + np.array((offset, 0, 0)))
        return cables

    def extend_across_intersection(self, seed, block):
        if not self.poles:
            return
        rng = random.Random(f"second-block-utilities:{seed}")
        last = self.poles[-1]
        # The crossing span ends before the nearest possible crown. Farther
        # spans stay above the 7.75 m canopy even at the full 0.8 m sag.
        self.extension_poles = [
            (last[0], y, rng.uniform(8.65, 8.85)) for y in (142, 163, 183)
        ]
        for pole in self.extension_poles:
            self.add_pole(block, pole)
        self.extension_cables = self.cable_spans([last, *self.extension_poles])

    def service_drops(self, block):
        brickwork = [box for box in block.frontages[self.side] if box[2].brick]
        timber = [box for box in block.boxes if box[2].name == "Utility timber"]
        steps = np.linspace(0, 1, 13)
        sag = 4 * steps * (1 - steps) * 0.24
        drops = []
        for i, (x, y, top) in enumerate(self.poles[1::2]):
            pole = next(low for low, high, _ in timber if low[1] < y < high[1])
            start = np.array((x + self.side * 0.086, y, top - 0.88))
            toward = 1 if i % 2 == 0 else -1
            for offset in (1.5 * toward, 0.0, -1.5 * toward):
                target_y = y + offset
                target_z = 3.22
                candidates = [
                    (low, high, low[0] if self.side > 0 else high[0])
                    for low, high, _ in brickwork
                    if low[1] + 0.25 < target_y < high[1] - 0.25
                    and low[2] + 0.08 < target_z < high[2] - 0.08
                ]
                if not candidates:
                    continue
                receiver, _, face_x = min(candidates, key=lambda box: abs(box[2]))
                end = np.array((face_x + self.side * 0.016, target_y, target_z))
                line = start + steps[:, None] * (end - start)
                line[:, 2] -= sag
                if self.drop_is_clear(line, block.boxes, pole, receiver):
                    drops.append(line)
                    break
        return drops

    def drop_is_clear(self, line, boxes, pole, receiver):
        lo = line.min(axis=0) - self.drop_radius
        hi = line.max(axis=0) + self.drop_radius
        obstacles = [
            (low - self.drop_radius, high + self.drop_radius)
            for low, high, _ in boxes
            if low is not pole
            and low is not receiver
            and np.all(low <= hi)
            and np.all(high >= lo)
        ]
        if not obstacles:
            return True
        low, high = np.asarray(obstacles).transpose(1, 0, 2)
        for start, end in pairwise(line):
            direction = end - start
            moving = direction != 0
            stationary = np.all(
                (low[:, ~moving] <= start[~moving])
                & (start[~moving] <= high[:, ~moving]),
                axis=1,
            )
            a = (low[:, moving] - start[moving]) / direction[moving]
            b = (high[:, moving] - start[moving]) / direction[moving]
            enter = np.maximum(0, np.minimum(a, b).max(axis=1))
            leave = np.minimum(1, np.maximum(a, b).min(axis=1))
            if np.any(stationary & (enter <= leave)):
                return False
        return True

    def add_lamps(self, block):
        steel = Material("Lamp housing", (0.22, 0.23, 0.23), 10)
        seam = Material("Lamp rim", (0.11, 0.12, 0.12))
        lens = Material("Lamp lens", (0.38, 0.37, 0.33))
        for x, y, top in self.poles[1::2]:
            start = np.array((x - self.side * 0.10, y, top - 0.96))
            elbow = np.array((x - self.side * 0.67, y, top - 0.67))
            tip = np.array((x - self.side * 1.53, y, top - 0.60))
            self.lamp_arms.extend(((start, elbow), (elbow, tip)))
            block.box(steel, start[0], y, start[2] - 0.17, 0.09, 0.14, 0.33)
            head = tip[0] - self.side * 0.12
            block.box(steel, head, y, tip[2] - 0.038, 0.53, 0.24, 0.14)
            block.box(seam, head, y, tip[2] - 0.070, 0.51, 0.22, 0.032)
            block.box(
                lens, head - self.side * 0.036, y, tip[2] - 0.090, 0.39, 0.16, 0.020
            )

    def draw(self, camera, frame, depth, sun=SUN):
        for lines, radius, color in (
            (self.cables + self.extension_cables, self.cable_radius, (54, 49, 44)),
            (self.drops, self.drop_radius, (63, 57, 51)),
        ):
            for cable in lines:
                for start, end in pairwise(cable):
                    hit = segment_hit(camera, depth, start, end, radius)
                    if hit is not None:
                        rect, visible, t, _ = hit
                        frame[rect][visible] = color
                        depth[rect][visible] = t[visible]
        for start, end in self.lamp_arms:
            hit = segment_hit(camera, depth, start, end, self.lamp_arm_radius)
            if hit is not None:
                rect, visible, t, gap = hit
                normal = -gap[visible]
                normal /= np.maximum(np.linalg.norm(normal, axis=1), 1e-8)[:, None]
                light = 0.70 + 0.30 * np.maximum(0, normal @ sun)[:, None]
                frame[rect][visible] = np.asarray((125, 130, 131)) * light
                depth[rect][visible] = t[visible]


def tree_bark_tone(axis, radius, gaps, view, points, pixel_world):
    """Shade longitudinal ridges around the camera-facing side of a trunk."""
    along = axis / np.linalg.norm(axis)
    across = np.array((0, 1, 0)) - along[1] * along
    across /= np.linalg.norm(across)
    around = np.cross(along, across)
    transverse = view - (view @ along)[:, None] * along
    transverse /= np.maximum(np.linalg.norm(transverse, axis=1), 1e-8)[:, None]
    radial = -gaps + (gaps @ along)[:, None] * along
    visible_radius = np.sqrt(np.maximum(0, radius**2 - (radial * radial).sum(axis=1)))
    surface = radial - visible_radius[:, None] * transverse
    angle = np.arctan2(surface @ around, surface @ across)
    x, y, z = points.T
    phase = 11 * angle + 0.58 * np.sin(6.6 * z + 0.31 * y)
    grain = 0.12 * np.sin(phase) + 0.053 * np.cos(2 * phase + 1.8 * np.sin(2.1 * z + x))
    angular_span = pixel_world / np.maximum(0.20 * radius, visible_radius)
    fade = np.clip(1 - 11 * angular_span / math.tau, 0, 1)
    return 1 + grain * fade**2 * (3 - 2 * fade)


class StreetTrees:
    """Sparse deciduous trees with connected branches and optional foliage."""

    pit_width = 0.72
    pit_length = 0.92
    soil_top = 0.141
    sun = np.array((RoofShadows.sun_x, RoofShadows.sun_y, RoofShadows.sun_z))

    def __init__(
        self,
        seed,
        half,
        block,
        utilities,
        sun=SUN,
        *,
        leaf_on=False,
        clustered=False,
        first_block=True,
        second_block=False,
    ):
        rng = random.Random(f"street-trees:{seed}")
        self.sun = np.array(sun)
        self.side = -utilities.side if utilities is not None else rng.choice((-1, 1))
        self.branch_limit = half + 2.12
        soil = Material("Tree pit soil", (0.12, 0.083, 0.055), 19)
        self.branches = []

        def plant(side, y, growth_rng):
            root = np.array((side * (half + 0.54), y, self.soil_top))
            block.box(
                soil,
                *root[:2],
                0.10,
                self.pit_width,
                self.pit_length,
                self.soil_top - 0.10,
            )
            self.grow(root, growth_rng)

        if first_block:
            for candidates in curbside_sites(
                block, self.side, (16, 42, 74, 104), self.pit_length / 2 + 0.08
            ):
                if candidates:
                    plant(self.side, rng.choice(candidates), rng)
        if second_block:
            far_rng = random.Random(f"second-block-trees:{seed}")
            side = far_rng.choice((-1, 1))
            for station in (151, 171, 191):
                plant(side, station + far_rng.uniform(-1.5, 1.5), far_rng)
                side = -side
        self.projected = [
            (
                a[:2] - a[2] * self.sun[:2] / self.sun[2],
                b[:2] - b[2] * self.sun[:2] / self.sun[2],
                r * 1.22,
            )
            for a, b, r in self.branches
        ]
        self.leaves = []
        self.projected_leaves = []
        if leaf_on or clustered:
            self.leaf_out(seed, clustered=clustered)

    def leaf_out(self, seed, *, clustered=False):
        rng = random.Random(f"tree-leaves:{seed}")
        projection = np.column_stack((np.eye(2), -self.sun[:2] / self.sun[2]))
        facade_limit = self.branch_limit + 0.01

        def add_leaf(center, radii, rgb):
            self.leaves.append((center, radii, rgb))
            axes = projection * radii
            ellipse = axes @ axes.T
            self.projected_leaves.append(
                (projection @ center, np.sqrt(np.diag(ellipse)), np.linalg.inv(ellipse))
            )

        for _, tip, thickness in self.branches:
            if thickness > 0.008 or rng.random() < 0.18:
                continue
            angle = rng.uniform(0, math.tau)
            for lobe in range(3):
                heading = angle + lobe * math.tau / 3
                radii = np.array(
                    (
                        rng.uniform(0.23, 0.36),
                        rng.uniform(0.23, 0.38),
                        rng.uniform(0.20, 0.33),
                    )
                )
                offset = np.array(
                    (
                        0.17 * math.cos(heading),
                        0.18 * math.sin(heading),
                        rng.uniform(-0.10, 0.13),
                    )
                )
                x_limit = facade_limit - radii[0]
                offset[0] = np.clip(tip[0] + offset[0], -x_limit, x_limit) - tip[0]
                yz_length = max(1e-8, np.linalg.norm(offset[1:] / radii[1:]))
                yz_room = math.sqrt(max(0, 1 - (offset[0] / radii[0]) ** 2))
                offset[1:] *= min(1, 0.9 * yz_room / yz_length)
                center = tip + offset
                rgb = np.array(
                    rng.choice(
                        (
                            (0.068, 0.139, 0.043),
                            (0.102, 0.182, 0.056),
                            (0.142, 0.206, 0.066),
                        )
                    )
                )
                if clustered:
                    # The core contains the twig tip. All three lobes fit inside
                    # the original ellipsoid and the lobes overlap the core.
                    direction = np.array(
                        (math.cos(heading + 0.75), math.sin(heading + 0.75), 0.5)
                    )
                    split = 0.41 * radii * direction / math.sqrt(1.25)
                    add_leaf(center - 0.30 * offset, 0.70 * radii, rgb)
                    add_leaf(center + split, 0.55 * radii, 1.06 * rgb)
                    add_leaf(center - split, 0.55 * radii, 0.94 * rgb)
                else:
                    add_leaf(center, radii, rgb)

    def grow(self, root, rng):
        def branch(start, angle, reach, rise, radius):
            end = start + (math.cos(angle) * reach, math.sin(angle) * reach, rise)
            end[0] = np.clip(end[0], -self.branch_limit, self.branch_limit)
            self.branches.append((start, end, radius))
            return end

        trunk = [root]
        for rise, radius in (
            (2.25, 0.13),
            (1.05, 0.092),
            (0.83, 0.063),
            (0.76, 0.036),
            (0.62, 0.018),
        ):
            trunk.append(
                branch(
                    trunk[-1],
                    rng.uniform(0, math.tau),
                    rng.uniform(0.04, 0.24),
                    rise,
                    radius,
                )
            )
        azimuth = rng.uniform(0, math.tau)
        for i, (base, top) in enumerate(pairwise(trunk[1:])):
            for arm in range(2):
                start = base + rng.uniform(0.14, 0.82) * (top - base)
                angle = azimuth + (i * 2 + arm) * 2.4 + rng.uniform(-0.25, 0.25)
                spread = rng.uniform(0.63, 1.06) * (1 - 0.13 * i)
                fork = branch(
                    start, angle, spread, rng.uniform(0.40, 0.67), 0.049 - i * 0.008
                )
                bend = rng.uniform(0.25, 0.65)
                tip = branch(
                    fork,
                    angle + bend,
                    spread * 0.95,
                    rng.uniform(0.32, 0.72),
                    0.022 - i * 0.003,
                )
                twig = branch(
                    fork, angle - 0.75, spread * 0.64, rng.uniform(0.35, 0.62), 0.012
                )
                branch(twig, angle - 1.1, spread * 0.57, 0.32, 0.007)
                branch(tip, angle + bend + 0.49, spread * 0.57, 0.36, 0.008)

    def draw(self, camera, frame, depth, *, bark=False):
        for start, end, radius in self.branches:
            hit = segment_hit(camera, depth, start, end, radius)
            if hit is None:
                continue
            rect, visible, t, gap = hit
            light = 0.95 - 0.25 * (gap[visible] @ self.sun) / radius
            if bark and radius >= 0.06 and visible.any():
                rays = camera.rays[rect][visible]
                distance = t[visible]
                points = camera.eye + distance[:, None] * rays
                light *= tree_bark_tone(
                    end - start,
                    radius,
                    gap[visible],
                    rays,
                    points,
                    distance / camera.focal,
                )
            frame[rect][visible] = np.uint8(light[:, None] * (82, 73, 62))
            depth[rect][visible] = t[visible]
        draw_leaf_volumes(self.leaves, camera, frame, depth, self.sun)

    def shadow_mask(self, points):
        # Project the branches and the receiver into the same horizontal plane.
        ground = points[:, :2] - points[:, 2, None] * self.sun[:2] / self.sun[2]
        x, y = ground.T
        shadow = np.zeros(len(points), dtype=bool)
        for start, end, radius in self.projected:
            lo, hi = np.minimum(start, end) - radius, np.maximum(start, end) + radius
            next_points = (
                ~shadow & (x >= lo[0]) & (x <= hi[0]) & (y >= lo[1]) & (y <= hi[1])
            )
            if not next_points.any():
                continue
            offset = ground[next_points] - start
            axis = end - start
            along = np.clip((offset @ axis) / max(axis @ axis, 1e-12), 0, 1)
            near = offset - along[:, None] * axis
            shadow[next_points] = np.sum(near * near, axis=1) <= radius**2
        for center, extent, inverse in self.projected_leaves:
            low, high = center - extent, center + extent
            next_points = (
                ~shadow
                & (x >= low[0])
                & (x <= high[0])
                & (y >= low[1])
                & (y <= high[1])
            )
            if not next_points.any():
                continue
            offset = ground[next_points] - center
            shadow[next_points] = np.sum((offset @ inverse) * offset, axis=1) <= 1
        return shadow


def render(
    seed,
    narrow,
    output,
    heading,
    *,
    glazing=False,
    road_repairs=False,
    damp_asphalt=False,
    asphalt_filtering=False,
    roof_shadows=False,
    soft_roof_shadows=False,
    varied_stoops=False,
    stoop_weathering=False,
    curb_weathering=False,
    street_utilities=False,
    second_block_utilities=False,
    street_lamps=False,
    utility_drops=False,
    masonry_weathering=False,
    recessed_windows=False,
    brick_window_arches=False,
    painted_rowhouses=False,
    basement_windows=False,
    leaf_off_trees=False,
    leaf_on_trees=False,
    tree_bark=False,
    gutter_leaves=False,
    tree_pit_mulch=False,
    clustered_foliage=False,
    front_gardens=False,
    parked_cars=False,
    parked_bicycles=False,
    curb_hydrants=False,
    bicycle_shadows=False,
    varied_cars=False,
    bumper_details=False,
    car_glazing=False,
    side_mirrors=False,
    wheel_hubs=False,
    sun_azimuth=None,
    sun_altitude=None,
    facade_shadows=False,
    brick_filtering=False,
    sidewalk_slabs=False,
    sidewalk_service_lids=False,
    ground_contact=False,
    door_details=False,
    door_transoms=False,
    entry_lanterns=False,
    rounded_downspouts=False,
    window_boxes=False,
    window_units=False,
    varied_rooflines=False,
    directional_clouds=False,
    daylight_haze=False,
    stoop_railings=False,
    window_shades=False,
    open_cross_street=False,
    corner_storefront=False,
    market_display_glass=False,
    market_awning=False,
    garden_shrubs=False,
    garden_fences=False,
    marked_crosswalks=False,
    street_signs=False,
    stop_signs=False,
    curb_ramps=False,
    curb_drains=False,
    door_numbers=False,
    second_block_trees=False,
    camera_height=1.79,
    camera_pitch=None,
    horizontal_fov=68,
    camera_along=0,
    camera_sidewalk="left",
):
    custom_sun = daylight_direction(sun_azimuth, sun_altitude)
    sun = SUN if custom_sun is None else custom_sun
    lighting = {"sun": sun} if custom_sun is not None else {}
    half, block = build(
        seed,
        narrow,
        varied_stoops=varied_stoops,
        stoop_weathering=stoop_weathering,
        recessed_windows=recessed_windows,
        brick_window_arches=brick_window_arches,
        painted_rowhouses=painted_rowhouses,
        basement_windows=basement_windows,
        front_gardens=front_gardens,
        sidewalk_slabs=sidewalk_slabs,
        door_details=door_details,
        door_transoms=door_transoms,
        entry_lanterns=entry_lanterns,
        rounded_downspouts=rounded_downspouts,
        window_boxes=window_boxes,
        window_units=window_units,
        varied_rooflines=varied_rooflines,
        stoop_railings=stoop_railings,
        open_cross_street=open_cross_street
        or marked_crosswalks
        or street_signs
        or stop_signs
        or curb_drains
        or second_block_trees
        or second_block_utilities,
        garden_shrubs=garden_shrubs,
        corner_storefront=corner_storefront or market_display_glass,
        market_awning=market_awning,
        garden_fences=garden_fences,
        curb_ramps=curb_ramps,
        door_numbers=door_numbers,
    )
    camera = Camera(
        half,
        heading,
        height=camera_height,
        pitch=camera_pitch,
        horizontal_fov=horizontal_fov,
        along=camera_along,
        sidewalk=camera_sidewalk,
    )
    utilities = (
        StreetUtilities(seed, half, block, lamps=street_lamps, drops=utility_drops)
        if street_utilities or street_lamps or second_block_utilities
        else None
    )
    signs = StreetSigns(seed, half, block) if street_signs else None
    leaf_on_trees = leaf_on_trees or clustered_foliage
    first_block_trees = leaf_off_trees or leaf_on_trees or gutter_leaves or tree_bark
    trees = None
    if first_block_trees or second_block_trees:
        trees = StreetTrees(
            seed,
            half,
            block,
            utilities,
            sun,
            leaf_on=leaf_on_trees,
            clustered=clustered_foliage,
            first_block=first_block_trees,
            second_block=second_block_trees,
        )
    bicycles = (
        ParkedBicycles(seed, half, block)
        if parked_bicycles or bicycle_shadows
        else None
    )
    cars = None
    if (
        parked_cars
        or varied_cars
        or bumper_details
        or car_glazing
        or side_mirrors
        or wheel_hubs
    ):
        # The baseline corpus build only needs this module's default renderer.
        from parked_cars import ParkedCars

        cars = ParkedCars(
            seed,
            half,
            sun,
            varied=varied_cars,
            bumper_details=bumper_details,
            side_mirrors=side_mirrors,
            wheel_hubs=wheel_hubs,
        )
    stops = StopSigns(half, block) if stop_signs else None
    if second_block_utilities:
        utilities.extend_across_intersection(seed, block)
    hydrants = None
    extra_masses = cars.shadow_masses if cars else ()
    if curb_hydrants:
        from curb_hydrants import CurbHydrants

        hydrants = CurbHydrants(seed, half, block, trees=trees, bicycles=bicycles)
        extra_masses = (*extra_masses, *hydrants.shadow_masses)
    shadows = (
        RoofShadows(
            block,
            trees,
            extra_masses,
            sun,
            soft=soft_roof_shadows,
            bicycles=bicycles if bicycle_shadows else None,
        )
        if roof_shadows or soft_roof_shadows or custom_sun is not None or leaf_on_trees
        else None
    )
    local_shade = (
        BicycleShade(bicycles, sun) if bicycle_shadows and shadows is None else None
    )
    repairs = RoadRepairs(seed, half) if road_repairs else None
    damp = DampAsphalt(seed, half) if damp_asphalt else None
    litter = GutterLeaves(seed, half, block) if gutter_leaves else None
    mulch = TreePitMulch(seed, block) if tree_pit_mulch and trees is not None else None
    crosswalks = CrosswalkPaint(seed, half) if marked_crosswalks else None
    drains = CurbDrains(half) if curb_drains else None
    weathering = MasonryWeathering(seed) if masonry_weathering else None
    sidewalk = SidewalkSlabs(seed, half) if sidewalk_slabs else None
    service_lids = (
        SidewalkServiceLids(seed, half, block) if sidewalk_service_lids else None
    )
    contact = GroundContactShade(block) if ground_contact else None
    clouds = DirectionalClouds(seed) if directional_clouds else None
    shades = WindowShades(seed) if window_shades else None
    reflections = (
        FacadeReflections(block, half + 2.35, sun, clouds=clouds)
        if glazing or shades is not None
        else None
    )
    trim_shadows = TrimShadows(block, sun) if facade_shadows else None
    sky = (
        clouds.color(camera.rays)
        if clouds is not None
        else sky_color(camera.sky_direction_z)
    )
    display_windows = (
        {
            index: MarketDisplay(seed, bay, *block.boxes[index][:2])
            for bay, index in enumerate(block.storefront_display)
        }
        if market_display_glass
        else {}
    )
    frame = sky.astype(np.uint8)
    depth = np.full(frame.shape[:2], np.inf)
    # Project each box to bound the ray/plane tests. Depth resolves all occlusions.
    for box_index, (low, high, mat) in enumerate(block.boxes):
        if box_index in block.downspouts:
            draw_downspout(
                camera, frame, depth, low, high, mat, block.downspouts[box_index], sun
            )
            continue
        curb_normal = block.curb_boxes.get(box_index) if curb_weathering else None
        arch = block.brick_arches.get(box_index)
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
                window = axis == 0 and mat.name == "Window glass"
                backing = (
                    shades.backing(points, camera.eye, low, high)
                    if window and shades is not None
                    else None
                )
                reflective_transom = (
                    glazing and axis == 0 and mat.name == "Transom glass"
                )
                if (window and (glazing or backing is not None)) or reflective_transom:
                    frame[rect][visible] = reflections.color(
                        points, camera.eye, sign, backing=backing
                    )
                else:
                    shading = lighting
                    if (
                        shadows is not None
                        and axis == 2
                        and sign == 1
                        and plane <= 0.155
                    ):
                        shading = {
                            **lighting,
                            "shadowed": shadows.pavement_shade(points),
                        }
                    elif (
                        local_shade is not None
                        and axis == 2
                        and sign == 1
                        and plane <= 0.155
                    ):
                        shading = {
                            **lighting,
                            "local_shadowed": local_shade.mask(points),
                        }
                    elif (
                        trim_shadows is not None
                        and axis == 0
                        and mat.brick
                        and sign * sun[0] > 0
                    ):
                        shading = {
                            **lighting,
                            "trim_shadowed": trim_shadows.mask(points, sign),
                        }
                    if brick_filtering and mat.brick and axis < 2:
                        shading = {
                            **shading,
                            "brick_footprint": camera.brick_footprint(
                                rays[visible], t[visible], axis
                            ),
                        }
                    if (
                        contact is not None
                        and axis == 2
                        and sign == 1
                        and plane <= 0.155
                        and mat.name
                        in ("Sidewalk slabs", "Garden path", "Weathered asphalt")
                    ):
                        shading = {**shading, "contact_shade": contact.sample(points)}
                    elif (
                        block.market_awning is not None
                        and mat.name.startswith("Storefront ")
                        and axis == 1
                        and sign == -1
                    ):
                        shading = {
                            **shading,
                            "trim_shadowed": block.market_awning.shadow(points, sun),
                        }
                    road_surface = (
                        mat.name == "Weathered asphalt" and axis == 2 and sign == 1
                    )
                    if road_surface and (
                        asphalt_filtering
                        or damp is not None
                        or litter is not None
                        or crosswalks is not None
                        or drains is not None
                    ):
                        ground_footprint = camera.pixel_footprint(
                            rays[visible], t[visible], axis
                        )[:, :2]
                        if asphalt_filtering:
                            shading = {**shading, "asphalt_footprint": ground_footprint}
                    if axis == 1 and sign == -1 and box_index in display_windows:
                        shaded = display_windows[box_index].color(
                            points, rays[visible], shading.get("trim_shadowed", False)
                        )
                    else:
                        shaded = shade(mat, points, axis, sign, half, **shading)
                    if signs is not None:
                        shaded = signs.color(shaded, points, mat, low, high, axis, sign)
                    if mat.name == "Storefront fascia" and axis == 1 and sign == -1:
                        letters = face_label_opacity(
                            points, block.storefront_label, low, high, axis, sign
                        )
                        shaded = np.uint8(
                            shaded
                            + letters * (np.minimum(230, 1.7 * shaded + 42) - shaded)
                        )
                    if block.door_numbers is not None:
                        shaded = block.door_numbers.color(
                            shaded, points, mat, low, high, axis, sign
                        )
                    if weathering is not None and mat.brick and axis < 2:
                        shaded = weathering.color(shaded, points, axis)
                    if arch is not None and axis == 0 and sign == arch.normal:
                        arched = arch.mask(points)
                        if arched.any():
                            footprint = camera.brick_footprint(
                                rays[visible][arched], t[visible][arched], axis
                            )
                            in_trim_shadow = shading.get("trim_shadowed")
                            shaded[arched] = arch.color(
                                shaded[arched],
                                points[arched],
                                footprint,
                                mat.color,
                                sun,
                                in_trim_shadow[arched]
                                if in_trim_shadow is not None
                                else None,
                                mortar_color=mat.mortar_color,
                            )
                    if box_index in block.stoop_steps and (
                        (axis == 2 and sign == 1)
                        or (axis == 0 and sign == (1 if low[0] < 0 else -1))
                    ):
                        footprint = camera.pixel_footprint(
                            rays[visible], t[visible], axis
                        )
                        shaded = weather_stoop(
                            shaded, points, low, high, axis, footprint
                        )
                    if curb_normal is not None and (
                        (axis == 2 and sign == 1) or (axis == 0 and sign == curb_normal)
                    ):
                        footprint = camera.pixel_footprint(
                            rays[visible], t[visible], axis
                        )
                        shaded = weather_curb(shaded, points, footprint)
                    if (
                        sidewalk is not None
                        and mat.name == "Sidewalk slabs"
                        and axis == 2
                        and sign == 1
                    ):
                        shaded = sidewalk.color(shaded, points)
                    if (
                        service_lids is not None
                        and mat.name == "Sidewalk slabs"
                        and axis == 2
                        and sign == 1
                        and plane == 0.14
                    ):
                        footprint = camera.pixel_footprint(
                            rays[visible], t[visible], axis
                        )
                        shaded = service_lids.color(shaded, points, footprint)
                    if (
                        mulch is not None
                        and box_index in mulch.chips
                        and axis == 2
                        and sign == 1
                    ):
                        footprint = camera.pixel_footprint(
                            rays[visible], t[visible], axis
                        )
                        shaded = mulch.color(shaded, points, footprint, box_index)
                    if road_surface:
                        if damp is not None:
                            shaded = damp.color(
                                shaded, points, rays[visible], ground_footprint
                            )
                        if repairs is not None:
                            shaded = repairs.color(shaded, points)
                        if litter is not None:
                            shaded = litter.color(shaded, points, ground_footprint)
                        if drains is not None:
                            shaded = drains.color(shaded, points, ground_footprint)
                        if crosswalks is not None:
                            shaded = crosswalks.color(shaded, points, ground_footprint)
                        if cars is not None:
                            shaded = cars.shade_road(shaded, points)
                    frame[rect][visible] = shaded
                depth[rect][visible] = t[visible]
    for ramp in block.curb_ramps:
        ramp.draw(camera, frame, depth, half, lighting, shadows, sidewalk)
    if block.market_awning is not None:
        block.market_awning.draw(camera, frame, depth, sun)
    if block.railings is not None:
        block.railings.draw(camera, frame, depth, sun)
    if block.shrubs is not None:
        block.shrubs.draw(camera, frame, depth, sun)
    if block.window_box_leaves:
        draw_leaf_volumes(block.window_box_leaves, camera, frame, depth, sun)
    if cars is not None:

        def reflected_sky(directions):
            if clouds is not None:
                return clouds.color(directions)
            return sky_color(directions[:, 2])

        cars.draw(camera, frame, depth, reflected_sky if car_glazing else None)
    if hydrants is not None:
        hydrants.draw(camera, frame, depth, sun)
    if bicycles is not None:
        bicycles.draw(camera, frame, depth, sun)
    if utilities is not None:
        utilities.draw(camera, frame, depth, sun)
    if stops is not None:
        stops.draw(camera, frame, depth, sun)
    if trees is not None:
        trees.draw(camera, frame, depth, bark=tree_bark)
    if daylight_haze:
        apply_daylight_haze(frame, depth, camera.rays)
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
    parser.add_argument(
        "--glazing",
        action="store_true",
        help="Reflect the opposing row and sky in street-facing panes",
    )
    parser.add_argument(
        "--road-repairs",
        action="store_true",
        help="Show asphalt seams and utility covers",
    )
    parser.add_argument(
        "--damp-asphalt",
        action="store_true",
        help="Darken irregular asphalt patches and give them a grazing sheen",
    )
    parser.add_argument(
        "--asphalt-filtering",
        action="store_true",
        help="Filter fine asphalt grain over the projected pixel footprint",
    )
    parser.add_argument(
        "--roof-shadows",
        action="store_true",
        help="Cast roofline shadows onto the pavement",
    )
    parser.add_argument(
        "--varied-stoops",
        action="store_true",
        help="Vary rowhouse entrance bays and stoop treads from the block seed",
    )
    parser.add_argument(
        "--stoop-weathering",
        action="store_true",
        help="Add lighter stone nosings and darker weathered risers",
    )
    parser.add_argument(
        "--curb-weathering",
        action="store_true",
        help="Weather limestone curb tops and road-facing sides",
    )
    parser.add_argument(
        "--street-utilities",
        action="store_true",
        help="Place seeded curbside poles and overhead cables",
    )
    parser.add_argument(
        "--second-block-utilities",
        action="store_true",
        help="Open the far intersection and continue the utility line along the next block",
    )
    parser.add_argument(
        "--street-lamps",
        action="store_true",
        help="Add unlit streetlights to alternate utility poles",
    )
    parser.add_argument(
        "--utility-drops",
        action="store_true",
        help="Connect selected existing utility poles to nearby rowhouses",
    )
    parser.add_argument(
        "--painted-rowhouses",
        action="store_true",
        help="Paint the brick and mortar of a few seeded first-block houses",
    )
    parser.add_argument(
        "--masonry-weathering",
        action="store_true",
        help="Add seeded weathering to exposed brick walls",
    )
    parser.add_argument(
        "--recessed-windows",
        action="store_true",
        help="Set window sashes behind the brick facade plane",
    )
    parser.add_argument(
        "--brick-window-arches",
        action="store_true",
        help="Shade segmental brick courses above selected upper window heads",
    )
    parser.add_argument(
        "--basement-windows",
        action="store_true",
        help="Recess small basement windows into selected rowhouse foundations",
    )
    parser.add_argument(
        "--leaf-off-trees",
        action="store_true",
        help="Add seeded leafless curbside trees",
    )
    parser.add_argument(
        "--tree-bark",
        action="store_true",
        help="Add filtered bark ridges to the larger street-tree trunks",
    )
    parser.add_argument(
        "--gutter-leaves",
        action="store_true",
        help="Scatter fallen leaves in the asphalt gutter beside street trees",
    )
    parser.add_argument(
        "--tree-pit-mulch",
        action="store_true",
        help="Add a mulch texture to the soil around existing street trees",
    )
    parser.add_argument(
        "--front-gardens",
        action="store_true",
        help="Set back groups of rowhouses behind shallow front gardens",
    )
    parser.add_argument(
        "--parked-cars",
        action="store_true",
        help="Place seeded compact cars along one curb",
    )
    parser.add_argument(
        "--sun-azimuth",
        type=float,
        help="Sun bearing in degrees from the street axis toward positive X",
    )
    parser.add_argument(
        "--sun-altitude",
        type=float,
        help="Sun elevation in degrees above the horizon (1–90)",
    )
    parser.add_argument(
        "--facade-shadows",
        action="store_true",
        help="Cast trim shadows onto sun-facing brick",
    )
    parser.add_argument(
        "--brick-filtering",
        action="store_true",
        help="Filter mortar and brick detail using the projected pixel size",
    )
    parser.add_argument(
        "--sidewalk-slabs",
        action="store_true",
        help="Vary sidewalk concrete and shade the joints between slabs",
    )
    parser.add_argument(
        "--sidewalk-service-lids",
        action="store_true",
        help="Add small flush cast-iron lids to the sidewalk slabs",
    )
    parser.add_argument(
        "--ground-contact",
        action="store_true",
        help="Darken pavement softly beside masonry, stoops and garden walls",
    )
    parser.add_argument(
        "--door-details",
        action="store_true",
        help="Add profile and hardware to rowhouse doors",
    )
    parser.add_argument(
        "--door-transoms",
        action="store_true",
        help="Add divided glazed transoms above selected rowhouse door panes",
    )
    parser.add_argument(
        "--entry-lanterns",
        action="store_true",
        help="Mount small unlit wall lanterns beside selected rowhouse doors",
    )
    parser.add_argument(
        "--rounded-downspouts",
        action="store_true",
        help="Round the rowhouse downspouts and mount them with short iron straps",
    )
    parser.add_argument(
        "--window-boxes",
        action="store_true",
        help="Add small planted troughs beneath selected ground-floor windows",
    )
    parser.add_argument(
        "--window-units",
        action="store_true",
        help="Seat small air conditioners in selected upper rowhouse windows",
    )
    parser.add_argument(
        "--camera-height",
        type=float,
        default=1.79,
        help="Camera height above the road in metres (0.9–2.2)",
    )
    parser.add_argument(
        "--camera-pitch",
        type=float,
        help="Camera pitch in degrees, positive looking up (-15–15)",
    )
    parser.add_argument(
        "--horizontal-fov",
        type=float,
        default=68,
        help="Horizontal field of view in degrees (40–95)",
    )
    parser.add_argument(
        "--camera-along",
        type=float,
        default=0,
        help="Position in metres along the chosen sidewalk (-12–116)",
    )
    parser.add_argument(
        "--camera-sidewalk",
        choices=("left", "right"),
        default="left",
        help="Sidewalk to stand on when looking down the street",
    )
    parser.add_argument(
        "--varied-cars",
        action="store_true",
        help="Park cars with compact and upright rooflines along the curb",
    )
    parser.add_argument(
        "--parked-bicycles",
        action="store_true",
        help="Park two bicycles at small curbside racks",
    )
    parser.add_argument(
        "--curb-hydrants",
        action="store_true",
        help="Set compact painted fire hydrants on clear sidewalk beside the curb",
    )
    parser.add_argument(
        "--bicycle-shadows",
        action="store_true",
        help="Cast pavement shadows from the parked bicycle frames and racks",
    )
    parser.add_argument(
        "--bumper-details",
        action="store_true",
        help="Show front grilles and rear plates on parked cars",
    )
    parser.add_argument(
        "--car-glazing",
        action="store_true",
        help="Reflect the daylight sky in parked-car windshield and side glass",
    )
    parser.add_argument(
        "--side-mirrors",
        action="store_true",
        help="Fit compact side mirrors to the parked cars",
    )
    parser.add_argument(
        "--wheel-hubs",
        action="store_true",
        help="Give the parked-car hubcaps recessed slots and a center cap",
    )
    parser.add_argument(
        "--varied-rooflines",
        action="store_true",
        help="Vary rowhouse cornice heights and add masonry chimneys",
    )
    parser.add_argument(
        "--directional-clouds",
        action="store_true",
        help="Add thin clouds to the sky and window reflections",
    )
    parser.add_argument(
        "--daylight-haze",
        action="store_true",
        help="Soften distant street surfaces toward the daylight horizon",
    )
    parser.add_argument(
        "--stoop-railings",
        action="store_true",
        help="Add metal handrails along the edges of rowhouse stoops",
    )
    parser.add_argument(
        "--window-shades",
        action="store_true",
        help="Show partly lowered fabric shades behind selected panes",
    )
    parser.add_argument(
        "--detailed-street",
        action="store_true",
        help="Combine the current street detail options for a preview",
    )
    parser.add_argument(
        "--open-cross-street",
        action="store_true",
        help="Open the far intersection and render a second block",
    )
    parser.add_argument(
        "--corner-storefront",
        action="store_true",
        help="Open the far crossing and give one corner a small market storefront",
    )
    parser.add_argument(
        "--market-display-glass",
        action="store_true",
        help="Show dim shelves and boxes behind the corner market display glass",
    )
    parser.add_argument(
        "--market-awning",
        action="store_true",
        help="Add a sloped striped cloth awning above the corner market",
    )
    parser.add_argument(
        "--garden-shrubs",
        action="store_true",
        help="Grow low shrubs inside front garden beds",
    )
    parser.add_argument(
        "--garden-fences",
        action="store_true",
        help="Add open iron fences along front garden walls",
    )
    parser.add_argument(
        "--marked-crosswalks",
        action="store_true",
        help="Paint faded pedestrian stripes at the open far crossing",
    )
    parser.add_argument(
        "--leaf-on-trees",
        action="store_true",
        help="Add a light spring canopy to the street trees",
    )
    parser.add_argument(
        "--clustered-foliage",
        action="store_true",
        help="Use smaller overlapping lobes in the spring tree crowns",
    )
    parser.add_argument(
        "--street-signs",
        action="store_true",
        help="Add paired street names at the far crossing",
    )
    parser.add_argument(
        "--stop-signs",
        action="store_true",
        help="Open the far crossing and add stop signs facing both main street approaches",
    )
    parser.add_argument(
        "--curb-ramps",
        action="store_true",
        help="Slope four sidewalk ends down to the open far crossing",
    )
    parser.add_argument(
        "--curb-drains",
        action="store_true",
        help="Add flush storm-drain grates beside the open far crossing",
    )
    parser.add_argument(
        "--door-numbers",
        action="store_true",
        help="Add numbered plaques to the rowhouse entrances",
    )
    parser.add_argument(
        "--second-block-trees",
        action="store_true",
        help="Plant three street trees beyond the open far crossing",
    )
    parser.add_argument(
        "--soft-roof-shadows",
        action="store_true",
        help="Soften geometric shadow edges on the pavement",
    )
    args = parser.parse_args()
    if args.heading is not None and not math.isfinite(args.heading):
        parser.error("--heading must be finite")
    try:
        daylight_direction(args.sun_azimuth, args.sun_altitude)
        Camera.check_framing(
            args.camera_height,
            args.camera_pitch,
            args.horizontal_fov,
            along=args.camera_along,
        )
    except ValueError as error:
        parser.error(str(error))
    if args.detailed_street:
        for flag in DETAILED_STREET_FLAGS:
            setattr(args, flag, True)
    render(
        args.seed,
        args.narrow,
        args.output,
        args.heading,
        glazing=args.glazing,
        road_repairs=args.road_repairs,
        damp_asphalt=args.damp_asphalt,
        asphalt_filtering=args.asphalt_filtering,
        roof_shadows=args.roof_shadows,
        soft_roof_shadows=args.soft_roof_shadows,
        varied_stoops=args.varied_stoops,
        stoop_weathering=args.stoop_weathering,
        curb_weathering=args.curb_weathering,
        street_utilities=args.street_utilities,
        second_block_utilities=args.second_block_utilities,
        street_lamps=args.street_lamps,
        utility_drops=args.utility_drops,
        masonry_weathering=args.masonry_weathering,
        recessed_windows=args.recessed_windows,
        brick_window_arches=args.brick_window_arches,
        painted_rowhouses=args.painted_rowhouses,
        basement_windows=args.basement_windows,
        leaf_off_trees=args.leaf_off_trees,
        leaf_on_trees=args.leaf_on_trees,
        tree_bark=args.tree_bark,
        gutter_leaves=args.gutter_leaves,
        tree_pit_mulch=args.tree_pit_mulch,
        clustered_foliage=args.clustered_foliage,
        front_gardens=args.front_gardens,
        parked_cars=args.parked_cars,
        parked_bicycles=args.parked_bicycles,
        curb_hydrants=args.curb_hydrants,
        bicycle_shadows=args.bicycle_shadows,
        varied_cars=args.varied_cars,
        bumper_details=args.bumper_details,
        car_glazing=args.car_glazing,
        side_mirrors=args.side_mirrors,
        wheel_hubs=args.wheel_hubs,
        sun_azimuth=args.sun_azimuth,
        sun_altitude=args.sun_altitude,
        facade_shadows=args.facade_shadows,
        brick_filtering=args.brick_filtering,
        sidewalk_slabs=args.sidewalk_slabs,
        sidewalk_service_lids=args.sidewalk_service_lids,
        ground_contact=args.ground_contact,
        door_details=args.door_details,
        door_transoms=args.door_transoms,
        entry_lanterns=args.entry_lanterns,
        rounded_downspouts=args.rounded_downspouts,
        window_boxes=args.window_boxes,
        window_units=args.window_units,
        varied_rooflines=args.varied_rooflines,
        directional_clouds=args.directional_clouds,
        daylight_haze=args.daylight_haze,
        stoop_railings=args.stoop_railings,
        window_shades=args.window_shades,
        open_cross_street=args.open_cross_street,
        corner_storefront=args.corner_storefront,
        market_display_glass=args.market_display_glass,
        market_awning=args.market_awning,
        garden_shrubs=args.garden_shrubs,
        garden_fences=args.garden_fences,
        marked_crosswalks=args.marked_crosswalks,
        street_signs=args.street_signs,
        stop_signs=args.stop_signs,
        curb_ramps=args.curb_ramps,
        curb_drains=args.curb_drains,
        door_numbers=args.door_numbers,
        second_block_trees=args.second_block_trees,
        camera_height=args.camera_height,
        camera_pitch=args.camera_pitch,
        horizontal_fov=args.horizontal_fov,
        camera_along=args.camera_along,
        camera_sidewalk=args.camera_sidewalk,
    )
