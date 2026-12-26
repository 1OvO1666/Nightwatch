from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from .data import (
    HEX_COUNT,
    HEX_INDEX,
    HEX_RNG_SEED,
    TURRET_CAP,
    UPGRADE_COUNT,
    UPGRADE_INDEX,
    EnemyKind,
    HexKind,
    UpgradeKind,
    WAVE_COUNT,
    WeaponKind,
)
from .geometry import Vec2


class Phase(Enum):
    TITLE = "title"
    PLAYING = "playing"
    PAUSED = "paused"
    INTERMISSION = "intermission"
    VICTORY = "victory"
    DEFEAT = "defeat"


class Role(Enum):
    GUARD = "guard"
    ENGINEER = "engineer"


class RepairTargetKind(Enum):
    GENERATOR = "generator"
    TURRET = "turret"


class PlacementFailure(Enum):
    AT_CAP = "at_cap"
    ILLEGAL_POSITION = "illegal_position"


class CatalogueFailure(Enum):
    """Why the highlighted upgrade could not be bought."""

    NOT_INTERMISSION = "not_intermission"
    WRONG_ROLE = "wrong_role"
    MAX_LEVEL = "max_level"
    PREREQUISITE = "prerequisite"
    INSUFFICIENT_SCRAP = "insufficient_scrap"


@dataclass(frozen=True, slots=True)
class CatalogueFeedback:
    """A recent rejected purchase, kept visible for a while."""

    failure: CatalogueFailure
    remaining_ticks: int


@dataclass(frozen=True, slots=True)
class RepairChannelSnapshot:
    """The facility the engineer is currently channel-repairing."""

    kind: RepairTargetKind
    turret_id: int | None = None
    ticks: int = 0


@dataclass(frozen=True, slots=True)
class PlacementFeedback:
    """A recent rejected turret placement, kept visible for a while."""

    failure: PlacementFailure
    remaining_ticks: int


@dataclass(frozen=True, slots=True)
class SlashEffectSnapshot:
    """A guard swing that stays visible for a few fixed ticks."""

    position: Vec2
    facing: Vec2
    remaining_ticks: int
    weapon: WeaponKind = WeaponKind.SWORD
    reach: float | None = None


@dataclass(frozen=True, slots=True)
class TurretShotSnapshot:
    """A turret shot's fading tracer, from the muzzle to where it hit."""

    turret_id: int
    position: Vec2
    target_position: Vec2
    remaining_ticks: int


class EffectKind(Enum):
    HIT = "hit"
    DEATH = "death"
    BLAST = "blast"
    BLOCK = "block"
    REVIVE = "revive"
    ULTIMATE_GUARD = "ultimate_guard"
    ULTIMATE_ENGINEER = "ultimate_engineer"
    BOSS_SLAM = "boss_slam"
    CRIT = "crit"
    LIGHTNING = "lightning"


@dataclass(frozen=True, slots=True)
class EffectSnapshot:
    """A short-lived combat flourish drawn on top of the field."""

    kind: EffectKind
    position: Vec2
    radius: float
    remaining_ticks: int
    max_ticks: int


@dataclass(frozen=True, slots=True)
class PlayerSnapshot:
    role: Role
    position: Vec2
    facing: Vec2
    radius: float
    health: int
    max_health: int
    attack_cooldown_ticks: int = 0
    ready: bool = False
    shield_active: bool = False
    shield_remaining_ticks: int = 0
    shield_cooldown_ticks: int = 0
    downed: bool = False
    downed_remaining_ticks: int = 0
    revive_progress_ticks: int = 0
    invulnerable_ticks: int = 0
    repair_channel: RepairChannelSnapshot | None = None
    weapon: WeaponKind = WeaponKind.SWORD
    ultimate_cooldown_ticks: int = 0


class EnemyMode(Enum):
    APPROACH = "approach"
    FUSING = "fusing"
    CHARGING = "charging"
    DASHING = "dashing"
    RESTING = "resting"
    STUNNED = "stunned"


class EnemyTargetKind(Enum):
    GENERATOR = "generator"
    GUARD = "guard"
    ENGINEER = "engineer"


@dataclass(frozen=True, slots=True)
class GeneratorSnapshot:
    position: Vec2
    radius: float
    health: float
    max_health: int


@dataclass(frozen=True, slots=True)
class TurretSnapshot:
    turret_id: int
    position: Vec2
    radius: float
    health: float
    max_health: int
    wreck: bool = False
    attack_cooldown_ticks: int = 0


@dataclass(frozen=True, slots=True)
class EnemySnapshot:
    enemy_id: int
    kind: EnemyKind
    position: Vec2
    radius: float
    health: int
    max_health: int
    attack_cooldown_ticks: int = 0
    mode: EnemyMode = EnemyMode.APPROACH
    charge_ticks_remaining: int = 0
    dash_direction: Vec2 = Vec2()
    dash_remaining_distance: float = 0.0
    recovery_ticks_remaining: int = 0
    target_kind: EnemyTargetKind | None = None
    fuse_ticks_remaining: int = 0
    boss_wave: int = 0
    burn_remaining_ticks: int = 0
    burn_dps: float = 0.0
    poison_remaining_ticks: int = 0
    poison_dps: float = 0.0

    @property
    def target(self) -> EnemyTargetKind | None:
        """The locked target, or ``None`` before a target has been chosen."""
        return self.target_kind

    @property
    def target_role(self) -> Role | None:
        """The player role of the locked target, or ``None`` for a generator."""
        if self.target_kind is EnemyTargetKind.GUARD:
            return Role.GUARD
        if self.target_kind is EnemyTargetKind.ENGINEER:
            return Role.ENGINEER
        return None


@dataclass(frozen=True, slots=True)
class SpawnWarning:
    warning_id: int
    position: Vec2
    remaining_ticks: int
    kind: EnemyKind


@dataclass(frozen=True, slots=True)
class ProjectileSnapshot:
    projectile_id: int
    position: Vec2
    direction: Vec2
    remaining_distance: float
    damage: float = 14.0
    speed: float = 760.0
    radius: float = 0.0
    crit: bool = False


@dataclass(frozen=True, slots=True)
class HexOfferSnapshot:
    """One of the three Hex augmentations shown after enough kills."""

    kind: HexKind
    level: int


@dataclass(frozen=True, slots=True)
class HexChoiceSnapshot:
    """A pending shared Hex selection; the simulation waits for it."""

    offers: tuple[HexOfferSnapshot, ...]
    highlight: int = 0


@dataclass(frozen=True, slots=True)
class GameSnapshot:
    """Everything a renderer or test may observe, plus immutable scheduler state."""

    phase: Phase
    tick: int
    guard: PlayerSnapshot
    engineer: PlayerSnapshot
    generator: GeneratorSnapshot
    scrap: int
    turrets: tuple[TurretSnapshot, ...] = ()
    turret_cap: int = TURRET_CAP
    placement_feedback: PlacementFeedback | None = None
    slash_effect: SlashEffectSnapshot | None = None
    turret_shots: tuple[TurretShotSnapshot, ...] = ()
    effects: tuple[EffectSnapshot, ...] = ()
    wave: int = 0
    wave_count: int = WAVE_COUNT
    enemies: tuple[EnemySnapshot, ...] = ()
    boss: EnemySnapshot | None = None
    boss_pending: bool = False
    projectiles: tuple[ProjectileSnapshot, ...] = ()
    spawn_warnings: tuple[SpawnWarning, ...] = ()
    spawn_queue: tuple[EnemyKind, ...] = ()
    spawn_timer_ticks: int = 0
    next_spawn_index: int = 0
    next_warning_id: int = 1
    next_enemy_id: int = 1
    next_projectile_id: int = 1
    next_turret_id: int = 1
    paused_from: Phase | None = None
    upgrade_levels: tuple[int, ...] = (0,) * UPGRADE_COUNT
    catalogue_open: bool = False
    catalogue_highlight: UpgradeKind = UpgradeKind.GUARD_DAMAGE
    catalogue_feedback: CatalogueFeedback | None = None
    engineer_hold_ticks: int = 0
    engineer_long_press: bool = False
    engineer_hold_consumed: bool = False
    guard_hold_ticks: int = 0
    guard_long_press: bool = False
    guard_hold_consumed: bool = False
    hex_levels: tuple[int, ...] = (0,) * HEX_COUNT
    hex_choice: HexChoiceSnapshot | None = None
    kills: int = 0
    hex_offers_given: int = 0
    rng_state: int = HEX_RNG_SEED
    exit_confirm_open: bool = False
    exit_confirm_highlight: int = 0

    @property
    def players(self) -> tuple[PlayerSnapshot, PlayerSnapshot]:
        return (self.guard, self.engineer)

    @property
    def pending_spawns(self) -> int:
        return len(self.spawn_queue)

    def player(self, role: Role) -> PlayerSnapshot:
        if role is Role.GUARD:
            return self.guard
        if role is Role.ENGINEER:
            return self.engineer
        raise ValueError(f"unknown role: {role!r}")

    def upgrade_level(self, kind: UpgradeKind) -> int:
        """Return the bought level (0..3) of one catalogue upgrade."""
        return self.upgrade_levels[UPGRADE_INDEX[kind]]

    def hex_level(self, kind: HexKind) -> int:
        """Return the current level (0..3) of one Hex augmentation."""
        return self.hex_levels[HEX_INDEX[kind]]
