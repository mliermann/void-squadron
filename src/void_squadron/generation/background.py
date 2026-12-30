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


PLANET_VARIANTS: tuple[str, ...] = (
    "earth",
    "terran_moon",
    "ringed_gas",
    "ice_giant",
    "lava_world",
    "desert_world",
)

NEBULA_PALETTES: tuple[str, ...] = (
    "#4c1d95",  # deep violet
    "#0e7490",  # cyan teal
    "#831843",  # dusty rose
    "#1e3a8a",  # cosmic indigo
    "#9a3412",  # warm amber dust
)


@dataclass(frozen=True, slots=True)
class StarPoint:
    x: float
    y: float
    size: float
    layer: int
    alpha: float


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
        self._cache: dict[int, BackgroundChunk] = {}

    def set_biome(self, biome: BiomeDef) -> None:
        self.biome = biome
        self.transition_progress = 0.0
        self._cache.clear()

    def update(self, dt: float, scroll_speed: float = 72.0) -> None:
        self.scroll_y += scroll_speed * dt
        if self.transition_progress < 1.0:
            self.transition_progress = min(1.0, self.transition_progress + dt / 6.0)
        # Keep cached chunks alive until they clear the bottom on the slowest parallax layer
        slow_scroll = self.scroll_y * NEBULA_SPEED_MULT
        min_chunk = math.floor((slow_scroll - 280.0) / CHUNK_HEIGHT) - 1
        for k in list(self._cache.keys()):
            if k < min_chunk:
                del self._cache[k]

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
                        alpha=min(0.55, 0.14 + layer * 0.08 + rng.uniform(0.0, 0.10)),
                    )
                )

        # Occasional soft star nebula behind stars and planets
        nebulae: list[NebulaPatch] = []
        if rng.random() < 0.36:
            primary_hex = self.biome.palette.get("nebula", rng.choice(NEBULA_PALETTES))
            secondary_hex = rng.choice(NEBULA_PALETTES)
            if rng.random() < 0.55:
                primary_hex = rng.choice(NEBULA_PALETTES)
            nebulae.append(
                NebulaPatch(
                    x=rng.uniform(55.0, LOGICAL_WIDTH - 55.0),
                    y=rng.uniform(60.0, CHUNK_HEIGHT - 60.0),
                    width=rng.uniform(160.0, 310.0),
                    height=rng.uniform(95.0, 210.0),
                    tilt=rng.uniform(-42.0, 42.0),
                    color_hex=primary_hex,
                    secondary_hex=secondary_hex,
                    alpha=rng.uniform(0.07, 0.15),
                    layer=0,
                )
            )

        props: list[BackgroundProp] = []
        if rng.random() < self.biome.asteroid_density:
            props.append(
                BackgroundProp(
                    kind="asteroid",
                    x=rng.uniform(40.0, LOGICAL_WIDTH - 40.0),
                    y=rng.uniform(40.0, CHUNK_HEIGHT - 40.0),
                    scale=rng.uniform(0.28, 0.62),
                    layer=2,
                    variant="asteroid",
                    rotation=rng.uniform(0.0, 360.0),
                    spin_speed=rng.uniform(-24.0, 24.0),
                )
            )

        # Diverse planet types of differing sizes across chunks
        if chunk_index % 3 == 1 and rng.random() < 0.68:
            variant = rng.choice(PLANET_VARIANTS)
            if variant == "terran_moon":
                p_scale = rng.uniform(0.45, 0.85)
            elif variant in ("ringed_gas", "ice_giant"):
                p_scale = rng.uniform(0.85, 1.75)
            else:
                p_scale = rng.uniform(0.55, 1.65)
            props.append(
                BackgroundProp(
                    kind="planet",
                    x=rng.uniform(65.0, LOGICAL_WIDTH - 65.0),
                    y=rng.uniform(85.0, CHUNK_HEIGHT - 85.0),
                    scale=p_scale,
                    layer=1,
                    variant=variant,
                    rotation=rng.uniform(-22.0, 22.0),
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
