from __future__ import annotations

from dataclasses import replace

import pytest

from nightwatch.core import (
    BloaterExploded,
    EnemyDefeated,
    EnemyKind,
    EnemyMode,
    EnemySnapshot,
    EnemyTargetKind,
    GameSession,
    GameSnapshot,
    GeneratorDamaged,
    InputFrame,
    IntermissionStarted,
    Phase,
    PlayerDamaged,
    PlayerInput,
    Role,
    ShieldBlocked,
    TurretDamaged,
    TurretDestroyed,
    TurretSnapshot,
    Vec2,
)
from nightwatch.core.data import (
    GENERATOR_POSITION,
)

from helpers import (
    aim_guard,
    fight_at_generator_until,
    position_guard_at_generator,
    start_session,
)
from test_crawler_waves import play_wave_with_chargers_until


def start_wave_three() -> GameSession:
    session = start_session()
    position_guard_at_generator(session)
    fight_at_generator_until(
        session, lambda snapshot: snapshot.phase is Phase.INTERMISSION
    )
    session.step(
        InputFrame(
            guard=PlayerInput(attack_pressed=True),
            engineer=PlayerInput(attack_pressed=True),
        )
    )
    assert session.snapshot.wave == 2
    play_wave_with_chargers_until(
        session, lambda snapshot: snapshot.phase is not Phase.PLAYING
    )
    assert session.snapshot.phase is Phase.INTERMISSION
    session.step(
        InputFrame(
            guard=PlayerInput(attack_pressed=True),
            engineer=PlayerInput(attack_pressed=True),
        )
    )
    assert session.snapshot.wave == 3
    return session


def first_bloater(snapshot: GameSnapshot) -> EnemySnapshot | None:
    return next(
        (
            enemy
            for enemy in snapshot.enemies
            if enemy.kind is EnemyKind.BLOATER
        ),
        None,
    )


def wait_for_bloater(session: GameSession) -> EnemySnapshot:
    for _ in range(2000):
        session.step()
        bloater = first_bloater(session.snapshot)
        if bloater is not None:
            return bloater
    raise AssertionError("no bloater appeared")


def wait_for_fuse(session: GameSession) -> EnemySnapshot:
    for _ in range(2000):
        session.step()
        bloater = first_bloater(session.snapshot)
        if bloater is None:
            raise AssertionError("the bloater disappeared before fusing")
        if bloater.mode is EnemyMode.FUSING:
            return bloater
    raise AssertionError("the bloater never lit its fuse")


def fuse_snapshot() -> GameSnapshot:
    session = start_wave_three()
    wait_for_bloater(session)
    wait_for_fuse(session)
    return session.snapshot


def terminal_blast_snapshot() -> GameSnapshot:
    snapshot = fuse_snapshot()
    bloater = first_bloater(snapshot)
    assert bloater is not None
    return replace(
        snapshot,
        enemies=(replace(bloater, fuse_ticks_remaining=1),),
        spawn_warnings=(),
        spawn_queue=(EnemyKind.CRAWLER,),
        spawn_timer_ticks=10_000,
        projectiles=(),
    )


def session_from(snapshot: GameSnapshot) -> GameSession:
    """Install a focused snapshot, then advance only through GameSession.step."""
    session = GameSession()
    session._snapshot = snapshot
    return session


def move_players(
    session: GameSession,
    guard_target: Vec2,
    engineer_target: Vec2,
    *,
    max_ticks: int = 400,
) -> None:
    for _ in range(max_ticks):
        snapshot = session.snapshot
        guard_offset = guard_target - snapshot.guard.position
        engineer_offset = engineer_target - snapshot.engineer.position
        if guard_offset.length() <= 5.0 and engineer_offset.length() <= 5.0:
            return
        session.step(
            InputFrame(
                guard=PlayerInput(
                    move=(
                        guard_offset.normalized()
                        if guard_offset.length() > 5.0
                        else Vec2()
                    )
                ),
                engineer=PlayerInput(
                    move=(
                        engineer_offset.normalized()
                        if engineer_offset.length() > 5.0
                        else Vec2()
                    )
                ),
            )
        )
    raise AssertionError("players did not reach their requested positions")


def test_bloater_appears_in_wave_three_with_its_spec_stats_and_locks_the_nearest_target() -> None:
    session = start_wave_three()
    bloater = wait_for_bloater(session)
    snapshot = session.snapshot

    assert bloater.kind is EnemyKind.BLOATER
    assert bloater.health == bloater.max_health == 64
    assert bloater.mode is EnemyMode.APPROACH
    guard_distance = (bloater.position - snapshot.guard.position).length()
    engineer_distance = (bloater.position - snapshot.engineer.position).length()
    generator_distance = (
        bloater.position - snapshot.generator.position
    ).length()
    assert engineer_distance < guard_distance
    assert engineer_distance < generator_distance
    assert bloater.target_kind is EnemyTargetKind.ENGINEER
    assert bloater.target is EnemyTargetKind.ENGINEER
    assert bloater.target_role is Role.ENGINEER

    position = bloater.position
    session.step()
    moved = first_bloater(session.snapshot)
    assert moved is not None
    assert moved.target_kind is EnemyTargetKind.ENGINEER
    assert (moved.position - position).length() == pytest.approx(65.0 / 60.0)


def test_bloater_keeps_its_target_when_another_player_later_becomes_closer() -> None:
    session = start_wave_three()
    wait_for_bloater(session)

    for _ in range(100):
        snapshot = session.snapshot
        bloater = first_bloater(snapshot)
        assert bloater is not None
        offset = bloater.position - snapshot.guard.position
        session.step(InputFrame(guard=PlayerInput(move=offset)))

    snapshot = session.snapshot
    bloater = first_bloater(snapshot)
    assert bloater is not None
    assert bloater.mode is EnemyMode.APPROACH
    assert bloaters_distance(bloater, snapshot.guard) < bloaters_distance(
        bloater, snapshot.engineer
    )
    assert bloater.target_kind is EnemyTargetKind.ENGINEER


def bloaters_distance(bloater: EnemySnapshot, player) -> float:
    return (bloater.position - player.position).length()


def test_bloater_keeps_its_lock_until_the_player_is_downed_and_then_reselects() -> None:
    session = start_wave_three()
    bloater = wait_for_bloater(session)
    assert bloater.target_kind is EnemyTargetKind.ENGINEER
    engineer_destination = Vec2(100.0, 650.0)

    for _ in range(3000):
        snapshot = session.snapshot
        if snapshot.engineer.downed:
            break
        current = first_bloater(snapshot)
        if current is not None:
            assert current.target_kind is EnemyTargetKind.ENGINEER

        crawlers = [
            enemy
            for enemy in snapshot.enemies
            if enemy.kind is EnemyKind.CRAWLER
        ]
        guard_move = Vec2()
        guard_attack = False
        if snapshot.guard.attack_cooldown_ticks <= 1 and crawlers:
            target = aim_guard(snapshot, only_kind=EnemyKind.CRAWLER)
            if target is not None:
                guard_move = target
                guard_attack = True
        if not guard_attack:
            offset = GENERATOR_POSITION - snapshot.guard.position
            if offset.length() > 5.0:
                guard_move = offset.normalized()

        engineer_offset = (
            engineer_destination - snapshot.engineer.position
        )
        engineer_move = (
            engineer_offset.normalized()
            if engineer_offset.length() > 5.0
            else Vec2()
        )
        session.step(
            InputFrame(
                guard=PlayerInput(
                    move=guard_move, attack_held=guard_attack
                ),
                engineer=PlayerInput(move=engineer_move),
            )
        )
    else:
        raise AssertionError("the engineer was not downed")

    if first_bloater(session.snapshot).target_kind is EnemyTargetKind.ENGINEER:
        session.step()

    snapshot = session.snapshot
    bloater = first_bloater(snapshot)
    assert bloater is not None
    assert bloater.mode is EnemyMode.APPROACH
    assert not snapshot.guard.downed
    generator_distance = (
        bloater.position - snapshot.generator.position
    ).length()
    guard_distance = (bloater.position - snapshot.guard.position).length()
    expected = (
        EnemyTargetKind.GUARD
        if guard_distance < generator_distance
        else EnemyTargetKind.GENERATOR
    )
    assert bloater.target_kind is expected
    assert bloater.target_kind is not EnemyTargetKind.ENGINEER


def test_bloater_stops_at_90_px_and_explodes_after_a_72_tick_fuse() -> None:
    session = start_wave_three()
    wait_for_bloater(session)
    events = []
    fuse_tick = None
    for _ in range(1000):
        result = session.step()
        events.extend(result.events)
        bloater = first_bloater(result.snapshot)
        if bloater is not None and bloater.mode is EnemyMode.FUSING:
            fuse_tick = result.snapshot.tick
            break
    assert fuse_tick is not None

    snapshot = session.snapshot
    bloater = first_bloater(snapshot)
    assert bloater is not None
    assert bloater.fuse_ticks_remaining == 72
    assert bloater.target_kind is EnemyTargetKind.ENGINEER
    assert (
        bloater.position - snapshot.engineer.position
    ).length() == pytest.approx(90.0)
    stopped = bloater.position

    for remaining in range(71, 0, -1):
        result = session.step()
        events.extend(result.events)
        bloater = first_bloater(result.snapshot)
        assert bloater is not None
        assert bloater.mode is EnemyMode.FUSING
        assert bloater.position == stopped
        assert bloater.fuse_ticks_remaining == remaining
        assert not any(
            isinstance(event, BloaterExploded) for event in result.events
        )

    result = session.step()
    events.extend(result.events)
    assert result.snapshot.tick - fuse_tick == 12 * 6
    assert first_bloater(result.snapshot) is None
    assert any(
        isinstance(event, BloaterExploded)
        and event.position == stopped
        for event in result.events
    )
    assert not any(
        isinstance(event, IntermissionStarted) for event in result.events
    )


def test_killing_a_fusing_bloater_before_its_fuse_ends_prevents_the_explosion() -> None:
    session = start_wave_three()
    wait_for_bloater(session)
    events = []
    killed_result = None

    for _ in range(2000):
        before = session.snapshot
        bloater = first_bloater(before)
        if bloater is None:
            break
        offset = bloater.position - before.guard.position
        distance = offset.length()
        fusing = bloater.mode is EnemyMode.FUSING
        move = (
            offset.normalized()
            if distance > 80.0 and not fusing
            else Vec2()
        )
        result = session.step(
            InputFrame(
                guard=PlayerInput(move=move, attack_held=fusing)
            )
        )
        events.extend(result.events)
        if any(
            isinstance(event, BloaterExploded) for event in result.events
        ):
            raise AssertionError("the bloater exploded before it was killed")
        if any(
            isinstance(event, EnemyDefeated)
            and event.enemy_id == bloater.enemy_id
            for event in result.events
        ):
            killed_result = result
            break

    assert killed_result is not None
    assert first_bloater(killed_result.snapshot) is None
    assert not any(
        isinstance(event, BloaterExploded) for event in events
    )

    defeated_ids = {
        event.enemy_id
        for event in killed_result.events
        if isinstance(event, EnemyDefeated)
    }
    kinds = {enemy.enemy_id: enemy.kind for enemy in before.enemies}
    rewards = {
        EnemyKind.CRAWLER: 3,
        EnemyKind.CHARGER: 8,
        EnemyKind.BLOATER: 6,
    }
    expected_reward = sum(
        rewards[kinds[enemy_id]] for enemy_id in defeated_ids
    )
    assert killed_result.snapshot.scrap - before.scrap == expected_reward
    assert sum(
        rewards[kinds[enemy_id]]
        for enemy_id in defeated_ids
        if kinds[enemy_id] is EnemyKind.BLOATER
    ) == 6

    for _ in range(100):
        result = session.step()
        assert not any(
            isinstance(event, BloaterExploded)
            for event in result.events
        )


def test_explosion_hurts_standing_players_generator_and_turrets_but_not_the_generator_twice() -> None:
    session = start_wave_three()
    move_players(session, Vec2(100.0, 650.0), Vec2(650.0, 370.0))
    wait_for_bloater(session)
    wait_for_fuse(session)
    assert session.snapshot.engineer.health == 110

    turret_position = Vec2(720.0, 430.0)
    placed = False
    for _ in range(40):
        snapshot = session.snapshot
        offset = turret_position - snapshot.engineer.position
        if offset.length() <= 2.0:
            result = session.step(
                InputFrame(
                    engineer=PlayerInput(place_turret_pressed=True)
                )
            )
            assert result.snapshot.turrets
            placed = True
            break
        session.step(
            InputFrame(engineer=PlayerInput(move=offset.normalized()))
        )
    assert placed

    before = session.snapshot
    for _ in range(200):
        before = session.snapshot
        result = session.step()
        if any(
            isinstance(event, BloaterExploded) for event in result.events
        ):
            break
    else:
        raise AssertionError("the bloater never exploded")

    after = result.snapshot
    assert any(
        isinstance(event, PlayerDamaged)
        and event.role is Role.ENGINEER
        and event.damage == 50
        for event in result.events
    )
    assert any(
        isinstance(event, GeneratorDamaged) and event.amount == 55
        for event in result.events
    )
    assert any(
        isinstance(event, TurretDamaged)
        and event.damage == 55
        and event.health == 65.0
        for event in result.events
    )
    assert after.engineer.health == before.engineer.health - 50
    assert after.generator.health == before.generator.health - 55
    assert after.turrets[0].health == before.turrets[0].health - 55


def test_guard_shield_blocks_the_blast_from_the_front_but_not_from_behind_or_without_raising_it() -> None:
    base = terminal_blast_snapshot()
    bloater = first_bloater(base)
    assert bloater is not None
    blast = bloater.position
    guard_position = blast + Vec2(80.0, 0.0)
    engineer_position = Vec2(100.0, 100.0)

    scenarios = (
        ("front", Vec2(-1.0, 0.0), True),
        ("behind", Vec2(1.0, 0.0), True),
        ("no_shield", Vec2(-1.0, 0.0), False),
    )
    results = {}
    for name, facing, shield_held in scenarios:
        guard = replace(
            base.guard,
            position=guard_position,
            facing=facing,
            health=base.guard.max_health,
            downed=False,
            shield_active=shield_held,
            shield_remaining_ticks=100 if shield_held else 0,
            shield_cooldown_ticks=0,
            invulnerable_ticks=0,
        )
        engineer = replace(
            base.engineer,
            position=engineer_position,
            health=base.engineer.max_health,
            downed=False,
        )
        snapshot = replace(
            base, guard=guard, engineer=engineer, turrets=()
        )
        session = session_from(snapshot)
        results[name] = session.step(
            InputFrame(
                guard=PlayerInput(shield_held=shield_held)
            )
        )

    front = results["front"]
    assert front.snapshot.guard.health == front.snapshot.guard.max_health
    assert any(
        isinstance(event, ShieldBlocked)
        and event.role is Role.GUARD
        for event in front.events
    )
    assert not any(
        isinstance(event, PlayerDamaged)
        and event.role is Role.GUARD
        for event in front.events
    )

    for name in ("behind", "no_shield"):
        result = results[name]
        assert result.snapshot.guard.health == 130
        assert any(
            isinstance(event, PlayerDamaged)
            and event.role is Role.GUARD
            and event.damage == 50
            for event in result.events
        )
        assert not any(
            isinstance(event, ShieldBlocked) for event in result.events
        )


def test_a_downed_player_inside_the_blast_takes_no_further_damage() -> None:
    base = terminal_blast_snapshot()
    bloater = first_bloater(base)
    assert bloater is not None
    blast = bloater.position
    engineer = replace(
        base.engineer,
        position=blast + Vec2(40.0, 0.0),
        health=0,
        downed=True,
        downed_remaining_ticks=200,
        revive_progress_ticks=0,
        invulnerable_ticks=0,
        shield_active=False,
        shield_remaining_ticks=0,
    )
    guard = replace(base.guard, position=Vec2(100.0, 100.0))
    session = session_from(
        replace(base, guard=guard, engineer=engineer, turrets=())
    )

    result = session.step()

    assert result.snapshot.engineer.health == 0
    assert result.snapshot.engineer.downed
    assert not any(
        isinstance(event, PlayerDamaged)
        and event.role is Role.ENGINEER
        for event in result.events
    )
    assert any(
        isinstance(event, BloaterExploded) for event in result.events
    )


def test_a_fusing_bloater_keeps_its_lock_even_if_its_target_is_downed() -> None:
    base = terminal_blast_snapshot()
    bloater = first_bloater(base)
    assert bloater is not None
    assert bloater.target_kind is EnemyTargetKind.ENGINEER
    blast = bloater.position
    engineer = replace(
        base.engineer,
        position=blast + Vec2(40.0, 0.0),
        health=0,
        downed=True,
        downed_remaining_ticks=200,
        revive_progress_ticks=0,
        invulnerable_ticks=0,
        shield_active=False,
        shield_remaining_ticks=0,
    )
    guard = replace(base.guard, position=Vec2(100.0, 100.0))
    snapshot = replace(
        base,
        guard=guard,
        engineer=engineer,
        enemies=(replace(bloater, fuse_ticks_remaining=5),),
        turrets=(),
    )
    session = session_from(snapshot)

    result = session.step()

    remaining = first_bloater(result.snapshot)
    assert remaining is not None
    assert remaining.mode is EnemyMode.FUSING
    assert remaining.target_kind is EnemyTargetKind.ENGINEER
    assert remaining.fuse_ticks_remaining == 4


def test_a_wreck_inside_the_blast_keeps_its_health_and_wreck_state() -> None:
    base = terminal_blast_snapshot()
    bloater = first_bloater(base)
    assert bloater is not None
    blast = bloater.position
    wreck = TurretSnapshot(
        turret_id=1,
        position=blast + Vec2(30.0, 0.0),
        radius=20.0,
        health=0.0,
        max_health=120,
        wreck=True,
    )
    guard = replace(base.guard, position=Vec2(100.0, 100.0))
    engineer = replace(base.engineer, position=Vec2(100.0, 100.0))
    session = session_from(
        replace(
            base,
            guard=guard,
            engineer=engineer,
            turrets=(wreck,),
        )
    )

    result = session.step()

    assert result.snapshot.turrets == (wreck,)
    assert not any(
        isinstance(event, (TurretDamaged, TurretDestroyed))
        for event in result.events
    )
    assert any(
        isinstance(event, BloaterExploded) for event in result.events
    )


def test_the_blast_hurts_no_other_monster_and_never_chain_explodes() -> None:
    base = terminal_blast_snapshot()
    bloater = first_bloater(base)
    assert bloater is not None
    blast = bloater.position
    crawler = EnemySnapshot(
        enemy_id=9001,
        kind=EnemyKind.CRAWLER,
        position=blast + Vec2(30.0, 0.0),
        radius=14.0,
        health=26,
        max_health=26,
    )
    second_bloater = replace(
        bloater,
        enemy_id=9002,
        position=blast + Vec2(-30.0, 0.0),
        health=64,
        max_health=64,
        mode=EnemyMode.FUSING,
        fuse_ticks_remaining=50,
        target_kind=EnemyTargetKind.GENERATOR,
    )
    guard = replace(base.guard, position=Vec2(100.0, 100.0))
    engineer = replace(base.engineer, position=Vec2(100.0, 100.0))
    session = session_from(
        replace(
            base,
            guard=guard,
            engineer=engineer,
            enemies=(bloater, crawler, second_bloater),
            turrets=(),
        )
    )

    result = session.step()

    assert sum(
        isinstance(event, BloaterExploded) for event in result.events
    ) == 1
    assert not any(
        isinstance(event, EnemyDefeated) for event in result.events
    )
    survivors = {enemy.enemy_id: enemy for enemy in result.snapshot.enemies}
    assert survivors[9001].health == 26
    assert survivors[9002].health == 64
    assert survivors[9002].mode is EnemyMode.FUSING
    assert survivors[9002].fuse_ticks_remaining == 49
