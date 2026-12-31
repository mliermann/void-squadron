"""Pure-Python catalog, derived naming/roles, and persistent overrides for the asset viewer."""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

from void_squadron.persistence.store import default_data_dir
from void_squadron.rendering.sprite_manifest import (
    ENEMY_PROJECTILE_SPECS,
    ENEMY_SHIELD_SPECS,
    ENEMY_WEAPON_SPECS,
    PLAYER_PROJECTILE_SPECS,
    SpriteStripSpec,
)

VIEWER_MODES: tuple[str, ...] = ("projectiles", "enemy_shields", "enemy_weapons")

PROJECTILE_ROLES: tuple[str, ...] = (
    "bullet",
    "big_bullet",
    "bolt",
    "beam_ray",
    "rocket",
    "torpedo",
    "wave",
    "mine_bomb",
    "spinner",
)

FACTION_LABELS: dict[str, str] = {
    "player": "Player",
    "klaed": "Kla'ed",
    "nairan": "Nairan",
    "nautolan": "Nautolan",
}

ROLE_LABELS: dict[str, str] = {
    "bullet": "Bullet",
    "big_bullet": "Big Bullet",
    "bolt": "Bolt",
    "beam_ray": "Beam / Ray",
    "rocket": "Rocket",
    "torpedo": "Torpedo",
    "wave": "Wave",
    "mine_bomb": "Mine / Bomb",
    "spinner": "Spinner",
}


@dataclass(frozen=True, slots=True)
class RoleBehavior:
    """Preview gameplay motion and visual sizing derived from a projectile role."""

    speed: float
    draw_w: float
    draw_h: float
    fire_interval: float
    spin_deg_per_sec: float = 0.0
    show_blast_ring: bool = False
    blast_radius: float = 34.0
    piercing: bool = False


ROLE_BEHAVIORS: dict[str, RoleBehavior] = {
    "bullet": RoleBehavior(speed=255.0, draw_w=14.0, draw_h=18.0, fire_interval=0.45),
    "big_bullet": RoleBehavior(speed=210.0, draw_w=18.0, draw_h=24.0, fire_interval=0.65),
    "bolt": RoleBehavior(speed=280.0, draw_w=14.0, draw_h=14.0, fire_interval=0.42),
    "beam_ray": RoleBehavior(
        speed=440.0, draw_w=20.0, draw_h=38.0, fire_interval=0.72, piercing=True
    ),
    "rocket": RoleBehavior(speed=300.0, draw_w=20.0, draw_h=26.0, fire_interval=0.78),
    "torpedo": RoleBehavior(speed=185.0, draw_w=16.0, draw_h=28.0, fire_interval=0.92),
    "wave": RoleBehavior(speed=175.0, draw_w=42.0, draw_h=42.0, fire_interval=1.05),
    "mine_bomb": RoleBehavior(
        speed=48.0,
        draw_w=22.0,
        draw_h=22.0,
        fire_interval=1.85,
        spin_deg_per_sec=45.0,
        show_blast_ring=True,
        blast_radius=38.0,
    ),
    "spinner": RoleBehavior(
        speed=195.0,
        draw_w=14.0,
        draw_h=14.0,
        fire_interval=0.52,
        spin_deg_per_sec=260.0,
    ),
}


@dataclass(frozen=True, slots=True)
class ViewerItem:
    """Single inspectable asset entry in the live gameplay preview viewer."""

    key: str
    mode: str
    owner: str
    derived_name: str
    derived_role: str
    spec: SpriteStripSpec
    ship_class: str = "scout"


def derive_projectile_name(key: str) -> str:
    """Return a clean human-readable display name derived from a projectile key."""
    parts = key.split(":")
    if parts[0] == "player" and len(parts) == 2:
        pretty = parts[1].replace("_", " ").title()
        return f"Player {pretty}"
    if parts[0] == "enemy" and len(parts) == 3:
        faction = FACTION_LABELS.get(parts[1], parts[1].title())
        pretty = parts[2].replace("_", " ").title()
        return f"{faction} {pretty}"
    return key.replace("_", " ").replace(":", " ").title()


def derive_projectile_role(key: str) -> str:
    """Infer a gameplay projectile role from the sprite key/stem."""
    stem = key.split(":")[-1].lower()
    if "bomb" in stem or "mine" in stem:
        return "mine_bomb"
    if "spin" in stem:
        return "spinner"
    if "wave" in stem:
        return "wave"
    if "torpedo" in stem:
        return "torpedo"
    if "rocket" in stem:
        return "rocket"
    if "ray" in stem or "zapper" in stem or "beam" in stem:
        return "beam_ray"
    if "bolt" in stem:
        return "bolt"
    if "big_bullet" in stem or "big_space_gun" in stem:
        return "big_bullet"
    return "bullet"


def default_enemy_base_path(ship_class: str, faction: str) -> str:
    """Return assets-relative base hull path matching faction naming quirks."""
    if faction == "klaed":
        return f"sprites/klaed/kla_ed_base_pngs_kla_ed_-_{ship_class}_-_base.png"
    if faction == "nairan":
        return f"sprites/nairan/nairan_designs_-_base_pngs_nairan_-_{ship_class}_-_base.png"
    # Nautolan naming quirks: support instead of support_ship; torpedo_ship omits _-_base.
    if ship_class == "torpedo_ship":
        return "sprites/nautolan/nautolan_designs_-_base_pngs_nautolan_ship_-_torpedo_ship.png"
    cls_name = "support" if ship_class == "support_ship" else ship_class
    return (
        "sprites/nautolan/nautolan_designs_-_base_pngs_"
        f"nautolan_ship_-_{cls_name}_-_base.png"
    )


def build_viewer_catalog() -> dict[str, list[ViewerItem]]:
    """Build grouped lists of reverted projectile sprites and deferred Phase 6 sheets."""
    projectiles: list[ViewerItem] = []
    for proj_name, spec in PLAYER_PROJECTILE_SPECS.items():
        key = f"player:{proj_name}"
        projectiles.append(
            ViewerItem(
                key=key,
                mode="projectiles",
                owner="player",
                derived_name=derive_projectile_name(key),
                derived_role=derive_projectile_role(key),
                spec=spec,
            )
        )
    for (faction, proj_name), spec in sorted(ENEMY_PROJECTILE_SPECS.items()):
        key = f"enemy:{faction}:{proj_name}"
        projectiles.append(
            ViewerItem(
                key=key,
                mode="projectiles",
                owner=faction,
                derived_name=derive_projectile_name(key),
                derived_role=derive_projectile_role(key),
                spec=spec,
                ship_class="frigate" if "ray" in proj_name else "fighter",
            )
        )

    shields: list[ViewerItem] = []
    for (ship_class, faction), spec in sorted(ENEMY_SHIELD_SPECS.items()):
        key = f"shield:{faction}:{ship_class}"
        label_faction = FACTION_LABELS.get(faction, faction.title())
        label_cls = ship_class.replace("_", " ").title()
        shields.append(
            ViewerItem(
                key=key,
                mode="enemy_shields",
                owner=faction,
                derived_name=f"{label_faction} {label_cls} Shield",
                derived_role="shield_overlay",
                spec=spec,
                ship_class=ship_class,
            )
        )

    weapons: list[ViewerItem] = []
    for (ship_class, faction), spec in sorted(ENEMY_WEAPON_SPECS.items()):
        key = f"weapon:{faction}:{ship_class}"
        label_faction = FACTION_LABELS.get(faction, faction.title())
        label_cls = ship_class.replace("_", " ").title()
        weapons.append(
            ViewerItem(
                key=key,
                mode="enemy_weapons",
                owner=faction,
                derived_name=f"{label_faction} {label_cls} Weapons",
                derived_role="weapon_mount",
                spec=spec,
                ship_class=ship_class,
            )
        )

    return {
        "projectiles": projectiles,
        "enemy_shields": shields,
        "enemy_weapons": weapons,
    }


def default_overrides_path() -> Path:
    return default_data_dir() / "projectile_role_overrides.json"


class RoleOverrideStore:
    """Plain-file JSON store for user-selected projectile role overrides."""

    def __init__(self, path: Path | None = None) -> None:
        self.path: Path = path or default_overrides_path()
        self._overrides: dict[str, str] = {}
        self.load()

    def load(self) -> None:
        if not self.path.exists():
            self._overrides = {}
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            self._overrides = {}
            return
        if not isinstance(raw, dict):
            self._overrides = {}
            return
        entries = raw.get("overrides", raw)
        if not isinstance(entries, dict):
            self._overrides = {}
            return
        self._overrides = {
            str(k): str(v)
            for k, v in entries.items()
            if isinstance(v, str) and v in PROJECTILE_ROLES
        }

    def save(self) -> Path:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": 1,
            "overrides": dict(sorted(self._overrides.items())),
        }
        fd, tmp_name = tempfile.mkstemp(prefix=".vs_roles_", dir=str(self.path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fp:
                json.dump(payload, fp, indent=2, sort_keys=True)
                fp.write("\n")
                fp.flush()
                os.fsync(fp.fileno())
            os.replace(tmp_name, self.path)
        finally:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
        return self.path

    def effective_role(self, key: str, derived_role: str) -> str:
        return self._overrides.get(key, derived_role)

    def is_overridden(self, key: str) -> bool:
        return key in self._overrides

    def set_role(self, key: str, role: str, derived_role: str) -> None:
        if role not in PROJECTILE_ROLES:
            raise ValueError(f"Unknown projectile role: {role}")
        if role == derived_role:
            self._overrides.pop(key, None)
        else:
            self._overrides[key] = role

    def cycle_role(self, key: str, derived_role: str, step: int = 1) -> str:
        current = self.effective_role(key, derived_role)
        idx = PROJECTILE_ROLES.index(current) if current in PROJECTILE_ROLES else 0
        nxt = PROJECTILE_ROLES[(idx + step) % len(PROJECTILE_ROLES)]
        self.set_role(key, nxt, derived_role)
        return nxt

    def reset(self, key: str) -> None:
        self._overrides.pop(key, None)

    @property
    def overrides(self) -> dict[str, str]:
        return dict(self._overrides)
