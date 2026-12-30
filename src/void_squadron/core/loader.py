"""Validated JSON content loader producing typed dataclasses."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from void_squadron.core.constants import MIN_TELEGRAPH_SECONDS

CONTENT_DIR = Path(__file__).resolve().parent.parent / "content"


@dataclass(frozen=True, slots=True)
class PickupDef:
    id: str
    kind: str
    label: str
    symbol: str
    color: str
    rarity_weight: int
    max_tier: int
    duration_seconds: float
    mutually_exclusive_group: str | None
    stacking: str
    sprite: str
    description: str


@dataclass(frozen=True, slots=True)
class EnemyDef:
    id: str
    name: str
    hp: int
    speed: float
    score: int
    radius: float
    threat_cost: int
    fire_pattern: str
    fire_cooldown: float
    movement: str
    faction_sprites: dict[str, str]
    telegraph_seconds: float = 0.0
    aura_radius: float = 0.0
    phases: int = 1
    components: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class FormationSlot:
    x_offset: float
    y_offset: float
    delay: float


@dataclass(frozen=True, slots=True)
class FormationDef:
    id: str
    name: str
    min_lead_seconds: float
    min_dodge_corridor_px: float
    slots: tuple[FormationSlot, ...]


@dataclass(frozen=True, slots=True)
class BiomeDef:
    id: str
    name: str
    palette: dict[str, str]
    parallax_layers: int
    asteroid_density: float
    bpm: int
    scale: str
    faction_weights: dict[str, float]
    transition_style: str
    background_sprite: str


@dataclass(frozen=True, slots=True)
class ContentBundle:
    pickups: dict[str, PickupDef]
    enemies: dict[str, EnemyDef]
    formations: dict[str, FormationDef]
    biomes: tuple[BiomeDef, ...]
    content_hash: str


class ContentValidationError(ValueError):
    """Raised when declarative JSON content fails structural or fairness checks."""


def _load_json(path: Path) -> dict[str, object]:
    raw = path.read_text(encoding="utf-8")
    parsed = json.loads(raw)
    if not isinstance(parsed, dict):
        raise ContentValidationError(f"{path.name}: root must be an object")
    return parsed


def load_content(content_dir: Path = CONTENT_DIR) -> ContentBundle:
    """Load, validate, and hash all gameplay JSON content definitions."""
    hasher = hashlib.sha256()
    for name in ("weapons.json", "enemies.json", "formations.json", "biomes.json"):
        file_path = content_dir / name
        if not file_path.exists():
            raise ContentValidationError(f"Missing required content file: {file_path}")
        hasher.update(file_path.read_bytes())

    weapons_raw = _load_json(content_dir / "weapons.json")
    pickups: dict[str, PickupDef] = {}
    for row in weapons_raw.get("items", []):  # type: ignore[union-attr]
        pid = str(row["id"])
        if pid in pickups:
            raise ContentValidationError(f"Duplicate pickup id: {pid}")
        weight = int(row["rarityWeight"])
        max_tier = int(row["maxTier"])
        if weight < 0 or max_tier < 1:
            raise ContentValidationError(f"Invalid rarity/tier for pickup {pid}")
        pickups[pid] = PickupDef(
            id=pid,
            kind=str(row["kind"]),
            label=str(row["label"]),
            symbol=str(row["symbol"]),
            color=str(row["color"]),
            rarity_weight=weight,
            max_tier=max_tier,
            duration_seconds=float(row["durationSeconds"]),
            mutually_exclusive_group=(
                str(row["mutuallyExclusiveGroup"]) if row["mutuallyExclusiveGroup"] else None
            ),
            stacking=str(row["stacking"]),
            sprite=str(row["sprite"]),
            description=str(row["description"]),
        )

    enemies_raw = _load_json(content_dir / "enemies.json")
    enemies: dict[str, EnemyDef] = {}
    for row in enemies_raw.get("archetypes", []):  # type: ignore[union-attr]
        eid = str(row["id"])
        hp = int(row["hp"])
        if hp <= 0:
            raise ContentValidationError(f"Enemy {eid} must have positive HP")
        telegraph = float(row.get("telegraphSeconds", 0.0))
        if telegraph > 0.0 and telegraph < MIN_TELEGRAPH_SECONDS:
            raise ContentValidationError(
                f"Enemy {eid} telegraph {telegraph}s < {MIN_TELEGRAPH_SECONDS}s minimum"
            )
        enemies[eid] = EnemyDef(
            id=eid,
            name=str(row["name"]),
            hp=hp,
            speed=float(row["speed"]),
            score=int(row["score"]),
            radius=float(row["radius"]),
            threat_cost=int(row["threatCost"]),
            fire_pattern=str(row["firePattern"]),
            fire_cooldown=float(row["fireCooldown"]),
            movement=str(row["movement"]),
            faction_sprites={str(k): str(v) for k, v in row["factionSprites"].items()},
            telegraph_seconds=telegraph,
            aura_radius=float(row.get("auraRadius", 0.0)),
            phases=int(row.get("phases", 1)),
            components=tuple(str(c) for c in row.get("components", ())),
        )

    formations_raw = _load_json(content_dir / "formations.json")
    formations: dict[str, FormationDef] = {}
    for row in formations_raw.get("formations", []):  # type: ignore[union-attr]
        fid = str(row["id"])
        min_lead = float(row["minLeadSeconds"])
        corridor = float(row["minDodgeCorridorPx"])
        if min_lead < MIN_TELEGRAPH_SECONDS or corridor < 48.0:
            raise ContentValidationError(
                f"Formation {fid} violates safety bounds (lead={min_lead}, corridor={corridor})"
            )
        slots = tuple(
            FormationSlot(
                x_offset=float(s["xOffset"]),
                y_offset=float(s["yOffset"]),
                delay=float(s["delay"]),
            )
            for s in row["slots"]
        )
        if not slots:
            raise ContentValidationError(f"Formation {fid} has no slots")
        formations[fid] = FormationDef(
            id=fid,
            name=str(row["name"]),
            min_lead_seconds=min_lead,
            min_dodge_corridor_px=corridor,
            slots=slots,
        )

    biomes_raw = _load_json(content_dir / "biomes.json")
    biomes: list[BiomeDef] = []
    for row in biomes_raw.get("biomes", []):  # type: ignore[union-attr]
        bpm = int(row["bpm"])
        if not (100 <= bpm <= 145):
            raise ContentValidationError(f"Biome {row['id']} BPM {bpm} outside 100..145")
        biomes.append(
            BiomeDef(
                id=str(row["id"]),
                name=str(row["name"]),
                palette={str(k): str(v) for k, v in row["palette"].items()},
                parallax_layers=int(row["parallaxLayers"]),
                asteroid_density=float(row["asteroidDensity"]),
                bpm=bpm,
                scale=str(row["scale"]),
                faction_weights={str(k): float(v) for k, v in row["factionWeights"].items()},
                transition_style=str(row["transitionStyle"]),
                background_sprite=str(row["backgroundSprite"]),
            )
        )
    if len(biomes) < 2:
        raise ContentValidationError("At least two biomes are required for transitions")

    return ContentBundle(
        pickups=pickups,
        enemies=enemies,
        formations=formations,
        biomes=tuple(biomes),
        content_hash=hasher.hexdigest()[:16],
    )
