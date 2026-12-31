"""Chunk-based deterministic parallax background generator."""

from __future__ import annotations

import math
from dataclasses import dataclass

from void_squadron.core.constants import LOGICAL_HEIGHT, LOGICAL_WIDTH
from void_squadron.core.loader import BiomeDef
from void_squadron.core.rng import SeededStreams

CHUNK_HEIGHT: float = 360.0
NEBULA_SPEED_MULT: float = 0.14
PLANET_SPEED_MULT: float = 0.20
ASTEROID_SPEED_MULT: float = 0.55


def star_speed_mult(layer: int) -> float:
    return 0.25 + layer * 0.35


PLAYER_SPRITE_WIDTH_PX: float = 48.0
PLANET_BASE_DIAMETER_PX: float = 96.0
MIN_PLANET_SCALE: float = 0.50  # 48 px diameter (1.0x player width, >= 2x legacy small)
MEDIAN_PLANET_SCALE: float = 0.75  # 72 px diameter (1.5x player ship width)
MAX_PLANET_SCALE: float = 1.50  # 144 px diameter (3.0x player ship width cap)

ASTEROID_VISIBLE_BASE_PX: float = 38.0  # measured rock width inside 96x96 base PNG
MIN_ASTEROID_SCALE: float = 0.52  # ~19.8 px visible rock
MAX_ASTEROID_SCALE: float = 1.26  # ~47.9 px visible rock (capped at small planet size)


def planet_diameter_px(prop_scale: float) -> float:
    """Return rendered planet disc diameter in logical pixels."""
    return PLANET_BASE_DIAMETER_PX * prop_scale


def asteroid_visible_diameter_px(prop_scale: float) -> float:
    """Return visible rock diameter of the base asteroid sprite in logical pixels."""
    return ASTEROID_VISIBLE_BASE_PX * prop_scale


PLANET_VARIANTS: tuple[str, ...] = (
    "terrestrial",
    "ocean_terra",
    "ringed_gas",
    "ice_giant",
    "lava_world",
    "desert_world",
)

DWARF_PLANET_VARIANTS: tuple[str, ...] = (
    "terrestrial",
    "ocean_terra",
    "lava_world",
    "desert_world",
)

NEBULA_PALETTES: tuple[str, ...] = (
    "#5b21b6",  # deep violet
    "#0891b2",  # cyan teal
    "#be185d",  # magenta rose
    "#2563eb",  # cosmic cobalt
    "#c2410c",  # solar amber dust
    "#059669",  # emerald ionized cloud
)

NEBULA_VARIANTS: tuple[str, ...] = (
    "emission_cloud",
    "planetary_ring",
    "pillar_rift",
    "bipolar_jet",
)

GALAXY_VARIANTS: tuple[str, ...] = (
    "spiral_galaxy",
    "barred_spiral",
    "elliptical_galaxy",
    "ring_galaxy",
)

GALAXY_PALETTES: tuple[tuple[str, str, str], ...] = (
    ("#38bdf8", "#818cf8", "#fef3c7"),  # blue-indigo arms, warm golden core
    ("#c084fc", "#f472b6", "#fffbeb"),  # violet-rose starburst, bright cream core
    ("#60a5fa", "#2dd4bf", "#fde68a"),  # cyan-sapphire spiral, amber core
    ("#fbbf24", "#fb7185", "#ffffff"),  # golden-crimson core halo
)

MOON_PALETTES: tuple[str, ...] = (
    "#cbd5e1",  # icy silicate
    "#d6b98c",  # dusty regolith
    "#94a3b8",  # slate cratered moon
    "#fca5a5",  # volcanic sulfur tint
    "#bae6fd",  # glacial ice moon
)


@dataclass(frozen=True, slots=True)
class StarPoint:
    x: float
    y: float
    size: float
    layer: int
    alpha: float


@dataclass(frozen=True, slots=True)
class MoonProp:
    distance_mult: float
    angle_deg: float
    orbit_speed: float
    scale: float
    color_hex: str


@dataclass(frozen=True, slots=True)
class BackgroundProp:
    kind: str  # "asteroid" | "planet" | "debris"
    x: float
    y: float
    scale: float
    layer: int
    variant: str = "earth"
    rotation: float = 0.0
    spin_speed: float = 0.0
    moons: tuple[MoonProp, ...] = ()
    cluster_id: int = 0


@dataclass(frozen=True, slots=True)
class NebulaPatch:
    x: float
    y: float
    width: float
    height: float
    tilt: float
    color_hex: str
    secondary_hex: str
    alpha: float
    layer: int = 0
    kind: str = "nebula"  # "nebula" | "galaxy"
    variant: str = "emission_cloud"
    core_hex: str = "#fef3c7"
    arms: int = 2


@dataclass(frozen=True, slots=True)
class BackgroundChunk:
    chunk_index: int
    stars: tuple[StarPoint, ...]
    props: tuple[BackgroundProp, ...]
    nebulae: tuple[NebulaPatch, ...] = ()


class BackgroundDirector:
    """Produces seamless deterministic parallax chunks scrolling downward."""

    def __init__(self, streams: SeededStreams, biome: BiomeDef) -> None:
        self._streams = streams
        self.biome = biome
        self.scroll_y: float = 0.0
        self.transition_progress: float = 1.0
        self.player_offset_x: float = 0.0
        self.warp_factor: float = 1.0
        self.current_scroll_speed: float = 72.0
        self._cache: dict[int, BackgroundChunk] = {}

    def set_biome(self, biome: BiomeDef) -> None:
        self.biome = biome
        self.transition_progress = 0.0
        self._cache.clear()

    def reset_for_stage(self, biome: BiomeDef, stage_index: int, master_seed: int) -> None:
        """Replace background streams and reset scroll origin for a freshly warped stage."""
        from void_squadron.core.rng import derive_stream_seed

        stage_seed = derive_stream_seed(master_seed, f"stage_bg:{stage_index}")
        self._streams = SeededStreams.from_seed(stage_seed)
        self.biome = biome
        self.scroll_y = 0.0
        self.player_offset_x = 0.0
        self.transition_progress = 1.0
        self.warp_factor = 1.0
        self.current_scroll_speed = 72.0
        self._cache.clear()

    def update(
        self,
        dt: float,
        scroll_speed: float = 72.0,
        player_x: float | None = None,
        warp_factor: float = 1.0,
    ) -> None:
        self.warp_factor = max(1.0, warp_factor)
        self.current_scroll_speed = scroll_speed * self.warp_factor
        self.scroll_y += self.current_scroll_speed * dt
        if player_x is not None:
            target_offset = player_x - LOGICAL_WIDTH * 0.5
            self.player_offset_x += (target_offset - self.player_offset_x) * min(1.0, dt * 10.0)
        if self.transition_progress < 1.0:
            self.transition_progress = min(1.0, self.transition_progress + dt / 6.0)
        # Keep cached chunks alive until they clear the bottom on the slowest parallax layer
        slow_scroll = self.scroll_y * NEBULA_SPEED_MULT
        min_chunk = math.floor((slow_scroll - 280.0) / CHUNK_HEIGHT) - 1
        for k in list(self._cache.keys()):
            if k < min_chunk:
                del self._cache[k]

    def parallax_x_for_layer(
        self, base_x: float, speed_mult: float, coupling: float = 0.08
    ) -> float:
        """Calculate horizontally shifted position based on player velocity/displacement."""
        return base_x - self.player_offset_x * speed_mult * coupling

    def chunks_for_layer(
        self,
        speed_mult: float,
        margin_bottom: float = 0.0,
        margin_top: float = 0.0,
    ) -> list[BackgroundChunk]:
        """Return all deterministic chunks intersecting the viewport for a given parallax speed."""
        layer_scroll = self.scroll_y * speed_mult
        first = math.floor((layer_scroll - margin_bottom) / CHUNK_HEIGHT)
        last = math.floor((layer_scroll + LOGICAL_HEIGHT + margin_top) / CHUNK_HEIGHT)
        return [self.get_chunk(idx) for idx in range(first, last + 1)]

    def visible_chunks(self) -> list[BackgroundChunk]:
        return self.chunks_for_layer(1.0, margin_bottom=0.0, margin_top=CHUNK_HEIGHT)

    def get_chunk(self, chunk_index: int) -> BackgroundChunk:
        if chunk_index in self._cache:
            return self._cache[chunk_index]
        rng = self._streams.chunk_rng(chunk_index)
        stars: list[StarPoint] = []
        for layer in range(max(3, self.biome.parallax_layers)):
            count = 4 + layer * 2
            for _ in range(count):
                stars.append(
                    StarPoint(
                        x=rng.uniform(0.0, LOGICAL_WIDTH),
                        y=rng.uniform(0.0, CHUNK_HEIGHT),
                        size=0.75 + (layer * 0.25) + rng.uniform(0.0, 0.35),
                        layer=layer,
                        alpha=min(0.62, 0.16 + layer * 0.09 + rng.uniform(0.0, 0.12)),
                    )
                )

        # Rich, visually distinct nebulae and deep-space galaxies
        nebulae: list[NebulaPatch] = []
        cosmic_roll = rng.random()
        if cosmic_roll < 0.62:
            if rng.random() < 0.56:
                variant = rng.choice(NEBULA_VARIANTS)
                primary_hex = (
                    self.biome.palette.get("nebula", rng.choice(NEBULA_PALETTES))
                    if rng.random() < 0.45
                    else rng.choice(NEBULA_PALETTES)
                )
                secondary_choices = [c for c in NEBULA_PALETTES if c != primary_hex]
                secondary_hex = rng.choice(secondary_choices)
                nebulae.append(
                    NebulaPatch(
                        x=rng.uniform(70.0, LOGICAL_WIDTH - 70.0),
                        y=rng.uniform(70.0, CHUNK_HEIGHT - 70.0),
                        width=rng.uniform(170.0, 310.0),
                        height=rng.uniform(120.0, 230.0),
                        tilt=rng.uniform(-55.0, 55.0),
                        color_hex=primary_hex,
                        secondary_hex=secondary_hex,
                        alpha=rng.uniform(0.24, 0.38),
                        layer=0,
                        kind="nebula",
                        variant=variant,
                        core_hex=self.biome.palette.get("accent", "#e0f2fe"),
                        arms=rng.choice((2, 3)),
                    )
                )
            else:
                g_variant = rng.choice(GALAXY_VARIANTS)
                g_col, g_sec, g_core = rng.choice(GALAXY_PALETTES)
                g_w = rng.uniform(115.0, 215.0)
                g_h = g_w * rng.uniform(0.45, 0.85)
                nebulae.append(
                    NebulaPatch(
                        x=rng.uniform(75.0, LOGICAL_WIDTH - 75.0),
                        y=rng.uniform(75.0, CHUNK_HEIGHT - 75.0),
                        width=g_w,
                        height=g_h,
                        tilt=rng.uniform(-65.0, 65.0),
                        color_hex=g_col,
                        secondary_hex=g_sec,
                        alpha=rng.uniform(0.36, 0.54),
                        layer=0,
                        kind="galaxy",
                        variant=g_variant,
                        core_hex=g_core,
                        arms=rng.choice((2, 3)),
                    )
                )

        # Asteroid clusters of 2-4 individually sized and rotated base rocks
        # Smallest rocks stay clearly readable (>= ~20 px) and largest match a small planet (~48 px)
        props: list[BackgroundProp] = []
        if rng.random() < self.biome.asteroid_density:
            cluster_count = rng.randint(2, 4)
            cx = rng.uniform(78.0, LOGICAL_WIDTH - 78.0)
            cy = rng.uniform(68.0, CHUNK_HEIGHT - 68.0)
            base_angle = rng.uniform(0.0, math.tau)
            placed: list[tuple[float, float, float]] = []
            for idx in range(cluster_count):
                if idx == 0:
                    a_scale = rng.uniform(0.84, MAX_ASTEROID_SCALE)
                else:
                    a_scale = rng.uniform(MIN_ASTEROID_SCALE, 1.04)
                radius_est = (ASTEROID_VISIBLE_BASE_PX * 0.5) * a_scale
                ang = base_angle + idx * (math.tau / cluster_count) + rng.uniform(-0.38, 0.38)
                dist = (
                    rng.uniform(8.0, 20.0)
                    if idx == 0
                    else rng.uniform(36.0, 76.0)
                )
                ax = max(28.0, min(LOGICAL_WIDTH - 28.0, cx + math.cos(ang) * dist))
                ay = max(24.0, min(CHUNK_HEIGHT - 24.0, cy + math.sin(ang) * dist))
                # Nudge apart if overlapping an already-placed cluster member
                for px_c, py_c, pr_c in placed:
                    min_sep = radius_est + pr_c + 10.0
                    dx_c, dy_c = ax - px_c, ay - py_c
                    d_c = math.hypot(dx_c, dy_c)
                    if d_c < min_sep:
                        push = min_sep - d_c
                        ux, uy = (dx_c / d_c, dy_c / d_c) if d_c > 1e-3 else (math.cos(ang), math.sin(ang))
                        ax = max(28.0, min(LOGICAL_WIDTH - 28.0, ax + ux * push))
                        ay = max(24.0, min(CHUNK_HEIGHT - 24.0, ay + uy * push))
                placed.append((ax, ay, radius_est))
                spin_dir = -1.0 if rng.random() < 0.5 else 1.0
                props.append(
                    BackgroundProp(
                        kind="asteroid",
                        x=round(ax, 2),
                        y=round(ay, 2),
                        scale=round(a_scale, 3),
                        layer=2,
                        variant="asteroid",
                        rotation=round(rng.uniform(0.0, 360.0), 2),
                        spin_speed=round(spin_dir * rng.uniform(6.0, 28.0), 2),
                        cluster_id=1,
                    )
                )

        # Procedural planets: min 48 px (1.0x ship), median 72 px (1.5x ship), max 144 px (3.0x ship)
        spawn_primary = chunk_index % 3 == 1 and rng.random() < 0.72
        spawn_small_distant = (chunk_index % 3 == 2) and rng.random() < 0.34
        if spawn_primary or spawn_small_distant:
            if spawn_small_distant:
                p_scale = rng.uniform(MIN_PLANET_SCALE, MEDIAN_PLANET_SCALE - 0.02)
            elif rng.random() < 0.28:
                p_scale = rng.uniform(MIN_PLANET_SCALE, MEDIAN_PLANET_SCALE)
            else:
                p_scale = rng.triangular(MEDIAN_PLANET_SCALE, MAX_PLANET_SCALE, 0.88)
            p_scale = max(MIN_PLANET_SCALE, min(MAX_PLANET_SCALE, p_scale))

            variant = (
                rng.choice(DWARF_PLANET_VARIANTS)
                if p_scale < 0.72
                else rng.choice(PLANET_VARIANTS)
            )
            variant_seed = rng.randint(0, 2)

            moons: list[MoonProp] = []
            if p_scale >= 0.56:
                moon_roll = rng.random()
                moon_count = 2 if moon_roll < 0.26 else (1 if moon_roll < 0.68 else 0)
                base_moon_angle = rng.uniform(0.0, 360.0)
                for m_idx in range(moon_count):
                    m_dist = (
                        rng.uniform(1.52, 2.05) if m_idx == 0 else rng.uniform(2.18, 2.85)
                    )
                    if variant == "ringed_gas":
                        m_dist = max(m_dist, 1.95 if m_idx == 0 else 2.55)
                    m_ang = (base_moon_angle + m_idx * rng.uniform(125.0, 225.0)) % 360.0
                    m_dir = 1.0 if (m_idx % 2 == 0) else -1.0
                    moons.append(
                        MoonProp(
                            distance_mult=round(m_dist, 3),
                            angle_deg=round(m_ang, 2),
                            orbit_speed=round(m_dir * rng.uniform(5.0, 14.0), 2),
                            scale=round(rng.uniform(0.19, 0.30), 3),
                            color_hex=rng.choice(MOON_PALETTES),
                        )
                    )

            props.append(
                BackgroundProp(
                    kind="planet",
                    x=rng.uniform(76.0, LOGICAL_WIDTH - 76.0),
                    y=rng.uniform(85.0, CHUNK_HEIGHT - 85.0),
                    scale=round(p_scale, 3),
                    layer=1,
                    variant=variant,
                    rotation=round(rng.uniform(-22.0, 22.0), 2),
                    moons=tuple(moons),
                    cluster_id=variant_seed,
                )
            )

        chunk = BackgroundChunk(
            chunk_index=chunk_index,
            stars=tuple(stars),
            props=tuple(props),
            nebulae=tuple(nebulae),
        )
        self._cache[chunk_index] = chunk
        return chunk
