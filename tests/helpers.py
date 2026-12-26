"""Shared session-level helpers for the Nightwatch tests."""

from __future__ import annotations

import math

from nightwatch.core import (
    EnemyKind,
    EnemyMode,
    GameSession,
    InputFrame,
    Phase,
    PlayerInput,
    Vec2,
)
from nightwatch.core.data import (
    BLOATER_EXPLOSION_RADIUS,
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
    targets = list(snapshot.enemies)
    if snapshot.boss is not None:
        targets.append(snapshot.boss)
    for direction in directions:
        normalized = direction.normalized()
        score = 0
        nearest = math.inf
        for enemy in targets:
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
    boss = snapshot.boss
    if boss is not None:
        offset = boss.position - snapshot.guard.position
        move = offset.normalized() if offset.length() > 60.0 else Vec2()
        return PlayerInput(move=move, attack_held=True)
    move = Vec2()
    attack = False
    if snapshot.guard.attack_cooldown_ticks <= 1 and (
        snapshot.enemies or snapshot.boss is not None
    ):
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
        if snapshot.hex_choice is not None:
            session.step(InputFrame(cancel_pressed=True))
            continue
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
    # Park the pair near the chargers' left spawn so wave-two chargers rush
    # the guard while the engineer holds E beside them.
    move_guard_to(session, Vec2(200.0, 360.0))
    move_engineer_to(session, Vec2(240.0, 360.0))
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


def play_wave_with_chargers_until(
    session: GameSession,
    predicate,
    *,
    max_ticks: int = 60000,
) -> None:
    center = GENERATOR_POSITION
    intercept = Vec2(580.0, 360.0)
    engineer_home = Vec2(700.0, 360.0)

    for _ in range(max_ticks):
        snapshot = session.snapshot
        if snapshot.hex_choice is not None:
            session.step(InputFrame(cancel_pressed=True))
            continue
        if predicate(snapshot):
            return
        if snapshot.guard.downed and not snapshot.engineer.downed:
            offset = snapshot.guard.position - snapshot.engineer.position
            session.step(
                InputFrame(
                    engineer=PlayerInput(
                        move=offset if offset.length() > 70.0 else Vec2(),
                        interact_held=True,
                    )
                )
            )
            continue
        if snapshot.engineer.downed and not snapshot.guard.downed:
            offset = snapshot.engineer.position - snapshot.guard.position
            session.step(
                InputFrame(
                    guard=PlayerInput(
                        move=offset if offset.length() > 70.0 else Vec2(),
                        interact_held=True,
                    )
                )
            )
            continue

        bloaters = [
            enemy
            for enemy in snapshot.enemies
            if enemy.kind is EnemyKind.BLOATER
        ]
        chargers = [
            enemy
            for enemy in snapshot.enemies
            if enemy.kind is EnemyKind.CHARGER
        ]
        boss = snapshot.boss
        engineer_move = Vec2()
        engineer_attack = False
        engineer_retreating = False
        fusing_threats = [
            bloater
            for bloater in bloaters
            if bloater.mode is EnemyMode.FUSING
            and (bloater.position - snapshot.engineer.position).length()
            <= BLOATER_EXPLOSION_RADIUS + snapshot.engineer.radius + 16.0
        ]
        if fusing_threats:
            engineer_retreating = True
            threat = min(
                fusing_threats,
                key=lambda enemy: (
                    enemy.position - snapshot.engineer.position
                ).length(),
            )
            offset = snapshot.engineer.position - threat.position
            if offset.length() > 0.0:
                engineer_move = offset.normalized()
        elif snapshot.engineer.attack_cooldown_ticks <= 1:
            right_crawlers = [
                enemy
                for enemy in snapshot.enemies
                if enemy.kind is EnemyKind.CRAWLER and enemy.position.x > 660.0
            ]
            if bloaters:
                targets = bloaters
            elif chargers:
                targets = chargers
            elif boss is not None:
                targets = [boss]
            else:
                targets = right_crawlers
            if targets:
                target = min(
                    targets,
                    key=lambda enemy: (
                        0 if enemy.mode is EnemyMode.FUSING else 1,
                        (enemy.position - snapshot.engineer.position).length(),
                    ),
                )
                offset = target.position - snapshot.engineer.position
                if offset.length() > 0.0:
                    engineer_move = offset.normalized()
                    engineer_attack = True
        if not engineer_attack and not engineer_retreating:
            offset = engineer_home - snapshot.engineer.position
            if offset.length() > 5.0:
                engineer_move = offset.normalized()

        charger_alert = bool(chargers) or any(
            warning.kind is EnemyKind.CHARGER
            for warning in snapshot.spawn_warnings
        )
        if bloaters:
            urgent = min(
                bloaters,
                key=lambda enemy: (
                    0 if enemy.mode is EnemyMode.FUSING else 1,
                    (enemy.position - snapshot.guard.position).length(),
                ),
            )
            guard_home = urgent.position
        elif charger_alert:
            guard_home = intercept
        else:
            guard_home = center
        guard_prioritizes = (
            EnemyKind.BLOATER
            if bloaters
            else EnemyKind.CHARGER
            if charger_alert
            else EnemyKind.CRAWLER
        )
        dashing_guard = [
            enemy
            for enemy in chargers
            if enemy.mode is EnemyMode.DASHING
            and enemy.dash_direction.dot(
                snapshot.guard.position - enemy.position
            )
            > 0.0
        ]
        guard_shield = False
        guard_move = Vec2()
        if (
            dashing_guard
            and snapshot.guard.shield_cooldown_ticks == 0
        ):
            charger = dashing_guard[0]
            guard_move = Vec2(
                -charger.dash_direction.x,
                -charger.dash_direction.y,
            )
            guard_shield = True
        else:
            guard_facing = snapshot.guard.facing.normalized()
            minimum_dot = math.cos(
                math.radians(GUARD_ATTACK_HALF_ANGLE_DEGREES)
            )
            aligned_bloater = any(
                (bloater.position - snapshot.guard.position).length()
                <= GUARD_ATTACK_RANGE
                and (
                    (bloater.position - snapshot.guard.position).length() == 0.0
                    or guard_facing.dot(
                        (bloater.position - snapshot.guard.position).normalized()
                    )
                    >= minimum_dot - 1e-9
                )
                for bloater in bloaters
            )
            if aligned_bloater:
                guard_move = Vec2()
            else:
                target = (
                    aim_guard(snapshot, guard_prioritizes)
                    if snapshot.guard.attack_cooldown_ticks <= 1
                    else None
                )
                if target is not None:
                    guard_move = target
                else:
                    offset = guard_home - snapshot.guard.position
                    if offset.length() > 5.0:
                        guard_move = offset.normalized()

        session.step(
            InputFrame(
                guard=PlayerInput(
                    move=guard_move,
                    attack_held=not guard_shield,
                    shield_held=guard_shield,
                ),
                engineer=PlayerInput(
                    move=engineer_move,
                    attack_held=engineer_attack,
                ),
            )
        )
    raise AssertionError("the wave did not reach the expected state")
