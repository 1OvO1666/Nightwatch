from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import math

from .geometry import DOWN, Vec2

FIXED_FPS = 60
FIXED_DT = 1.0 / FIXED_FPS

FIELD_WIDTH = 1280.0
FIELD_HEIGHT = 720.0

GUARD_RADIUS = 20.0
ENGINEER_RADIUS = 18.0
GUARD_SPEED = 210.0
ENGINEER_SPEED = 260.0
GUARD_SPAWN = Vec2(480.0, 520.0)
ENGINEER_SPAWN = Vec2(800.0, 520.0)
GUARD_MAX_HEALTH = 180
ENGINEER_MAX_HEALTH = 110
INITIAL_FACING = DOWN

GENERATOR_POSITION = Vec2(640.0, 360.0)
GENERATOR_RADIUS = 46.0
GENERATOR_MAX_HEALTH = 1000

WAVE_CRAWLER_COUNTS = (8, 10, 12, 14, 16, 18, 20, 22, 26, 30)
WAVE_CHARGER_COUNTS = (0, 2, 3, 4, 5, 6, 7, 8, 9, 11)
WAVE_BLOATER_COUNTS = (0, 0, 1, 2, 3, 4, 5, 6, 7, 9)
WAVE_COUNT = len(WAVE_CRAWLER_COUNTS)


class EnemyKind(Enum):
    CRAWLER = "crawler"
    CHARGER = "charger"
    BLOATER = "bloater"
    BOSS = "boss"

CRAWLER_SPAWN_INTERVAL_TICKS = 150
CRAWLER_WARNING_TICKS = 60
CRAWLER_RADIUS = 14.0
CRAWLER_MAX_HEALTH = 26
CRAWLER_SPEED = 85.0
CRAWLER_ATTACK_DAMAGE = 7
CRAWLER_ATTACK_INTERVAL_TICKS = 45

CHARGER_RADIUS = 18.0
CHARGER_MAX_HEALTH = 110
CHARGER_SPEED = 135.0
CHARGER_CHARGE_TICKS = 36
CHARGER_DASH_SPEED = 680.0
CHARGER_DASH_RANGE = 520.0
CHARGER_DASH_DAMAGE = 55
CHARGER_REST_TICKS = 60
CHARGER_STUN_TICKS = 60

BLOATER_RADIUS = 20.0
BLOATER_MAX_HEALTH = 64
BLOATER_SPEED = 65.0
BLOATER_STOP_DISTANCE = 90.0
# 1.2 s rounded to whole 60 Hz ticks.
BLOATER_FUSE_TICKS = 72
BLOATER_EXPLOSION_RADIUS = 110.0
BLOATER_EXPLOSION_PLAYER_DAMAGE = 50
BLOATER_EXPLOSION_FACILITY_DAMAGE = 55

# One boss closes every wave. Every stat grows slowly with the wave number
# while wave one still stays well above a single crawler.
BOSS_BASE_HEALTH = 150
BOSS_HEALTH_PER_WAVE = 30
BOSS_BASE_RADIUS = 27.0
BOSS_RADIUS_PER_WAVE = 0.6
BOSS_BASE_SPEED = 86.0
BOSS_SPEED_PER_WAVE = 1.5
BOSS_BASE_DAMAGE = 12
BOSS_DAMAGE_PER_WAVE = 1
BOSS_ATTACK_INTERVAL_TICKS = 95
BOSS_ATTACK_INTERVAL_DECREASE_PER_WAVE = 2
BOSS_MIN_ATTACK_INTERVAL_TICKS = 60
BOSS_ATTACK_REACH = 8.0
BOSS_NAME = "夜魇首领"

# 0.46 s and 0.36 s rounded up to whole 60 Hz ticks.
GUARD_ATTACK_COOLDOWN_SECONDS = 0.46
GUARD_ATTACK_COOLDOWN_TICKS = math.ceil(GUARD_ATTACK_COOLDOWN_SECONDS * FIXED_FPS)
GUARD_ATTACK_DAMAGE = 34
GUARD_ATTACK_RANGE = 92.0
GUARD_ATTACK_HALF_ANGLE_DEGREES = 55.0
# 0.2 s at 60 Hz: how long the visible slash fan lingers after a swing.
GUARD_SLASH_EFFECT_TICKS = 12

ENGINEER_ATTACK_COOLDOWN_TICKS = 22
ENGINEER_PROJECTILE_DAMAGE = 14
ENGINEER_PROJECTILE_SPEED = 760.0
ENGINEER_PROJECTILE_RANGE = 520.0

SCRAP_PER_CRAWLER = 3
SCRAP_PER_CHARGER = 8
SCRAP_PER_BLOATER = 6

GUARD_SHIELD_SPEED_MULTIPLIER = 0.55
GUARD_SHIELD_DURATION_TICKS = 120
GUARD_SHIELD_COOLDOWN_TICKS = 150

TURRET_CAP = 1
TURRET_RADIUS = 20.0
TURRET_MAX_HEALTH = 120
TURRET_RANGE = 320.0
TURRET_ATTACK_DAMAGE = 20
# 0.55 s rounded to whole 60 Hz ticks.
TURRET_ATTACK_INTERVAL_TICKS = 33
TURRET_REPAIR_RANGE = 72.0
TURRET_PLACEMENT_FEEDBACK_TICKS = 90
# 0.13 s at 60 Hz: how long a turret's visible shot tracer lingers.
TURRET_SHOT_EFFECT_TICKS = 8
TURRET_POWER_DAMAGE_BONUS = 0.25
TURRET_POWER_SPEED_FACTOR = 0.90
TURRET_POWER_RANGE_BONUS = 20.0

GENERATOR_REPAIR_RANGE = 96.0
REPAIR_HP_PER_SECOND = 45.0
REPAIR_HP_PER_TICK = REPAIR_HP_PER_SECOND / FIXED_FPS

# 0.25 s at 60 Hz: releasing E sooner presses the catalogue button; holding it
# this long turns the same press into a channel repair.
CATALOGUE_HOLD_TICKS = 15
CATALOGUE_FEEDBACK_TICKS = 120

# Upgrade effects, per level (levels are 0..3).
GUARD_SLASH_DAMAGE_BONUS = 0.20
GUARD_ATTACK_COOLDOWN_FACTOR = 0.88
GUARD_SHIELD_DURATION_BONUS_TICKS = 30
TURRET_CAP_BONUS = 1
REPAIR_SPEED_BONUS = 0.25
ENGINEER_PROJECTILE_RANGE_BONUS = 80.0
GENERATOR_MAX_HEALTH_BONUS = 200
GENERATOR_REGEN_PER_LEVEL = 2.0

DOWNED_DURATION_TICKS = 300
REVIVE_RANGE = 70.0
REVIVE_TICKS = 90
REVIVE_INVULNERABLE_TICKS = 90
REVIVE_HEALTH_FRACTION = 0.5


class UpgradeOwner(Enum):
    GUARD = "guard"
    ENGINEER = "engineer"
    SHARED = "shared"


class UpgradeKind(Enum):
    GUARD_DAMAGE = "guard_damage"
    GUARD_ATTACK_SPEED = "guard_attack_speed"
    GUARD_SHIELD_DURATION = "guard_shield_duration"
    TURRET_CAP = "turret_cap"
    TURRET_POWER = "turret_power"
    REPAIR_SPEED = "repair_speed"
    PULSE_RANGE = "pulse_range"
    GENERATOR_MAX_HEALTH = "generator_max_health"
    GENERATOR_REGEN = "generator_regen"


@dataclass(frozen=True, slots=True)
class UpgradeDefinition:
    """The fixed catalogue entry for one upgrade."""

    kind: UpgradeKind
    name: str
    owner: UpgradeOwner
    prices: tuple[int, int, int]
    effect: str


UPGRADES: tuple[UpgradeDefinition, ...] = (
    UpgradeDefinition(
        UpgradeKind.GUARD_DAMAGE,
        "攻击力↑",
        UpgradeOwner.GUARD,
        (20, 55, 120),
        "挥砍伤害每级 +20% 基础值",
    ),
    UpgradeDefinition(
        UpgradeKind.GUARD_ATTACK_SPEED,
        "攻速↑",
        UpgradeOwner.GUARD,
        (25, 65, 130),
        "挥砍冷却每级 ×0.88",
    ),
    UpgradeDefinition(
        UpgradeKind.GUARD_SHIELD_DURATION,
        "格挡时间↑",
        UpgradeOwner.GUARD,
        (15, 45, 100),
        "最长举盾每级 +0.5 秒",
    ),
    UpgradeDefinition(
        UpgradeKind.TURRET_CAP,
        "炮塔上限↑",
        UpgradeOwner.ENGINEER,
        (30, 80, 170),
        "炮塔上限每级 +1 座",
    ),
    UpgradeDefinition(
        UpgradeKind.TURRET_POWER,
        "炮塔强化↑",
        UpgradeOwner.ENGINEER,
        (30, 85, 160),
        "炮塔伤害 +25%、射速 +10%、射程 +20 px 每级",
    ),
    UpgradeDefinition(
        UpgradeKind.REPAIR_SPEED,
        "修理速度↑",
        UpgradeOwner.ENGINEER,
        (20, 55, 120),
        "修理速度每级 +25% 基础值",
    ),
    UpgradeDefinition(
        UpgradeKind.PULSE_RANGE,
        "脉冲枪射程↑",
        UpgradeOwner.ENGINEER,
        (15, 40, 90),
        "脉冲枪最大射程每级 +80 px",
    ),
    UpgradeDefinition(
        UpgradeKind.GENERATOR_MAX_HEALTH,
        "发电机血量上限↑",
        UpgradeOwner.SHARED,
        (25, 65, 130),
        "上限每级 +200，同时当前生命 +200",
    ),
    UpgradeDefinition(
        UpgradeKind.GENERATOR_REGEN,
        "发电机自动回复↑",
        UpgradeOwner.SHARED,
        (20, 60, 120),
        "每级 +2 HP/s，波次与整备期生效",
    ),
)

UPGRADE_MAX_LEVEL = 3
UPGRADE_COUNT = len(UPGRADES)
UPGRADE_KINDS = tuple(definition.kind for definition in UPGRADES)
UPGRADE_INDEX = {kind: index for index, kind in enumerate(UPGRADE_KINDS)}
UPGRADES_BY_KIND = {definition.kind: definition for definition in UPGRADES}


class HexKind(Enum):
    """One shared, kill-triggered Hex augmentation."""

    CRIT_CHANCE = "crit_chance"
    CRIT_DAMAGE = "crit_damage"
    LUCK = "luck"
    POWER = "power"
    HASTE = "haste"
    VITALITY = "vitality"
    GIANT = "giant"
    FIRE = "fire"
    LIGHTNING = "lightning"
    POISON = "poison"


@dataclass(frozen=True, slots=True)
class HexDefinition:
    """The display entry for one Hex augmentation."""

    kind: HexKind
    name: str
    tiers: tuple[str, str, str]


HEXES: tuple[HexDefinition, ...] = (
    HexDefinition(
        HexKind.CRIT_CHANCE,
        "暴击率",
        ("暴击率 +8%", "暴击率 +16%", "暴击率 +24%"),
    ),
    HexDefinition(
        HexKind.CRIT_DAMAGE,
        "暴击伤害",
        ("暴击伤害 ×1.75", "暴击伤害 ×2.00", "暴击伤害 ×2.25"),
    ),
    HexDefinition(
        HexKind.LUCK,
        "幸运",
        (
            "幸运 +1\n海克斯等级更易刷高",
            "幸运 +2\n海克斯等级更易刷高",
            "幸运 +3\n海克斯等级更易刷高",
        ),
    ),
    HexDefinition(
        HexKind.POWER,
        "力量",
        ("武器伤害 +10%", "武器伤害 +20%", "武器伤害 +30%"),
    ),
    HexDefinition(
        HexKind.HASTE,
        "迅捷",
        ("武器攻速 +8%", "武器攻速 +16%", "武器攻速 +24%"),
    ),
    HexDefinition(
        HexKind.VITALITY,
        "生命上限",
        ("两人生命上限 +20", "两人生命上限 +40", "两人生命上限 +60"),
    ),
    HexDefinition(
        HexKind.GIANT,
        "巨大化",
        (
            "近战距离 +10%\n弹丸体积 +4",
            "近战距离 +20%\n弹丸体积 +8",
            "近战距离 +30%\n弹丸体积 +12",
        ),
    ),
    HexDefinition(
        HexKind.FIRE,
        "烈焰",
        ("命中灼烧 4/秒，3 秒", "命中灼烧 6/秒，3 秒", "命中灼烧 8/秒，3 秒"),
    ),
    HexDefinition(
        HexKind.LIGHTNING,
        "雷霆",
        (
            "命中 15% 连锁 8 伤害\n至多 2 个其他敌人",
            "命中 30% 连锁 14 伤害\n至多 2 个其他敌人",
            "命中 45% 连锁 20 伤害\n至多 2 个其他敌人",
        ),
    ),
    HexDefinition(
        HexKind.POISON,
        "剧毒",
        ("中毒 2/秒 5 秒\n减速 8%", "中毒 3/秒 5 秒\n减速 16%", "中毒 4/秒 5 秒\n减速 24%"),
    ),
)

HEX_MAX_LEVEL = 3
HEX_COUNT = len(HEXES)
HEX_KINDS = tuple(definition.kind for definition in HEXES)
HEX_INDEX = {kind: index for index, kind in enumerate(HEX_KINDS)}
HEXES_BY_KIND = {definition.kind: definition for definition in HEXES}

# One Hex choice every 25 kills.  Bosses count as kills even though they do
# not pay scrap, so a full ten-wave run can offer up to eleven choices.
HEX_KILL_THRESHOLD = 25
HEX_OFFER_COUNT = 3
HEX_RNG_SEED = 0x9E3779B97F4A7C15

HEX_CRIT_CHANCE_PER_LEVEL = 0.08
HEX_CRIT_DAMAGE_BASE_MULTIPLIER = 1.5
HEX_CRIT_DAMAGE_PER_LEVEL = 0.25
HEX_POWER_PER_LEVEL = 0.10
HEX_HASTE_FACTOR_PER_LEVEL = 0.92
HEX_VITALITY_PER_LEVEL = 20
HEX_GIANT_REACH_PER_LEVEL = 0.10
HEX_GIANT_PROJECTILE_RADIUS_PER_LEVEL = 4.0
HEX_FIRE_DPS = (4.0, 6.0, 8.0)
HEX_FIRE_DURATION_TICKS = 180
HEX_POISON_DPS = (2.0, 3.0, 4.0)
HEX_POISON_DURATION_TICKS = 300
HEX_POISON_SLOW = (0.08, 0.16, 0.24)
HEX_LIGHTNING_CHANCE = (0.15, 0.30, 0.45)
HEX_LIGHTNING_DAMAGE = (8.0, 14.0, 20.0)
HEX_LIGHTNING_RADIUS = 180.0
HEX_LIGHTNING_TARGETS = 2


def _hex_level(level: int) -> int:
    return max(0, min(level, HEX_MAX_LEVEL))


def _hex_tier_value(table: tuple[float, ...], level: int) -> float:
    level = _hex_level(level)
    if level == 0:
        return 0.0
    return table[level - 1]


def hex_crit_chance(level: int) -> float:
    return HEX_CRIT_CHANCE_PER_LEVEL * _hex_level(level)


def hex_crit_multiplier(level: int) -> float:
    return HEX_CRIT_DAMAGE_BASE_MULTIPLIER + HEX_CRIT_DAMAGE_PER_LEVEL * _hex_level(
        level
    )


def hex_power_multiplier(level: int) -> float:
    return 1.0 + HEX_POWER_PER_LEVEL * _hex_level(level)


def hex_haste_factor(level: int) -> float:
    return HEX_HASTE_FACTOR_PER_LEVEL ** _hex_level(level)


def hex_vitality_bonus(level: int) -> int:
    return HEX_VITALITY_PER_LEVEL * _hex_level(level)


def hex_giant_reach_multiplier(level: int) -> float:
    return 1.0 + HEX_GIANT_REACH_PER_LEVEL * _hex_level(level)


def hex_giant_projectile_radius(level: int) -> float:
    return HEX_GIANT_PROJECTILE_RADIUS_PER_LEVEL * _hex_level(level)


def hex_fire_dps(level: int) -> float:
    return _hex_tier_value(HEX_FIRE_DPS, level)


def hex_poison_dps(level: int) -> float:
    return _hex_tier_value(HEX_POISON_DPS, level)


def hex_poison_slow(level: int) -> float:
    return _hex_tier_value(HEX_POISON_SLOW, level)


def hex_lightning_chance(level: int) -> float:
    return _hex_tier_value(HEX_LIGHTNING_CHANCE, level)


def hex_lightning_damage(level: int) -> float:
    return _hex_tier_value(HEX_LIGHTNING_DAMAGE, level)


def hex_tier_weights(luck_level: int) -> tuple[int, int, int]:
    """Tier-1/2/3 weights out of 100 for the current Luck level."""
    luck = _hex_level(luck_level)
    return (55 - 9 * luck, 32 + 2 * luck, 13 + 7 * luck)


class WeaponKind(Enum):
    SWORD = "sword"
    AXE = "axe"
    SPEAR = "spear"
    PULSE = "pulse"
    SCATTER = "scatter"
    CANNON = "cannon"


GUARD_WEAPON_KINDS = (WeaponKind.SWORD, WeaponKind.AXE, WeaponKind.SPEAR)
ENGINEER_WEAPON_KINDS = (WeaponKind.PULSE, WeaponKind.SCATTER, WeaponKind.CANNON)
DEFAULT_GUARD_WEAPON = WeaponKind.SWORD
DEFAULT_ENGINEER_WEAPON = WeaponKind.PULSE


@dataclass(frozen=True, slots=True)
class WeaponDefinition:
    """The numbers behind one weapon type."""

    kind: WeaponKind
    name: str
    damage: float
    cooldown_ticks: float
    reach: float
    half_angle_degrees: float = 0.0
    projectiles: int = 1
    projectile_speed: float = 0.0
    spread_degrees: float = 0.0


WEAPONS: tuple[WeaponDefinition, ...] = (
    # 0.46 s, matching the original guard cadence before rounding to ticks.
    WeaponDefinition(WeaponKind.SWORD, "长剑", 34.0, 27.6, 92.0, 55.0),
    WeaponDefinition(WeaponKind.AXE, "战斧", 62.0, 44, 88.0, 78.0),
    WeaponDefinition(WeaponKind.SPEAR, "长枪", 25.0, 22, 150.0, 24.0),
    WeaponDefinition(
        WeaponKind.PULSE,
        "脉冲枪",
        14.0,
        22,
        520.0,
        projectile_speed=760.0,
    ),
    WeaponDefinition(
        WeaponKind.SCATTER,
        "霰弹枪",
        8.0,
        36,
        240.0,
        projectiles=5,
        projectile_speed=720.0,
        spread_degrees=30.0,
    ),
    WeaponDefinition(
        WeaponKind.CANNON,
        "重炮",
        44.0,
        50,
        680.0,
        projectile_speed=560.0,
    ),
)
WEAPONS_BY_KIND = {definition.kind: definition for definition in WEAPONS}

GUARD_ULTIMATE_COOLDOWN_TICKS = 1200
GUARD_ULTIMATE_DAMAGE = 120.0
GUARD_ULTIMATE_RADIUS = 170.0
ENGINEER_ULTIMATE_COOLDOWN_TICKS = 1440
ENGINEER_ULTIMATE_DAMAGE = 85.0
ENGINEER_ULTIMATE_RADIUS = 310.0


def guard_weapon_damage(weapon: WeaponDefinition, level: int) -> float:
    """Basic attack damage of one guard weapon at a damage-upgrade level."""
    return weapon.damage * (1.0 + GUARD_SLASH_DAMAGE_BONUS * level)


def guard_weapon_cooldown_ticks(
    weapon: WeaponDefinition, level: int, haste_level: int = 0
) -> int:
    """Attack cooldown of one guard weapon at an attack-speed and Haste level."""
    return math.ceil(
        weapon.cooldown_ticks
        * (GUARD_ATTACK_COOLDOWN_FACTOR**level)
        * hex_haste_factor(haste_level)
    )


def engineer_weapon_cooldown_ticks(
    weapon: WeaponDefinition, haste_level: int = 0
) -> int:
    """Attack cooldown of one engineer weapon at a Haste level."""
    return math.ceil(weapon.cooldown_ticks * hex_haste_factor(haste_level))


def guard_weapon_reach(weapon: WeaponDefinition, giant_level: int = 0) -> float:
    """Melee reach of one guard weapon after the Giant Hex."""
    return weapon.reach * hex_giant_reach_multiplier(giant_level)


def engineer_weapon_damage(
    weapon: WeaponDefinition, power_level: int = 0
) -> float:
    """Damage of one engineer weapon after the Power Hex."""
    return weapon.damage * hex_power_multiplier(power_level)


def engineer_weapon_range(weapon: WeaponDefinition, level: int) -> float:
    """Maximum projectile travel of one engineer weapon at a range level."""
    return weapon.reach + ENGINEER_PROJECTILE_RANGE_BONUS * level


_SPAWN_MARGIN = 28.0
_WAVE_SPAWN_STRIDE = 3
_CHARGER_WAVE_SPAWN_STRIDE = 3
_CHARGER_SPAWN_STRIDE = 5
_BLOATER_WAVE_SPAWN_STRIDE = 2
_BLOATER_SPAWN_STRIDE = 3
CRAWLER_SPAWN_POINTS = (
    Vec2(640.0, -_SPAWN_MARGIN),
    Vec2(-_SPAWN_MARGIN, 360.0),
    Vec2(640.0, FIELD_HEIGHT + _SPAWN_MARGIN),
    Vec2(FIELD_WIDTH + _SPAWN_MARGIN, 360.0),
    Vec2(320.0, -_SPAWN_MARGIN),
    Vec2(-_SPAWN_MARGIN, 180.0),
    Vec2(960.0, FIELD_HEIGHT + _SPAWN_MARGIN),
    Vec2(FIELD_WIDTH + _SPAWN_MARGIN, 540.0),
    Vec2(960.0, -_SPAWN_MARGIN),
    Vec2(-_SPAWN_MARGIN, 540.0),
    Vec2(320.0, FIELD_HEIGHT + _SPAWN_MARGIN),
    Vec2(FIELD_WIDTH + _SPAWN_MARGIN, 180.0),
    Vec2(160.0, -_SPAWN_MARGIN),
    Vec2(-_SPAWN_MARGIN, 600.0),
    Vec2(1120.0, FIELD_HEIGHT + _SPAWN_MARGIN),
    Vec2(FIELD_WIDTH + _SPAWN_MARGIN, 420.0),
)
CHARGER_SPAWN_POINTS = (
    Vec2(-_SPAWN_MARGIN, 180.0),
    Vec2(-_SPAWN_MARGIN, 360.0),
)
BLOATER_SPAWN_POINTS = (
    Vec2(320.0, -_SPAWN_MARGIN),
    Vec2(FIELD_WIDTH + _SPAWN_MARGIN, 360.0),
    Vec2(960.0, FIELD_HEIGHT + _SPAWN_MARGIN),
    Vec2(-_SPAWN_MARGIN, 360.0),
)


def crawler_spawn_point(wave: int, spawn_index: int) -> Vec2:
    """Return the fixed spawn point for one crawler in a wave."""
    point_index = ((wave - 1) * _WAVE_SPAWN_STRIDE + spawn_index) % len(
        CRAWLER_SPAWN_POINTS
    )
    return CRAWLER_SPAWN_POINTS[point_index]


def charger_spawn_point(wave: int, spawn_index: int) -> Vec2:
    """Return the fixed spawn point for one charger in a wave."""
    point_index = (
        (wave - 1) * _CHARGER_WAVE_SPAWN_STRIDE
        + spawn_index * _CHARGER_SPAWN_STRIDE
    ) % len(CHARGER_SPAWN_POINTS)
    return CHARGER_SPAWN_POINTS[point_index]


def bloater_spawn_point(wave: int, spawn_index: int) -> Vec2:
    """Return the fixed spawn point for one bloater in a wave."""
    point_index = (
        (wave - 1) * _BLOATER_WAVE_SPAWN_STRIDE
        + spawn_index * _BLOATER_SPAWN_STRIDE
    ) % len(BLOATER_SPAWN_POINTS)
    return BLOATER_SPAWN_POINTS[point_index]


def wave_spawn_plan(wave: int) -> tuple[EnemyKind, ...]:
    """Return the fixed spawn order for one wave."""
    crawlers = WAVE_CRAWLER_COUNTS[wave - 1]
    chargers = WAVE_CHARGER_COUNTS[wave - 1]
    bloaters = WAVE_BLOATER_COUNTS[wave - 1]
    plan: list[EnemyKind] = []
    for index in range(max(crawlers, chargers, bloaters)):
        if index < crawlers:
            plan.append(EnemyKind.CRAWLER)
        if index < chargers:
            plan.append(EnemyKind.CHARGER)
        if index < bloaters:
            plan.append(EnemyKind.BLOATER)
    return tuple(plan)


def boss_max_health(wave: int) -> int:
    return BOSS_BASE_HEALTH + BOSS_HEALTH_PER_WAVE * (wave - 1)


def boss_radius(wave: int) -> float:
    return BOSS_BASE_RADIUS + BOSS_RADIUS_PER_WAVE * (wave - 1)


def boss_speed(wave: int) -> float:
    return BOSS_BASE_SPEED + BOSS_SPEED_PER_WAVE * (wave - 1)


def boss_damage(wave: int) -> int:
    return BOSS_BASE_DAMAGE + BOSS_DAMAGE_PER_WAVE * (wave - 1)


def boss_attack_interval_ticks(wave: int) -> int:
    return max(
        BOSS_MIN_ATTACK_INTERVAL_TICKS,
        BOSS_ATTACK_INTERVAL_TICKS
        - BOSS_ATTACK_INTERVAL_DECREASE_PER_WAVE * (wave - 1),
    )


def boss_spawn_point(wave: int) -> Vec2:
    return CRAWLER_SPAWN_POINTS[(wave * 5) % len(CRAWLER_SPAWN_POINTS)]


def scrap_reward(kind: EnemyKind) -> int:
    if kind is EnemyKind.CRAWLER:
        return SCRAP_PER_CRAWLER
    if kind is EnemyKind.CHARGER:
        return SCRAP_PER_CHARGER
    if kind is EnemyKind.BLOATER:
        return SCRAP_PER_BLOATER
    if kind is EnemyKind.BOSS:
        return 0
    raise ValueError(f"unknown enemy kind: {kind!r}")


def guard_slash_damage(level: int) -> float:
    return GUARD_ATTACK_DAMAGE * (1.0 + GUARD_SLASH_DAMAGE_BONUS * level)


def guard_attack_cooldown_ticks(level: int) -> int:
    seconds = GUARD_ATTACK_COOLDOWN_SECONDS * (
        GUARD_ATTACK_COOLDOWN_FACTOR**level
    )
    return math.ceil(seconds * FIXED_FPS)


def guard_shield_duration_ticks(level: int) -> int:
    return GUARD_SHIELD_DURATION_TICKS + GUARD_SHIELD_DURATION_BONUS_TICKS * level


def turret_cap(level: int) -> int:
    return TURRET_CAP + TURRET_CAP_BONUS * level


def turret_attack_damage(level: int) -> float:
    return TURRET_ATTACK_DAMAGE * (
        1.0 + TURRET_POWER_DAMAGE_BONUS * level
    )


def turret_attack_interval_ticks(level: int) -> int:
    return max(
        1,
        math.ceil(TURRET_ATTACK_INTERVAL_TICKS * (TURRET_POWER_SPEED_FACTOR**level)),
    )


def turret_range(level: int) -> float:
    return TURRET_RANGE + TURRET_POWER_RANGE_BONUS * level


def repair_hp_per_tick(level: int) -> float:
    return (
        REPAIR_HP_PER_SECOND
        * (1.0 + REPAIR_SPEED_BONUS * level)
        / FIXED_FPS
    )


def engineer_projectile_range(level: int) -> float:
    return ENGINEER_PROJECTILE_RANGE + ENGINEER_PROJECTILE_RANGE_BONUS * level


def generator_max_health(level: int) -> int:
    return GENERATOR_MAX_HEALTH + GENERATOR_MAX_HEALTH_BONUS * level


def generator_regen_per_tick(level: int) -> float:
    return GENERATOR_REGEN_PER_LEVEL * level / FIXED_FPS
