from __future__ import annotations

from enum import Enum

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

# 0.46 s and 0.36 s rounded up to whole 60 Hz ticks.
GUARD_ATTACK_COOLDOWN_TICKS = 28
GUARD_ATTACK_DAMAGE = 34
GUARD_ATTACK_RANGE = 92.0
GUARD_ATTACK_HALF_ANGLE_DEGREES = 55.0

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

GENERATOR_REPAIR_RANGE = 96.0
REPAIR_HP_PER_SECOND = 45.0
REPAIR_HP_PER_TICK = REPAIR_HP_PER_SECOND / FIXED_FPS

DOWNED_DURATION_TICKS = 300
REVIVE_RANGE = 70.0
REVIVE_TICKS = 90
REVIVE_INVULNERABLE_TICKS = 90
REVIVE_HEALTH_FRACTION = 0.5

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


def scrap_reward(kind: EnemyKind) -> int:
    if kind is EnemyKind.CRAWLER:
        return SCRAP_PER_CRAWLER
    if kind is EnemyKind.CHARGER:
        return SCRAP_PER_CHARGER
    if kind is EnemyKind.BLOATER:
        return SCRAP_PER_BLOATER
    raise ValueError(f"unknown enemy kind: {kind!r}")
