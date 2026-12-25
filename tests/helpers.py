"""Shared session-level helpers for the Nightwatch tests."""

from __future__ import annotations

import math

from nightwatch.core import (
    EnemyKind,
    GameSession,
    InputFrame,
    Phase,
    PlayerInput,
    Vec2,
)
from nightwatch.core.data import (
    GENERATOR_POSITION,
    GUARD_ATTACK_HALF_ANGLE_DEGREES,
    GUARD_ATTACK_RANGE,
)


def start_session() -> GameSession:
    session = GameSession()
    result = session.step(InputFrame(confirm_pressed=True))
    assert result.snapshot.phase is Phase.PLAYING
    return session


def position_guard_at_generator(session: GameSession) -> None:
    for _ in range(46):
        session.step(InputFrame(guard=PlayerInput(move=Vec2(0.0, -1.0))))
    for _ in range(46):
        session.step(InputFrame(guard=PlayerInput(move=Vec2(1.0, 0.0))))


def aim_guard(
    snapshot,
    prioritize: EnemyKind | None = EnemyKind.CRAWLER,
    *,
    only_kind: EnemyKind | None = None,
) -> Vec2 | None:
    directions = (
        Vec2(1.0, 0.0),
        Vec2(1.0, 1.0),
        Vec2(0.0, 1.0),
        Vec2(-1.0, 1.0),
        Vec2(-1.0, 0.0),
        Vec2(-1.0, -1.0),
        Vec2(0.0, -1.0),
        Vec2(1.0, -1.0),
    )
    minimum_dot = math.cos(math.radians(GUARD_ATTACK_HALF_ANGLE_DEGREES))
    best_direction: Vec2 | None = None
    best_score = -1
    best_distance = math.inf
    for direction in directions:
        normalized = direction.normalized()
        score = 0
        nearest = math.inf
        for enemy in snapshot.enemies:
            if only_kind is not None and enemy.kind is not only_kind:
                continue
            offset = enemy.position - snapshot.guard.position
            distance = offset.length()
            if distance > GUARD_ATTACK_RANGE:
                continue
            if (
                distance == 0.0
                or normalized.dot(offset.normalized()) >= minimum_dot - 1e-9
            ):
                weight = 100 if enemy.kind is prioritize else 1
                score += weight
                nearest = min(nearest, distance)
        if score > best_score or (
            score == best_score and score > 0 and nearest < best_distance
        ):
            best_direction = normalized
            best_score = score
            best_distance = nearest
    return best_direction


def guard_fight_input(snapshot) -> PlayerInput:
    """Slash the best nearby cluster, otherwise return to the generator."""
    move = Vec2()
    attack = False
    if snapshot.guard.attack_cooldown_ticks <= 1 and snapshot.enemies:
        target = aim_guard(snapshot)
        if target is not None:
            move = target
            attack = True
    if not attack:
        offset = GENERATOR_POSITION - snapshot.guard.position
        if offset.length() > 1e-6:
            move = offset.normalized()
    return PlayerInput(move=move, attack_held=attack)


def fight_at_generator_until(
    session: GameSession, predicate, *, max_ticks: int = 20000
) -> None:
    for _ in range(max_ticks):
        snapshot = session.snapshot
        if predicate(snapshot):
            return
        session.step(InputFrame(guard=guard_fight_input(snapshot)))
    raise AssertionError("the fight did not reach the expected state")


def move_guard_to(session: GameSession, target: Vec2) -> None:
    for _ in range(400):
        offset = target - session.snapshot.guard.position
        if offset.length() < 5.0:
            return
        session.step(InputFrame(guard=PlayerInput(move=offset)))
    raise AssertionError("the guard did not reach the requested position")


def move_engineer_to(session: GameSession, target: Vec2) -> None:
    for _ in range(400):
        offset = target - session.snapshot.engineer.position
        if offset.length() < 5.0:
            return
        session.step(InputFrame(engineer=PlayerInput(move=offset)))
    raise AssertionError("the engineer did not reach the requested position")


def down_guard_near_engineer(session: GameSession) -> None:
    position_guard_at_generator(session)
    fight_at_generator_until(
        session, lambda snapshot: snapshot.phase is Phase.INTERMISSION
    )
    for _ in range(97):
        session.step(InputFrame(guard=PlayerInput(move=Vec2(-1.0, 0.0))))
    for _ in range(104):
        session.step(InputFrame(engineer=PlayerInput(move=Vec2(-1.0, 0.0))))
    for _ in range(28):
        session.step(InputFrame(engineer=PlayerInput(move=Vec2(0.0, -1.0))))
    assert (
        session.snapshot.guard.position - session.snapshot.engineer.position
    ).length() <= 70.0
    session.step(
        InputFrame(
            guard=PlayerInput(attack_pressed=True),
            engineer=PlayerInput(attack_pressed=True),
        )
    )
    assert session.snapshot.wave == 2

    for _ in range(4000):
        result = session.step(InputFrame(engineer=PlayerInput(interact_held=True)))
        if result.snapshot.guard.downed:
            break
        assert result.snapshot.phase is Phase.PLAYING
    assert session.snapshot.guard.downed
    assert session.snapshot.guard.health == 0
    assert session.snapshot.engineer.health == 110
