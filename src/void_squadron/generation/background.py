"""Chunk-based deterministic parallax background generator."""

from __future__ import annotations

from dataclasses import dataclass

from void_squadron.core.constants import LOGICAL_HEIGHT, LOGICAL_WIDTH
from void_squadron.core.loader import BiomeDef
from void_squadron.core.rng import SeededStreams

CHUNK_HEIGHT: float = 360.0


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


@dataclass(frozen=True, slots=True)
class BackgroundChunk:
    chunk_index: int
    stars: tuple[StarPoint, ...]
    props: tuple[BackgroundProp, ...]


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
        min_chunk = int(self.scroll_y // CHUNK_HEIGHT) - 1
        for k in list(self._cache.keys()):
            if k < min_chunk:
                del self._cache[k]

    def visible_chunks(self) -> list[BackgroundChunk]:
        first = int(self.scroll_y // CHUNK_HEIGHT)
        last = int((self.scroll_y + LOGICAL_HEIGHT) // CHUNK_HEIGHT) + 1
        return [self.get_chunk(idx) for idx in range(first, last + 1)]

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
        props: list[BackgroundProp] = []
        if rng.random() < self.biome.asteroid_density:
            props.append(
                BackgroundProp(
                    kind="asteroid",
                    x=rng.uniform(40.0, LOGICAL_WIDTH - 40.0),
                    y=rng.uniform(40.0, CHUNK_HEIGHT - 40.0),
                    scale=rng.uniform(0.35, 0.72),
                    layer=2,
                )
            )
        if chunk_index % 4 == 1 and rng.random() < 0.55:
            props.append(
                BackgroundProp(
                    kind="planet",
                    x=rng.uniform(70.0, LOGICAL_WIDTH - 70.0),
                    y=rng.uniform(90.0, CHUNK_HEIGHT - 90.0),
                    scale=rng.uniform(1.0, 1.8),
                    layer=1,
                )
            )
        chunk = BackgroundChunk(chunk_index=chunk_index, stars=tuple(stars), props=tuple(props))
        self._cache[chunk_index] = chunk
        return chunk
