"""Original low-poly compact cars, with world dimensions in metres."""

import random
from dataclasses import dataclass
from itertools import pairwise

import numpy as np

CABIN_GLASS = (60, 71, 75)


@dataclass(frozen=True)
class ParkingSpace:
    x: float
    y: float
    width: float
    length: float


def ring(width, length, height, bevel, center=0):
    x, y = width / 2, length / 2
    return np.array(
        (
            (-x + bevel, center - y, height),
            (x - bevel, center - y, height),
            (x, center - y + bevel, height),
            (x, center + y - bevel, height),
            (x - bevel, center + y, height),
            (-x + bevel, center + y, height),
            (-x, center + y - bevel, height),
            (-x, center - y + bevel, height),
        )
    )


def quad(mesh, a, b, c, d, color):
    mesh.append((np.array((a, b, c)), color))
    mesh.append((np.array((a, c, d)), color))


def join_rings(mesh, lower, upper, color, pillar=None):
    for i in range(len(lower)):
        j = (i + 1) % len(lower)
        if pillar is not None and i in (2, 6):
            low = [lower[i] + (lower[j] - lower[i]) * f for f in (0, 0.43, 0.52, 1)]
            high = [upper[i] + (upper[j] - upper[i]) * f for f in (0, 0.43, 0.52, 1)]
            for k, band in enumerate((color, pillar, color)):
                quad(mesh, low[k], low[k + 1], high[k + 1], high[k], band)
        else:
            quad(mesh, lower[i], lower[j], upper[j], upper[i], color)


def cap_ring(mesh, vertices, color):
    center = vertices.mean(axis=0)
    for i in range(len(vertices)):
        mesh.append(
            (np.array((center, vertices[i], vertices[(i + 1) % len(vertices)])), color)
        )


CABIN_PROFILES = {
    "standard": (
        (0.89, 0.61, 0.84, 0.12, 0.13),
        (0.86, 0.54, 0.95, 0.11, 0.13),
        (0.73, 0.38, 1.34, 0.10, 0.13),
        (0.71, 0.36, 1.40, 0.10, 0.13),
    ),
    "compact": (
        (0.89, 0.59, 0.84, 0.12, 0.05),
        (0.84, 0.50, 0.91, 0.11, 0.01),
        (0.70, 0.31, 1.26, 0.10, 0.02),
        (0.67, 0.29, 1.31, 0.10, 0.02),
    ),
    "upright": (
        (0.89, 0.69, 0.84, 0.12, 0.23),
        (0.85, 0.65, 0.96, 0.10, 0.25),
        (0.78, 0.52, 1.47, 0.09, 0.32),
        (0.76, 0.50, 1.53, 0.09, 0.32),
    ),
}


def cabin_rings(width, length, profile):
    return [
        ring(width * w, length * l, height, bevel, center)
        for w, l, height, bevel, center in CABIN_PROFILES[profile]
    ]


def add_bumper_details(mesh, width, length):
    def panel(side, left, right, bottom, top, offset, color):
        def vertex(x, z):
            taper = (z - 0.51) / (0.76 - 0.51) * 0.04
            return (x, side * (length * (1 - taper) / 2 + offset), z)

        face = [
            vertex(x, z)
            for x, z in ((left, bottom), (right, bottom), (right, top), (left, top))
        ]
        quad(mesh, *(face if side < 0 else face[::-1]), color)

    grille = 0.19 * width
    panel(-1, -grille, grille, 0.544, 0.686, 0.003, (45, 46, 47))
    panel(-1, -grille + 0.018, grille - 0.018, 0.560, 0.670, 0.004, (22, 25, 26))
    for bottom in (0.578, 0.608, 0.638):
        panel(
            -1,
            -grille + 0.030,
            grille - 0.030,
            bottom,
            bottom + 0.008,
            0.005,
            (86, 90, 90),
        )
    panel(1, -0.173, 0.173, 0.543, 0.690, 0.003, (59, 61, 61))
    panel(1, -0.151, 0.151, 0.558, 0.675, 0.004, (182, 182, 155))
    panel(1, -0.124, 0.124, 0.644, 0.661, 0.005, (73, 87, 102))
    for x, height in (
        (-0.115, 0.039),
        (-0.078, 0.044),
        (-0.044, 0.034),
        (0.019, 0.041),
        (0.052, 0.044),
        (0.091, 0.036),
    ):
        panel(1, x, x + 0.016, 0.587, 0.587 + height, 0.005, (52, 55, 58))


def add_side_mirrors(mesh, width, length, paint):
    casing = tuple(round(0.73 * channel + 11) for channel in paint)
    stem_color = (44, 46, 47)
    mirror_glass = (115, 128, 131)
    y = -0.21 * length

    def profile(center_x, distance, scale):
        shape = scale * ring(0.164, 0.122, 0, 0.019)
        return np.column_stack(
            (
                center_x + shape[:, 0],
                np.full(len(shape), y + distance),
                0.884 + shape[:, 1],
            )
        )

    for side in (-1, 1):
        mount = 0.426 * width
        end = 0.50 * width + 0.031
        stem_width = end - mount
        stem_center = np.array((side * (mount + end) / 2, y, 0))
        stem_bottom, stem_top = (
            stem_center + ring(stem_width, 0.058, z, 0.008) for z in (0.815, 0.853)
        )
        join_rings(mesh, stem_bottom, stem_top, stem_color)
        cap_ring(mesh, stem_bottom[::-1], stem_color)
        cap_ring(mesh, stem_top, stem_color)

        center_x = side * (width / 2 + 0.023)
        front, back = profile(center_x, -0.073, 0.82), profile(center_x, 0.083, 1)
        join_rings(mesh, front[::-1], back[::-1], casing)
        cap_ring(mesh, front, casing)
        glass = profile(center_x, 0.086, 0.81)
        join_rings(mesh, back[::-1], glass[::-1], stem_color)
        cap_ring(mesh, glass[::-1], mirror_glass)


def add_wheel_hub(mesh, outer, side):
    """Shape a rim, inset slots, and center cap inside the existing hub outline."""
    center = outer.mean(axis=0)

    def inset(scale, depth):
        ring = center + (outer - center) * scale
        ring[:, 0] -= side * depth
        return ring

    lip = inset(0.84, 0)
    # The relief is shallow enough to stay inside the rim at a grazing view.
    well = inset(0.66, 0.00045)
    plate = inset(0.43, 0.00038)
    boss = inset(0.30, 0.00014)
    join_rings(mesh, outer, lip, (131, 136, 133))
    join_rings(mesh, lip, well, (92, 97, 95))
    for i in range(len(well)):
        j = (i + 1) % len(well)
        color = (112, 117, 115) if i % 2 == 0 else (63, 68, 67)
        quad(mesh, well[i], well[j], plate[j], plate[i], color)
    join_rings(mesh, plate, boss, (106, 112, 111))
    cap_ring(mesh, boss, (126, 132, 129))


def car_mesh(
    width,
    length,
    paint,
    *,
    cabin=None,
    bumper_details=False,
    side_mirrors=False,
    wheel_hubs=False,
):
    mesh = []
    body = [
        ring(width * w, length * l, z, b)
        for w, l, z, b in (
            (0.90, 0.92, 0.28, 0.18),
            (1, 1, 0.51, 0.18),
            (0.97, 0.96, 0.76, 0.16),
            (0.87, 0.88, 0.86, 0.14),
        )
    ]
    for lower, upper in pairwise(body):
        join_rings(mesh, lower, upper, paint)
    cap_ring(mesh, body[-1], paint)

    # Door edges and handles follow the sloping outer side of the body.
    for side in (-1, 1):

        def body_side(y, z, side=side):
            inset = (z - 0.51) / (0.76 - 0.51) * 0.03
            return (side * (width * (1 - inset) / 2 + 0.002), y, z)

        seam = tuple(component * 0.65 for component in paint)
        for y in (-length * 0.17, length * 0.09):
            panel = [
                body_side(y - 0.008, 0.54),
                body_side(y + 0.008, 0.54),
                body_side(y + 0.008, 0.75),
                body_side(y - 0.008, 0.75),
            ]
            quad(mesh, *(panel if side > 0 else panel[::-1]), seam)
            handle = [
                body_side(y + 0.03, 0.715),
                body_side(y + 0.15, 0.715),
                body_side(y + 0.15, 0.739),
                body_side(y + 0.03, 0.739),
            ]
            quad(mesh, *(handle if side > 0 else handle[::-1]), (58, 57, 54))

    if cabin is None:
        cabin = cabin_rings(width, length, "standard")
    join_rings(mesh, cabin[0], cabin[1], paint)
    join_rings(mesh, cabin[1], cabin[2], CABIN_GLASS, pillar=paint)
    join_rings(mesh, cabin[2], cabin[3], paint)
    cap_ring(mesh, cabin[-1], paint)

    # Wheels are faceted cylinders with the outer caps and hubs facing the curb.
    angles = np.arange(12) * np.pi / 6
    circle = np.column_stack((np.cos(angles), np.sin(angles)))
    radius = 0.265
    for side in (-1, 1):
        for axle in (-length * 0.29, length * 0.29):
            outside = side * (width / 2 - 0.018)
            tread = circle * radius + (axle, radius)
            inner = np.column_stack((np.full(12, outside - side * 0.16), tread))
            outer = np.column_stack((np.full(12, outside), tread))
            join_rings(
                mesh,
                inner if side > 0 else outer,
                outer if side > 0 else inner,
                (34, 33, 32),
            )
            cap_ring(mesh, outer if side > 0 else outer[::-1], (35, 35, 35))
            hub = np.column_stack(
                (np.full(12, outside + side * 0.006), circle * 0.139 + (axle, radius))
            )
            hub = hub if side > 0 else hub[::-1]
            if wheel_hubs:
                add_wheel_hub(mesh, hub, side)
            else:
                cap_ring(mesh, hub, (135, 139, 136))

    # Follow the bumper slope so the fixtures remain flush with the body.
    for side in (-1, 1):
        color = (224, 218, 185) if side < 0 else (153, 35, 26)

        def lens(x, z, side=side):
            taper = (z - 0.51) / (0.76 - 0.51) * 0.04
            return (x, side * (length * (1 - taper) / 2 + 0.003), z)

        for x in (-width * 0.31, width * 0.31):
            a, b = x - 0.095, x + 0.095
            face = [lens(a, 0.55), lens(b, 0.55), lens(b, 0.68), lens(a, 0.68)]
            quad(mesh, *(face if side < 0 else face[::-1]), color)
    if bumper_details:
        add_bumper_details(mesh, width, length)
    if side_mirrors:
        add_side_mirrors(mesh, width, length, paint)
    return mesh


def cabin_reflection(rays, normal, shaded, sky):
    """Sample the sky along reflection rays, with a muted roadward tone."""
    unit = rays / np.linalg.norm(rays, axis=1)[:, None]
    incidence = unit @ normal
    reflected = unit - 2 * incidence[:, None] * normal
    sky_share = np.clip(0.5 + reflected[:, 2] / 0.14, 0, 1)[:, None]
    road_tone = np.array((87, 85, 81))
    sky_tone = sky(reflected) * (0.88, 0.94, 1.0)
    environment = road_tone + sky_share * (sky_tone - road_tone)
    fresnel = (0.19 + 0.48 * (1 - np.minimum(1, abs(incidence))) ** 5)[:, None]
    return np.uint8(np.clip(shaded + fresnel * (environment - shaded), 0, 255))


class ParkedCars:
    curb_gap = 0.16
    sun = np.array((0.68, -0.36, 0.64))

    def __init__(
        self,
        seed,
        half,
        sun=None,
        *,
        varied=False,
        bumper_details=False,
        side_mirrors=False,
        wheel_hubs=False,
    ):
        if sun is not None:
            self.sun = np.array(sun)
        rng = random.Random(f"parked-cars:{seed}")
        lane = rng.choice((-1, 1))
        self.sites = []
        self.triangles = []
        self.shadow_masses = []
        profiles = ["compact", "upright"] * 2
        if varied:
            random.Random(f"parked-car-profiles:{seed}").shuffle(profiles)
        for index, station in enumerate((10, 29, 58, 93)):
            width = rng.uniform(1.62, 1.79)
            length = rng.uniform(3.84, 4.25)
            site = ParkingSpace(
                lane * (half - self.curb_gap - width / 2),
                station + rng.uniform(-1.9, 1.9),
                width,
                length,
            )
            self.sites.append(site)
            paint = rng.choice(
                (
                    (146, 151, 150),
                    (54, 73, 91),
                    (113, 53, 47),
                    (79, 95, 85),
                    (171, 165, 145),
                )
            )
            orientation = rng.choice((-1, 1))
            center = np.array((site.x, site.y, 0))
            rotation = (orientation, orientation, 1)
            cabin = cabin_rings(width, length, profiles[index]) if varied else None
            self.triangles.extend(
                (center + triangle * rotation, color)
                for triangle, color in car_mesh(
                    width,
                    length,
                    paint,
                    cabin=cabin,
                    bumper_details=bumper_details,
                    side_mirrors=side_mirrors,
                    wheel_hubs=wheel_hubs,
                )
            )
            self.shadow_masses.append(
                (
                    center - (width / 2, length / 2, 0),
                    center + (width / 2, length / 2, 0.86),
                )
            )
            if cabin is not None:
                vertices = center + np.concatenate(cabin) * rotation
                self.shadow_masses.append((vertices.min(axis=0), vertices.max(axis=0)))
            else:
                bounds = (width * 0.78 / 2, length * 0.44 / 2)
                self.shadow_masses.append(
                    (center - (*bounds, 0), center + (*bounds, 1.40))
                )

    def shade_road(self, shaded, points):
        """Concentrate contact shadow beneath the chassis, even in roof shade."""
        x, y = points[:, :2].T
        brightness = np.ones(len(points))
        for site in self.sites:
            dx = abs(x - site.x) / (site.width * 0.64)
            dy = abs(y - site.y) / (site.length * 0.58)
            edge = np.maximum(dx, dy)
            brightness *= 0.60 + 0.40 * np.clip((edge - 0.65) / 0.35, 0, 1)
        return np.uint8(shaded * brightness[:, None])

    def draw(self, camera, frame, depth, sky=None):
        draw_mesh(self.triangles, camera, frame, depth, self.sun, sky)


def draw_mesh(triangles, camera, frame, depth, sun, sky=None):
    """Depth-test colored world triangles, with optional reflective car glass."""
    for triangle, rgb in triangles:
        rect = camera.bounds(triangle.min(axis=0), triangle.max(axis=0))
        if rect is None:
            continue
        rays = camera.rays[rect]
        origin = triangle[0]
        a, b = triangle[1:] - origin
        normal = np.cross(a, b)
        denom = rays @ normal
        t = np.divide(
            (origin - camera.eye) @ normal,
            denom,
            out=np.zeros_like(denom),
            where=abs(denom) > 1e-12,
        )
        pixels = (t > 0.01) & (t < depth[rect])
        if not pixels.any():
            continue
        offset = camera.eye + t[pixels, None] * rays[pixels] - origin
        aa, bb, ab = a @ a, b @ b, a @ b
        scale = aa * bb - ab**2
        u = ((offset @ a) * bb - (offset @ b) * ab) / scale
        v = ((offset @ b) * aa - (offset @ a) * ab) / scale
        pixels[pixels] = (u >= 0) & (v >= 0) & (u + v <= 1)
        normal_length = np.linalg.norm(normal)
        daylight = 0.73 + 0.33 * max(0, (normal @ sun) / normal_length)
        shaded = np.array(rgb) * daylight
        if sky is not None and rgb == CABIN_GLASS:
            frame[rect][pixels] = cabin_reflection(
                rays[pixels], normal / normal_length, shaded, sky
            )
        else:
            frame[rect][pixels] = np.uint8(np.clip(shaded, 0, 255))
        depth[rect][pixels] = t[pixels]
