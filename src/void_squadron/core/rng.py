"""Deterministic labelled RNG streams derived from a single master seed."""

from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass

STREAM_LABELS: tuple[str, ...] = ("encounters", "drops", "background", "audio")


def derive_stream_seed(master_seed: int, label: str, extra: int | str = "") -> int:
    """Hash master seed + label into a stable 64-bit unsigned integer."""
    payload = f"void-squadron:v1:{master_seed}:{label}:{extra}".encode()
    digest = hashlib.blake2b(payload, digest_size=8).digest()
    return int.from_bytes(digest, "big", signed=False)


@dataclass(slots=True)
class SeededStreams:
    """Independent deterministic RNG streams preventing cross-system interference."""

    master_seed: int
    encounters: random.Random
    drops: random.Random
    background: random.Random
    audio: random.Random

    @classmethod
    def from_seed(cls, master_seed: int) -> SeededStreams:
        return cls(
            master_seed=master_seed,
            encounters=random.Random(derive_stream_seed(master_seed, "encounters")),
            drops=random.Random(derive_stream_seed(master_seed, "drops")),
            background=random.Random(derive_stream_seed(master_seed, "background")),
            audio=random.Random(derive_stream_seed(master_seed, "audio")),
        )

    def chunk_rng(self, chunk_index: int) -> random.Random:
        """Return a reproducible RNG for a specific parallax background chunk."""
        return random.Random(derive_stream_seed(self.master_seed, "background", chunk_index))
