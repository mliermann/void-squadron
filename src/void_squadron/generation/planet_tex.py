"""Procedural 3D-projected terrestrial planet RGBA texture generator."""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TerrestrialPalette:
    deep_ocean: tuple[int, int, int]
    shallow_ocean: tuple[int, int, int]
    shore: tuple[int, int, int]
    lowland: tuple[int, int, int]
    highland: tuple[int, int, int]
    peak: tuple[int, int, int]
    ice: tuple[int, int, int]
    atmosphere: tuple[int, int, int]
    cloud: tuple[int, int, int]
    sea_level: float
    cloud_bias: float


TERRESTRIAL_PALETTES: dict[str, TerrestrialPalette] = {
    "terrestrial": TerrestrialPalette(
        deep_ocean=(14, 52, 128),
        shallow_ocean=(28, 126, 188),
        shore=(198, 184, 132),
        lowland=(44, 136, 72),
        highland=(96, 124, 64),
        peak=(158, 152, 144),
        ice=(238, 246, 255),
        atmosphere=(86, 194, 255),
        cloud=(248, 252, 255),
        sea_level=0.04,
        cloud_bias=0.14,
    ),
    "ocean_terra": TerrestrialPalette(
        deep_ocean=(10, 68, 134),
        shallow_ocean=(22, 168, 178),
        shore=(214, 202, 154),
        lowland=(36, 156, 108),
        highland=(74, 132, 92),
        peak=(176, 184, 188),
        ice=(232, 248, 255),
        atmosphere=(94, 224, 245),
        cloud=(244, 252, 255),
        sea_level=0.19,
        cloud_bias=0.10,
    ),
}


def _lerp_rgb(
    a: tuple[int, int, int], b: tuple[int, int, int], t: float
) -> tuple[float, float, float]:
    u = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
    return (
        a[0] + (b[0] - a[0]) * u,
        a[1] + (b[1] - a[1]) * u,
        a[2] + (b[2] - a[2]) * u,
    )


def _sphere_fbm(x: float, y: float, z: float, seed: int) -> float:
    """Deterministic multi-octave 3D trigonometric harmonic fBm mapped cleanly to [-1, 1]."""
    p = seed * 1.371
    n1 = math.sin(2.4 * x + 1.9 * y + 2.1 * z + p) * math.cos(
        1.7 * y - 2.3 * z + 1.4 * x - p * 0.7
    )
    n2 = math.sin(5.1 * x - 4.3 * y + 3.8 * z + p * 1.9) * math.cos(
        4.6 * z + 3.9 * x - 4.1 * y + p * 0.4
    )
    n3 = math.sin(9.7 * x + 8.9 * y - 9.2 * z - p * 2.3) * math.cos(
        8.4 * y + 9.5 * z - 7.8 * x + p * 1.1
    )
    n4 = math.sin(18.5 * x - 17.2 * y + 16.9 * z + p * 0.6)
    return n1 * 0.56 + n2 * 0.27 + n3 * 0.12 + n4 * 0.05


def generate_terrestrial_planet_rgba(
    variant: str = "terrestrial",
    variant_seed: int = 0,
    size: int = 96,
) -> bytes:
    """Generate a crisp spherical terrestrial globe RGBA buffer with oceans, land, poles, clouds, and limb glow."""
    pal = TERRESTRIAL_PALETTES.get(variant, TERRESTRIAL_PALETTES["terrestrial"])
    cx = (size - 1) * 0.5
    cy = (size - 1) * 0.5
    # Leave ~10% rim margin for the soft atmospheric Rayleigh halo
    radius = size * 0.435
    inv_radius = 1.0 / radius
    halo_outer = radius * 1.14

    # Upper-left directional solar vector (normalized)
    lx, ly, lz = -0.58, 0.52, 0.627
    l_len = math.sqrt(lx * lx + ly * ly + lz * lz)
    lx, ly, lz = lx / l_len, ly / l_len, lz / l_len

    # Halfway vector for subtle specular ocean glint
    hx, hy, hz = lx, ly, lz + 1.0
    h_len = math.sqrt(hx * hx + hy * hy + hz * hz)
    hx, hy, hz = hx / h_len, hy / h_len, hz / h_len

    # Spin longitude slightly per seed so continents differ cleanly
    lon_ang = variant_seed * 1.45 + (0.6 if variant == "ocean_terra" else 0.0)
    ca, sa = math.cos(lon_ang), math.sin(lon_ang)
    tilt_ang = 0.24 + (variant_seed % 3 - 1) * 0.12
    ct, st = math.cos(tilt_ang), math.sin(tilt_ang)

    buf = bytearray(size * size * 4)
    atmo = pal.atmosphere
    cloud_rgb = pal.cloud

    for py in range(size):
        # Note: PIL top row (py=0) corresponds to +Y on screen in Arcade after upload
        dy = cy - py
        row_off = py * size * 4
        for px in range(size):
            dx = px - cx
            r2 = dx * dx + dy * dy
            if r2 > halo_outer * halo_outer:
                continue

            r = math.sqrt(r2)
            idx = row_off + px * 4

            if r >= radius:
                # Outer atmospheric glow falling off smoothly outside the limb
                t_halo = 1.0 - (r - radius) / max(1e-4, halo_outer - radius)
                # Brighter on the sunlit side
                nx_o, ny_o = dx / max(1e-4, r), dy / max(1e-4, r)
                sun_rim = max(0.18, 0.5 + 0.5 * (nx_o * lx + ny_o * ly))
                alpha = int(min(255.0, (t_halo * t_halo) * 145.0 * sun_rim))
                if alpha > 0:
                    buf[idx] = atmo[0]
                    buf[idx + 1] = atmo[1]
                    buf[idx + 2] = atmo[2]
                    buf[idx + 3] = alpha
                continue

            nx = dx * inv_radius
            ny = dy * inv_radius
            nz = math.sqrt(max(0.0, 1.0 - nx * nx - ny * ny))

            # Rotate sphere normal into planet surface space
            rx = nx * ca + nz * sa
            rz0 = -nx * sa + nz * ca
            ry = ny * ct - rz0 * st
            rz = ny * st + rz0 * ct

            elev = _sphere_fbm(rx, ry, rz, variant_seed)
            detail = _sphere_fbm(rx * 2.1 + 3.1, ry * 2.1 - 1.7, rz * 2.1 + 0.9, variant_seed + 11)
            h_val = elev + detail * 0.24

            lat = abs(ry)
            ice_thresh = 0.80 - max(-0.1, elev * 0.14)
            is_ocean = False

            if lat > ice_thresh:
                base_r, base_g, base_b = float(pal.ice[0]), float(pal.ice[1]), float(pal.ice[2])
            elif h_val < pal.sea_level:
                is_ocean = True
                depth_u = (h_val - (pal.sea_level - 0.55)) / 0.55
                base_r, base_g, base_b = _lerp_rgb(pal.deep_ocean, pal.shallow_ocean, depth_u)
            else:
                land_h = h_val - pal.sea_level
                if land_h < 0.055:
                    base_r, base_g, base_b = _lerp_rgb(pal.shore, pal.lowland, land_h / 0.055)
                elif land_h < 0.26:
                    # Slight arid ochre blend in subtropics (lat 0.18..0.44)
                    arid = max(0.0, 1.0 - abs(lat - 0.30) / 0.22) * max(0.0, -detail)
                    fr, fg, fb = _lerp_rgb(pal.lowland, pal.highland, (land_h - 0.055) / 0.205)
                    base_r = fr + (186.0 - fr) * arid * 0.45
                    base_g = fg + (152.0 - fg) * arid * 0.45
                    base_b = fb + (94.0 - fb) * arid * 0.45
                elif land_h < 0.44:
                    base_r, base_g, base_b = _lerp_rgb(pal.highland, pal.peak, (land_h - 0.26) / 0.18)
                else:
                    base_r, base_g, base_b = _lerp_rgb(pal.peak, pal.ice, min(1.0, (land_h - 0.44) / 0.18))

            # Swirling cloud layer
            c_noise = _sphere_fbm(rx * 1.45 + 0.5 * ry, ry * 1.85, rz * 1.45 - 0.4 * rx, variant_seed + 29)
            cloud_cov = max(0.0, min(1.0, (c_noise - pal.cloud_bias) * 2.15))
            if cloud_cov > 0.0:
                ca_mix = cloud_cov * 0.78
                base_r = base_r + (cloud_rgb[0] - base_r) * ca_mix
                base_g = base_g + (cloud_rgb[1] - base_g) * ca_mix
                base_b = base_b + (cloud_rgb[2] - base_b) * ca_mix

            # Curved 3D sunlight + soft twilight terminator + deep night ambient
            ndotl = nx * lx + ny * ly + nz * lz
            lit = max(0.0, min(1.0, (ndotl + 0.14) / 1.14))
            diffuse = 0.08 + 0.94 * (lit ** 0.82)

            spec = 0.0
            if is_ocean and ndotl > 0.0:
                ndoth = max(0.0, nx * hx + ny * hy + nz * hz)
                spec = (ndoth ** 22.0) * 0.38 * (1.0 - cloud_cov * 0.75)

            # Atmospheric Fresnel rim brightening along the planet edge
            fresnel = (1.0 - nz) ** 2.6
            atmo_mix = fresnel * (0.28 + 0.52 * lit)

            out_r = base_r * diffuse + 255.0 * spec
            out_g = base_g * diffuse + 250.0 * spec
            out_b = base_b * diffuse + 240.0 * spec

            out_r = out_r + (atmo[0] - out_r) * atmo_mix
            out_g = out_g + (atmo[1] - out_g) * atmo_mix
            out_b = out_b + (atmo[2] - out_b) * atmo_mix

            # Anti-aliased outer limb edge blended into atmosphere alpha
            edge_px = radius - r
            alpha_f = 1.0 if edge_px >= 1.2 else max(0.0, edge_px / 1.2)
            # Blend rim pixel smoothly with atmospheric halo just outside radius
            alpha = int(min(255.0, max(0.0, alpha_f * 255.0 + (1.0 - alpha_f) * 145.0 * max(0.2, lit))))

            buf[idx] = max(0, min(255, int(out_r)))
            buf[idx + 1] = max(0, min(255, int(out_g)))
            buf[idx + 2] = max(0, min(255, int(out_b)))
            buf[idx + 3] = alpha

    return bytes(buf)
