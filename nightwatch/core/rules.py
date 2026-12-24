from __future__ import annotations

from dataclasses import replace

from .geometry import DOWN, Vec2
from .input import InputFrame
from .snapshot import GameSnapshot, GeneratorSnapshot, Phase, PlayerSnapshot, Role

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

GENERATOR_POSITION = Vec2(640.0, 360.0)
GENERATOR_RADIUS = 46.0
GENERATOR_MAX_HEALTH = 1000

INITIAL_FACING = DOWN


def _clamp_to_field(position: Vec2, radius: float) -> Vec2:
    max_x = FIELD_WIDTH - radius
    max_y = FIELD_HEIGHT - radius
    return Vec2(
        x=min(max(position.x, radius), max_x),
        y=min(max(position.y, radius), max_y),
    )


def _move_player(player: PlayerSnapshot, move: Vec2, speed: float) -> PlayerSnapshot:
    """Move one player for one fixed step, keeping their facing when idle."""
    direction = move.normalized()
    if direction.x == 0.0 and direction.y == 0.0:
        return player
    position = player.position + direction * (speed * FIXED_DT)
    position = _clamp_to_field(position, player.radius)
    return replace(player, position=position, facing=direction)


def _advance_world(snapshot: GameSnapshot, frame: InputFrame) -> GameSnapshot:
    """Advance active play by one fixed 1/60 second step."""
    return replace(
        snapshot,
        tick=snapshot.tick + 1,
        guard=_move_player(snapshot.guard, frame.guard.move, GUARD_SPEED),
        engineer=_move_player(snapshot.engineer, frame.engineer.move, ENGINEER_SPEED),
    )


def initial_snapshot(phase: Phase = Phase.TITLE) -> GameSnapshot:
    """Build a pristine snapshot; no previous game state can leak into it."""
    return GameSnapshot(
        phase=phase,
        tick=0,
        guard=PlayerSnapshot(
            role=Role.GUARD,
            position=GUARD_SPAWN,
            facing=INITIAL_FACING,
            radius=GUARD_RADIUS,
            health=GUARD_MAX_HEALTH,
            max_health=GUARD_MAX_HEALTH,
        ),
        engineer=PlayerSnapshot(
            role=Role.ENGINEER,
            position=ENGINEER_SPAWN,
            facing=INITIAL_FACING,
            radius=ENGINEER_RADIUS,
            health=ENGINEER_MAX_HEALTH,
            max_health=ENGINEER_MAX_HEALTH,
        ),
        generator=GeneratorSnapshot(
            position=GENERATOR_POSITION,
            radius=GENERATOR_RADIUS,
            health=GENERATOR_MAX_HEALTH,
            max_health=GENERATOR_MAX_HEALTH,
        ),
        scrap=0,
        turrets=(),
    )
