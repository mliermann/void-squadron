"""Dedicated background renderer decoupling celestial parallax rendering from applet window."""

from __future__ import annotations

import math
from typing import Callable

try:
    import arcade
except ImportError:  # pragma: no cover
    arcade = None

from void_squadron.core.constants import LOGICAL_HEIGHT, LOGICAL_WIDTH

COLOR_BG: tuple[int, int, int] = (7, 15, 33)
COLOR_LETTERBOX: tuple[int, int, int] = (3, 7, 18)
from void_squadron.core.state import GameSimulation
from void_squadron.generation.background import (
    ASTEROID_SPEED_MULT,
    CHUNK_HEIGHT,
    NEBULA_SPEED_MULT,
    PLANET_BASE_DIAMETER_PX,
    PLANET_SPEED_MULT,
    BackgroundProp,
    NebulaPatch,
    star_speed_mult,
)


def _hex_to_rgb(hex_str: str, default: tuple[int, int, int]) -> tuple[int, int, int]:
    clean = hex_str.lstrip("#")
    if len(clean) == 6:
        try:
            return int(clean[0:2], 16), int(clean[2:4], 16), int(clean[4:6], 16)
        except ValueError:
            pass
    return default


class BackgroundRenderer:
    """Renders chunked celestial background layers: nebulae, batched stars with warp streaking,

    dynamically lit planets with orbiting moons, and rotating asteroid clusters.
    """

    def __init__(
        self,
        ctx: arcade.ArcadeContext | None = None,
        textures: dict[str, arcade.Texture] | None = None,
    ) -> None:
        self.ctx = ctx
        self.textures = textures or {}

    def set_textures(self, textures: dict[str, arcade.Texture]) -> None:
        self.textures = textures

    def draw(
        self,
        sim: GameSimulation,
        scale: float,
        ox: float,
        oy: float,
        pw: float,
        ph: float,
        elapsed: float,
        to_screen: Callable[[float, float], tuple[float, float, float]],
    ) -> None:
        """Render all parallax background passes clipped within the letterboxed playfield."""
        if arcade is None:
            return

        biome = sim.schedule.biome
        bg_color = _hex_to_rgb(biome.palette.get("void", "#070f21"), COLOR_BG)
        star_rgb = _hex_to_rgb(biome.palette.get("stars", "#dbeafe"), (219, 234, 254))

        # Outer letterbox & biome-tinted scaled playfield background
        arcade.draw_lrbt_rectangle_filled(0, ox * 2.0 + pw, 0, oy * 2.0 + ph, COLOR_LETTERBOX)
        arcade.draw_lrbt_rectangle_filled(ox, ox + pw, oy, oy + ph, bg_color)

        scroll = sim.background.scroll_y
        warp_active = sim.background.warp_factor > 1.05
        scroll_speed = sim.background.current_scroll_speed

        # Clip background elements cleanly inside the playfield rectangle during resize/letterboxing
        prev_scissor = self.ctx.scissor if self.ctx else None
        if self.ctx:
            self.ctx.scissor = (int(ox), int(oy), max(1, int(pw)), max(1, int(ph)))

        try:
            # Pass 1: occasional deep-space nebulae & galaxies gliding with horizontal parallax
            neb_scroll = scroll * NEBULA_SPEED_MULT
            for chunk in sim.background.chunks_for_layer(
                NEBULA_SPEED_MULT, margin_bottom=240.0, margin_top=240.0
            ):
                chunk_origin = chunk.chunk_index * CHUNK_HEIGHT
                for neb in chunk.nebulae:
                    ny_log = chunk_origin + neb.y - neb_scroll
                    half_ext = max(neb.width, neb.height) * 0.65
                    if -half_ext <= ny_log <= LOGICAL_HEIGHT + half_ext:
                        nx_log = sim.background.parallax_x_for_layer(neb.x, NEBULA_SPEED_MULT)
                        nx_s, ny_s, _ = to_screen(nx_log, ny_log)
                        self._draw_nebula(neb, nx_s, ny_s, scale)

            # Pass 2: multi-speed stars with warp streaks or circular points
            star_layers = max(3, biome.parallax_layers)
            for layer_idx in range(star_layers):
                sm = star_speed_mult(layer_idx)
                layer_scroll = scroll * sm
                streak_len = 0.0
                if warp_active or scroll_speed > 110.0:
                    streak_len = min(52.0 * scale, (scroll_speed * sm * 0.11) * scale)

                for chunk in sim.background.chunks_for_layer(
                    sm, margin_bottom=32.0, margin_top=32.0
                ):
                    chunk_origin = chunk.chunk_index * CHUNK_HEIGHT
                    for star in chunk.stars:
                        if star.layer != layer_idx:
                            continue
                        sy_log = chunk_origin + star.y - layer_scroll
                        if -24.0 <= sy_log <= LOGICAL_HEIGHT + 24.0:
                            sx_log = sim.background.parallax_x_for_layer(star.x, sm)
                            sx_s, sy_s, _ = to_screen(sx_log, sy_log)
                            col = (star_rgb[0], star_rgb[1], star_rgb[2], int(star.alpha * 255))
                            if streak_len > 2.5:
                                # Elongated hyperjump warp star streak
                                line_w = max(1.0, star.size * scale * 0.85)
                                arcade.draw_line(sx_s, sy_s, sx_s, sy_s - streak_len, col, line_w)
                            else:
                                arcade.draw_circle_filled(
                                    sx_s, sy_s, max(1.0, star.size * scale * 0.95), col
                                )

            # Pass 3: planets with real-time axial rotation, orbiting moons, and limb illumination
            planet_scroll = scroll * PLANET_SPEED_MULT
            for chunk in sim.background.chunks_for_layer(
                PLANET_SPEED_MULT, margin_bottom=280.0, margin_top=280.0
            ):
                chunk_origin = chunk.chunk_index * CHUNK_HEIGHT
                for prop in chunk.props:
                    if prop.kind != "planet":
                        continue
                    py_log = chunk_origin + prop.y - planet_scroll
                    max_moon = max((m.distance_mult for m in prop.moons), default=1.0)
                    half_h = (PLANET_BASE_DIAMETER_PX * 0.5 * prop.scale) * max(1.6, max_moon + 0.35)
                    if -half_h <= py_log <= LOGICAL_HEIGHT + half_h:
                        px_log = sim.background.parallax_x_for_layer(prop.x, PLANET_SPEED_MULT)
                        px_s, py_s, _ = to_screen(px_log, py_log)
                        self._draw_planet(prop, px_s, py_s, scale, elapsed)

            # Pass 4: rotating asteroid clusters entering smoothly from above and exiting below
            asteroid_scroll = scroll * ASTEROID_SPEED_MULT
            atex = self.textures.get("prop:asteroid")
            if atex:
                for chunk in sim.background.chunks_for_layer(
                    ASTEROID_SPEED_MULT, margin_bottom=115.0, margin_top=115.0
                ):
                    chunk_origin = chunk.chunk_index * CHUNK_HEIGHT
                    for prop in chunk.props:
                        if prop.kind != "asteroid":
                            continue
                        py_log = chunk_origin + prop.y - asteroid_scroll
                        half_h = 96.0 * prop.scale * 0.65
                        if -half_h <= py_log <= LOGICAL_HEIGHT + half_h:
                            ax_log = sim.background.parallax_x_for_layer(prop.x, ASTEROID_SPEED_MULT)
                            px_s, py_s, _ = to_screen(ax_log, py_log)
                            size = 96.0 * prop.scale * scale
                            angle = (prop.rotation + prop.spin_speed * elapsed) % 360.0
                            arcade.draw_texture_rect(
                                atex,
                                arcade.XYWH(px_s, py_s, size, size),
                                angle=angle,
                                pixelated=True,
                            )
        finally:
            if self.ctx and prev_scissor is not None:
                self.ctx.scissor = prev_scissor

    def _draw_nebula(self, neb: NebulaPatch, sx: float, sy: float, scale: float) -> None:
        c1 = _hex_to_rgb(neb.color_hex, (76, 29, 149))
        c2 = _hex_to_rgb(neb.secondary_hex, (14, 116, 144))
        core = _hex_to_rgb(neb.core_hex, (254, 243, 199))
        w = neb.width * scale
        h = neb.height * scale
        a_base = max(18, min(145, int(neb.alpha * 255)))
        tilt_rad = math.radians(neb.tilt)
        ct, st = math.cos(tilt_rad), math.sin(tilt_rad)

        def to_rot(lx: float, ly: float) -> tuple[float, float]:
            return sx + lx * ct - ly * st, sy + lx * st + ly * ct

        if neb.kind == "galaxy":
            aspect = max(0.35, min(0.95, h / max(1.0, w)))
            rx = w * 0.48
            ry = rx * aspect

            if neb.variant == "elliptical_galaxy":
                for mult, a_fac, rgb in (
                    (1.15, 0.24, c2),
                    (0.86, 0.42, c1),
                    (0.58, 0.65, c1),
                    (0.34, 0.85, core),
                    (0.16, 1.0, (255, 252, 240)),
                ):
                    arcade.draw_ellipse_filled(
                        sx,
                        sy,
                        w * mult,
                        h * mult,
                        (rgb[0], rgb[1], rgb[2], max(12, min(205, int(a_base * a_fac)))),
                        tilt_angle=neb.tilt,
                    )
                return

            if neb.variant == "ring_galaxy":
                arcade.draw_ellipse_filled(
                    sx,
                    sy,
                    w * 0.92,
                    h * 0.92,
                    (c2[0], c2[1], c2[2], max(10, int(a_base * 0.22))),
                    tilt_angle=neb.tilt,
                )
                arcade.draw_ellipse_outline(
                    sx,
                    sy,
                    w * 0.84,
                    h * 0.84,
                    (c1[0], c1[1], c1[2], max(24, min(180, int(a_base * 0.88)))),
                    border_width=max(2.0, 5.5 * scale),
                    tilt_angle=neb.tilt,
                )
                arcade.draw_ellipse_outline(
                    sx,
                    sy,
                    w * 0.78,
                    h * 0.78,
                    (c2[0], c2[1], c2[2], max(18, min(155, int(a_base * 0.65)))),
                    border_width=max(1.0, 2.2 * scale),
                    tilt_angle=neb.tilt,
                )
                for idx in range(10):
                    ang = (idx / 10.0) * math.tau
                    kx, ky = to_rot(math.cos(ang) * rx * 0.88, math.sin(ang) * ry * 0.88)
                    arcade.draw_circle_filled(
                        kx,
                        ky,
                        max(1.2, (1.8 + (idx % 3) * 0.5) * scale),
                        (core[0], core[1], core[2], max(28, min(195, int(a_base * 0.9)))),
                    )
                cx_off, cy_off = to_rot(rx * 0.08, -ry * 0.05)
                arcade.draw_circle_filled(
                    cx_off, cy_off, max(3.5, rx * 0.16), (c2[0], c2[1], c2[2], int(a_base * 0.55))
                )
                arcade.draw_circle_filled(
                    cx_off,
                    cy_off,
                    max(2.2, rx * 0.09),
                    (core[0], core[1], core[2], min(220, int(a_base * 1.4))),
                )
                return

            # spiral_galaxy or barred_spiral
            arcade.draw_ellipse_filled(
                sx,
                sy,
                w * 1.06,
                h * 1.06,
                (c2[0], c2[1], c2[2], max(10, int(a_base * 0.20))),
                tilt_angle=neb.tilt,
            )
            if neb.variant == "barred_spiral":
                arcade.draw_ellipse_filled(
                    sx,
                    sy,
                    w * 0.44,
                    h * 0.16,
                    (core[0], core[1], core[2], max(24, min(175, int(a_base * 0.82)))),
                    tilt_angle=neb.tilt,
                )

            arm_count = max(2, min(3, neb.arms))
            steps = 11
            for arm_idx in range(arm_count):
                arm_base = arm_idx * (math.tau / arm_count)
                for step in range(1, steps + 1):
                    frac = step / steps
                    theta = arm_base + frac * 2.55
                    rad_x = (0.14 + 0.84 * frac) * rx
                    rad_y = (0.14 + 0.84 * frac) * ry
                    px_g, py_g = to_rot(math.cos(theta) * rad_x, math.sin(theta) * rad_y)
                    blob_r = max(1.8, (1.0 - frac * 0.62) * (w * 0.085))
                    arm_col = c1 if step % 2 == 0 else c2
                    blob_a = max(14, min(175, int(a_base * (1.05 - frac * 0.65))))
                    arcade.draw_circle_filled(
                        px_g, py_g, blob_r, (arm_col[0], arm_col[1], arm_col[2], blob_a)
                    )
                    if step in (3, 6, 9):
                        arcade.draw_circle_filled(
                            px_g,
                            py_g,
                            max(1.1, blob_r * 0.38),
                            (core[0], core[1], core[2], min(200, int(blob_a * 1.15))),
                        )

            # Luminous galactic core bulge
            arcade.draw_ellipse_filled(
                sx,
                sy,
                w * 0.28,
                h * 0.28,
                (c2[0], c2[1], c2[2], max(22, min(185, int(a_base * 0.85)))),
                tilt_angle=neb.tilt,
            )
            arcade.draw_ellipse_filled(
                sx,
                sy,
                w * 0.16,
                h * 0.16,
                (core[0], core[1], core[2], max(38, min(230, int(a_base * 1.45)))),
                tilt_angle=neb.tilt,
            )
            arcade.draw_circle_filled(
                sx, sy, max(1.8, w * 0.032), (255, 255, 255, min(240, int(a_base * 1.7)))
            )
            return

        # Visually distinct nebula silhouettes
        if neb.variant == "planetary_ring":
            arcade.draw_ellipse_filled(
                sx,
                sy,
                w * 0.92,
                h * 0.92,
                (c1[0], c1[1], c1[2], max(14, int(a_base * 0.30))),
                tilt_angle=neb.tilt,
            )
            arcade.draw_ellipse_outline(
                sx,
                sy,
                w * 0.72,
                h * 0.72,
                (c1[0], c1[1], c1[2], max(28, min(170, int(a_base * 0.85)))),
                border_width=max(4.0, 12.0 * scale),
                tilt_angle=neb.tilt,
            )
            arcade.draw_ellipse_outline(
                sx,
                sy,
                w * 0.56,
                h * 0.56,
                (c2[0], c2[1], c2[2], max(24, min(165, int(a_base * 0.78)))),
                border_width=max(2.5, 6.5 * scale),
                tilt_angle=neb.tilt,
            )
            arcade.draw_ellipse_outline(
                sx,
                sy,
                w * 0.64,
                h * 0.64,
                (core[0], core[1], core[2], max(16, min(130, int(a_base * 0.45)))),
                border_width=max(1.0, 2.0 * scale),
                tilt_angle=neb.tilt,
            )
            arcade.draw_circle_filled(
                sx, sy, max(1.6, 2.4 * scale), (248, 250, 252, min(230, int(a_base * 1.8)))
            )
            return

        if neb.variant == "bipolar_jet":
            for sign in (-1.0, 1.0):
                lx_c, ly_c = to_rot(sign * w * 0.22, 0.0)
                arcade.draw_ellipse_filled(
                    lx_c,
                    ly_c,
                    w * 0.56,
                    h * 0.76,
                    (c1[0], c1[1], c1[2], max(18, int(a_base * 0.55))),
                    tilt_angle=neb.tilt,
                )
                kx_c, ky_c = to_rot(sign * w * 0.28, 0.0)
                arcade.draw_ellipse_filled(
                    kx_c,
                    ky_c,
                    w * 0.34,
                    h * 0.46,
                    (c2[0], c2[1], c2[2], max(22, int(a_base * 0.68))),
                    tilt_angle=neb.tilt,
                )
            arcade.draw_ellipse_filled(
                sx,
                sy,
                w * 0.14,
                h * 0.48,
                (core[0], core[1], core[2], max(26, min(180, int(a_base * 0.9)))),
                tilt_angle=neb.tilt,
            )
            arcade.draw_circle_filled(
                sx, sy, max(1.8, 3.0 * scale), (255, 255, 255, min(225, int(a_base * 1.6)))
            )
            return

        if neb.variant == "pillar_rift":
            arcade.draw_ellipse_filled(
                sx,
                sy,
                w,
                h * 0.88,
                (c1[0], c1[1], c1[2], max(18, int(a_base * 0.46))),
                tilt_angle=neb.tilt,
            )
            for idx, (ox_f, oy_f, pw_f, ph_f) in enumerate(
                (
                    (-0.18, -0.06, 0.24, 0.64),
                    (0.04, 0.04, 0.20, 0.54),
                    (0.24, -0.08, 0.16, 0.44),
                )
            ):
                px_r, py_r = to_rot(ox_f * w, oy_f * h)
                arcade.draw_ellipse_filled(
                    px_r,
                    py_r,
                    w * pw_f,
                    h * ph_f,
                    (c2[0], c2[1], c2[2], max(22, int(a_base * 0.62))),
                    tilt_angle=neb.tilt + 12.0,
                )
                rx_tip, ry_tip = to_rot(ox_f * w + w * 0.03, (oy_f + ph_f * 0.42) * h)
                arcade.draw_circle_filled(
                    rx_tip,
                    ry_tip,
                    max(1.5, (2.2 + (idx == 0)) * scale),
                    (core[0], core[1], core[2], min(210, int(a_base * 1.3))),
                )
            return

        # emission_cloud (bright textured multi-lobe nebula + embedded star nursery)
        arcade.draw_ellipse_filled(
            sx,
            sy,
            w,
            h,
            (c1[0], c1[1], c1[2], max(16, int(a_base * 0.42))),
            tilt_angle=neb.tilt,
        )
        arcade.draw_ellipse_filled(
            sx + w * 0.14,
            sy - h * 0.10,
            w * 0.72,
            h * 0.68,
            (c2[0], c2[1], c2[2], max(20, int(a_base * 0.62))),
            tilt_angle=neb.tilt - 18.0,
        )
        arcade.draw_ellipse_filled(
            sx - w * 0.12,
            sy + h * 0.09,
            w * 0.48,
            h * 0.42,
            (c1[0], c1[1], c1[2], max(24, int(a_base * 0.78))),
            tilt_angle=neb.tilt + 14.0,
        )
        arcade.draw_ellipse_filled(
            sx,
            sy,
            w * 0.28,
            h * 0.22,
            (core[0], core[1], core[2], max(18, int(a_base * 0.45))),
            tilt_angle=neb.tilt,
        )
        for sx_f, sy_f in ((-0.08, 0.04), (0.06, -0.05), (0.0, 0.02)):
            nx_k, ny_k = to_rot(sx_f * w, sy_f * h)
            arcade.draw_circle_filled(
                nx_k, ny_k, max(1.3, 1.9 * scale), (255, 255, 255, min(215, int(a_base * 1.35)))
            )

    def _draw_moon(
        self,
        mx: float,
        my: float,
        moon_radius: float,
        color_hex: str,
        index: int,
    ) -> None:
        mc = _hex_to_rgb(color_hex, (203, 213, 225))
        arcade.draw_circle_filled(mx, my, moon_radius * 1.18, (mc[0], mc[1], mc[2], 38))
        arcade.draw_circle_filled(mx, my, moon_radius, mc)
        if moon_radius >= 3.5:
            crater_col = (max(0, mc[0] - 42), max(0, mc[1] - 42), max(0, mc[2] - 42), 130)
            cx_s = -0.25 if index % 2 == 0 else 0.22
            arcade.draw_circle_filled(
                mx + moon_radius * cx_s,
                my + moon_radius * 0.22,
                max(1.0, moon_radius * 0.22),
                crater_col,
            )
            arcade.draw_circle_filled(
                mx - moon_radius * 0.14,
                my - moon_radius * 0.26,
                max(1.0, moon_radius * 0.15),
                crater_col,
            )
        # Night-side crescent shadow
        arcade.draw_circle_filled(
            mx + moon_radius * 0.26,
            my - moon_radius * 0.16,
            moon_radius * 0.72,
            (10, 16, 32, 110),
        )

    def _draw_planet(
        self, prop: BackgroundProp, sx: float, sy: float, scale: float, elapsed: float
    ) -> None:
        size = PLANET_BASE_DIAMETER_PX * prop.scale * scale
        radius = size * 0.5
        variant = prop.variant
        axial_rotation = (prop.rotation + elapsed * 1.5) % 360.0
        orbit_tilt = math.radians(prop.rotation - 14.0)
        oct_c, oct_s = math.cos(orbit_tilt), math.sin(orbit_tilt)

        moon_positions: list[tuple[float, float, float, float, str, int]] = []
        for idx, moon in enumerate(prop.moons):
            ang = math.radians((moon.angle_deg + moon.orbit_speed * elapsed) % 360.0)
            orbit_rx = radius * moon.distance_mult
            orbit_ry = orbit_rx * 0.38
            lx = math.cos(ang) * orbit_rx
            ly = math.sin(ang) * orbit_ry
            mx = sx + lx * oct_c - ly * oct_s
            my = sy + lx * oct_s + ly * oct_c
            m_rad = max(5.5 * scale, min(20.0 * scale, radius * moon.scale))
            depth = math.sin(ang)  # > 0 means behind the planet disc
            moon_positions.append((mx, my, m_rad, depth, moon.color_hex, idx))
            arcade.draw_ellipse_outline(
                sx,
                sy,
                orbit_rx * 2.0,
                orbit_ry * 2.0,
                (148, 163, 184, 34),
                border_width=max(0.8, 0.9 * scale),
                tilt_angle=prop.rotation - 14.0,
            )

        # Back moons (behind planet disc)
        for mx, my, m_rad, depth, m_hex, idx in moon_positions:
            if depth > 0.0:
                self._draw_moon(mx, my, m_rad, m_hex, idx)

        drew_sprite = False
        if variant in ("terrestrial", "ocean_terra", "earth"):
            tex_var = "ocean_terra" if variant == "ocean_terra" else "terrestrial"
            tex_seed = prop.cluster_id % 3
            ptex = self.textures.get(f"prop:planet:{tex_var}:{tex_seed}") or self.textures.get(
                f"prop:planet:{tex_var}:0"
            )
            if ptex:
                # Globe disc occupies 0.87 of the procedural 96x96 canvas (leaving 13% for limb glow)
                tex_draw_sz = size / 0.87
                arcade.draw_texture_rect(
                    ptex,
                    arcade.XYWH(sx, sy, tex_draw_sz, tex_draw_sz),
                    angle=axial_rotation,
                    pixelated=False,
                )
                drew_sprite = True

        if not drew_sprite and variant in ("terrestrial", "ocean_terra", "earth"):
            # Procedural vector fallback for terrestrial planets with dynamic axial spin & terminator shading
            ocean_col = (18, 108, 164) if variant == "ocean_terra" else (22, 88, 164)
            land_col = (44, 152, 98) if variant == "ocean_terra" else (52, 138, 72)
            arcade.draw_circle_filled(sx, sy, radius * 1.09, (86, 194, 255, 42))
            arcade.draw_circle_filled(sx, sy, radius, ocean_col)
            arcade.draw_ellipse_filled(
                sx - radius * 0.16,
                sy + radius * 0.12,
                radius * 0.78,
                radius * 0.56,
                land_col,
                tilt_angle=axial_rotation + 18.0,
            )
            arcade.draw_ellipse_filled(
                sx + radius * 0.20,
                sy - radius * 0.18,
                radius * 0.54,
                radius * 0.36,
                (96, 128, 68),
                tilt_angle=axial_rotation - 14.0,
            )
            arcade.draw_ellipse_filled(
                sx,
                sy + radius * 0.72,
                radius * 0.74,
                radius * 0.24,
                (238, 246, 255, 210),
                tilt_angle=axial_rotation,
            )
            arcade.draw_ellipse_filled(
                sx - radius * 0.08,
                sy + radius * 0.24,
                radius * 1.35,
                radius * 0.22,
                (248, 252, 255, 115),
                tilt_angle=axial_rotation + 12.0,
            )
            # Dynamic night-side crescent shadow
            arcade.draw_circle_filled(
                sx + radius * 0.28, sy - radius * 0.16, radius * 0.78, (8, 16, 36, 115)
            )
        elif not drew_sprite and variant == "ringed_gas":
            # Back ring arc, warm gas giant body with bands, and front ring rim
            arcade.draw_ellipse_outline(
                sx,
                sy,
                radius * 3.1,
                radius * 0.85,
                (217, 179, 130, 145),
                border_width=max(2.0, 4.5 * prop.scale * scale),
                tilt_angle=prop.rotation - 16.0,
            )
            arcade.draw_circle_filled(sx, sy, radius, (194, 142, 86))
            arcade.draw_ellipse_filled(
                sx,
                sy + radius * 0.20,
                radius * 1.88,
                radius * 0.45,
                (234, 198, 140, 135),
                tilt_angle=axial_rotation - 10.0,
            )
            arcade.draw_ellipse_filled(
                sx,
                sy - radius * 0.24,
                radius * 1.80,
                radius * 0.40,
                (148, 92, 54, 155),
                tilt_angle=axial_rotation - 10.0,
            )
            arcade.draw_circle_filled(
                sx + radius * 0.26, sy - radius * 0.14, radius * 0.78, (15, 23, 42, 95)
            )
            arcade.draw_ellipse_outline(
                sx,
                sy,
                radius * 2.55,
                radius * 0.68,
                (250, 232, 198, 110),
                border_width=max(1.0, 2.0 * prop.scale * scale),
                tilt_angle=prop.rotation - 16.0,
            )
        elif not drew_sprite and variant == "ice_giant":
            arcade.draw_circle_filled(sx, sy, radius * 1.08, (56, 189, 248, 42))
            arcade.draw_circle_filled(sx, sy, radius, (56, 139, 198))
            arcade.draw_ellipse_filled(
                sx,
                sy + radius * 0.28,
                radius * 1.78,
                radius * 0.34,
                (186, 230, 253, 130),
                tilt_angle=axial_rotation,
            )
            arcade.draw_ellipse_filled(
                sx,
                sy - radius * 0.20,
                radius * 1.82,
                radius * 0.30,
                (14, 116, 144, 140),
                tilt_angle=axial_rotation,
            )
            arcade.draw_circle_filled(
                sx + radius * 0.28, sy - radius * 0.15, radius * 0.78, (7, 15, 33, 105)
            )
        elif not drew_sprite and variant == "lava_world":
            arcade.draw_circle_filled(sx, sy, radius * 1.08, (244, 63, 94, 46))
            arcade.draw_circle_filled(sx, sy, radius, (68, 28, 36))
            arcade.draw_ellipse_filled(
                sx - radius * 0.18,
                sy + radius * 0.18,
                radius * 1.15,
                radius * 0.22,
                (249, 115, 22, 175),
                tilt_angle=axial_rotation + 24.0,
            )
            arcade.draw_ellipse_filled(
                sx + radius * 0.16,
                sy - radius * 0.22,
                radius * 0.92,
                radius * 0.18,
                (244, 63, 94, 160),
                tilt_angle=axial_rotation - 18.0,
            )
            arcade.draw_circle_filled(
                sx + radius * 0.22, sy - radius * 0.12, radius * 0.72, (15, 10, 18, 95)
            )
        elif not drew_sprite:  # desert_world
            arcade.draw_circle_filled(sx, sy, radius * 1.06, (217, 119, 6, 36))
            arcade.draw_circle_filled(sx, sy, radius, (180, 115, 68))
            arcade.draw_ellipse_filled(
                sx,
                sy + radius * 0.14,
                radius * 1.72,
                radius * 0.36,
                (217, 154, 96, 120),
                tilt_angle=axial_rotation + 8.0,
            )
            arcade.draw_circle_filled(
                sx - radius * 0.22, sy - radius * 0.18, radius * 0.24, (132, 76, 44, 140)
            )
            arcade.draw_circle_filled(
                sx + radius * 0.26, sy - radius * 0.16, radius * 0.76, (28, 18, 12, 95)
            )

        # Front moons (in front of planet disc)
        for mx, my, m_rad, depth, m_hex, idx in moon_positions:
            if depth <= 0.0:
                self._draw_moon(mx, my, m_rad, m_hex, idx)
