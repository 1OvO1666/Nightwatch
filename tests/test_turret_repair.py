import pytest

from nightwatch.core import (
    BossAppeared,
    EnemyKind,
    EnemyMode,
    GameSession,
    GeneratorDamaged,
    InputFrame,
    IntermissionStarted,
    Phase,
    PlacementFailure,
    PlayerDamaged,
    PlayerDowned,
    PlayerInput,
    PlayerReadyToggled,
    PulseFired,
    RepairStarted,
    RepairStopped,
    RepairTargetKind,
    Role,
    StepResult,
    TurretDamaged,
    TurretDestroyed,
    TurretFired,
    TurretPlaced,
    TurretPlacementRejected,
    TurretRestored,
    TurretSnapshot,
    Vec2,
)
from nightwatch.core.data import GENERATOR_POSITION, TURRET_SHOT_EFFECT_TICKS

from helpers import (
    down_guard_near_engineer,
    fight_at_generator_until,
    guard_fight_input,
    move_engineer_to,
    move_guard_to,
    position_guard_at_generator,
    start_session,
)


def place_turret(session: GameSession) -> StepResult:
    return session.step(InputFrame(engineer=PlayerInput(place_turret_pressed=True)))


def wait_for_first_turret_shot(
    session: GameSession,
) -> tuple[StepResult, TurretFired]:
    for _ in range(1400):
        result = session.step()
        for event in result.events:
            if isinstance(event, TurretFired):
                return result, event
    raise AssertionError("the turret never fired")


def test_engineer_presses_r_to_place_a_full_health_turret_at_their_feet_for_free() -> None:
    session = start_session()
    engineer_before = session.snapshot.engineer

    result = place_turret(session)
    snapshot = result.snapshot

    assert len(snapshot.turrets) == 1
    turret = snapshot.turrets[0]
    assert turret.position == engineer_before.position
    assert turret.health == turret.max_health == 120
    assert turret.wreck is False
    assert snapshot.scrap == 0
    assert snapshot.turret_cap == 1
    assert snapshot.placement_feedback is None
    assert TurretPlaced(turret.turret_id, turret.position) in result.events


def test_second_turret_is_rejected_at_the_base_cap_with_feedback() -> None:
    session = start_session()
    place_turret(session)
    before = session.snapshot

    result = place_turret(session)
    snapshot = result.snapshot

    assert len(snapshot.turrets) == 1
    assert snapshot.turrets == before.turrets
    assert snapshot.scrap == before.scrap
    assert TurretPlacementRejected(PlacementFailure.AT_CAP) in result.events
    assert snapshot.placement_feedback is not None
    assert snapshot.placement_feedback.failure is PlacementFailure.AT_CAP
    assert snapshot.placement_feedback.remaining_ticks > 0

    for _ in range(120):
        session.step()
        if session.snapshot.placement_feedback is None:
            break
    assert session.snapshot.placement_feedback is None


def test_turret_placement_is_rejected_when_it_would_leave_the_field() -> None:
    session = start_session()
    for _ in range(200):
        session.step(InputFrame(engineer=PlayerInput(move=Vec2(-1.0, 0.0))))
    assert session.snapshot.engineer.position.x == pytest.approx(session.snapshot.engineer.radius)

    result = place_turret(session)
    snapshot = result.snapshot

    assert snapshot.turrets == ()
    assert TurretPlacementRejected(PlacementFailure.ILLEGAL_POSITION) in result.events
    assert snapshot.placement_feedback is not None
    assert snapshot.placement_feedback.failure is PlacementFailure.ILLEGAL_POSITION


def test_turret_placement_is_rejected_when_it_would_overlap_the_generator() -> None:
    session = start_session()
    move_engineer_to(session, GENERATOR_POSITION)

    result = place_turret(session)
    snapshot = result.snapshot

    assert snapshot.turrets == ()
    assert TurretPlacementRejected(PlacementFailure.ILLEGAL_POSITION) in result.events
    assert snapshot.placement_feedback is not None
    assert snapshot.placement_feedback.failure is PlacementFailure.ILLEGAL_POSITION


def test_a_placed_turret_does_not_block_player_movement() -> None:
    session = start_session()
    place_turret(session)
    turret = session.snapshot.turrets[0]
    assert turret.position == session.snapshot.engineer.position

    start_x = session.snapshot.guard.position.x
    for _ in range(100):
        session.step(InputFrame(guard=PlayerInput(move=Vec2(1.0, 0.0))))
    snapshot = session.snapshot
    assert snapshot.guard.position.x == pytest.approx(start_x + 100 * 210.0 / 60.0)
    assert snapshot.guard.position.x > turret.position.x


def test_engineer_cannot_place_a_turret_while_channeling_a_revive() -> None:
    session = start_session()
    session = _wave_two_with_downed_guard_near_engineer()
    before = session.snapshot

    result = session.step(
        InputFrame(
            engineer=PlayerInput(
                interact_held=True,
                place_turret_pressed=True,
            )
        )
    )
    snapshot = result.snapshot

    assert snapshot.turrets == ()
    assert not any(isinstance(event, TurretPlaced) for event in result.events)
    assert snapshot.guard.revive_progress_ticks == before.guard.revive_progress_ticks + 1


def test_engineer_can_place_a_turret_during_the_intermission_without_spending_scrap() -> None:
    session = start_session()
    _clear_wave_one(session)
    assert session.snapshot.phase is Phase.INTERMISSION
    scrap_before = session.snapshot.scrap

    result = place_turret(session)
    snapshot = result.snapshot

    assert snapshot.phase is Phase.INTERMISSION
    assert len(snapshot.turrets) == 1
    assert snapshot.turrets[0].health == 120
    assert snapshot.scrap == scrap_before


def test_turret_fires_every_0_55_seconds_at_the_nearest_monster_in_range_for_20() -> None:
    session = start_session()
    place_turret(session)
    turret = session.snapshot.turrets[0]
    fires: list[tuple[int, TurretFired, object, object]] = []

    for _ in range(1400):
        before = session.snapshot
        result = session.step()
        for event in result.events:
            if isinstance(event, TurretFired):
                fires.append((result.snapshot.tick, event, before, result.snapshot))

    assert fires
    chosen = next(
        (
            entry
            for entry in fires
            if sum(
                1
                for enemy in entry[2].enemies
                if (enemy.position - turret.position).length() <= 320.0
            )
            >= 2
        ),
        None,
    )
    assert chosen is not None
    tick, event, before, after = chosen
    in_range = [
        enemy
        for enemy in before.enemies
        if (enemy.position - turret.position).length() <= 320.0
    ]
    nearest = min(
        in_range, key=lambda enemy: (enemy.position - turret.position).length()
    )
    assert event.target_id == nearest.enemy_id

    target_before = next(
        enemy for enemy in before.enemies if enemy.enemy_id == event.target_id
    )
    target_after = next(
        (
            enemy
            for enemy in after.enemies
            if enemy.enemy_id == event.target_id
        ),
        None,
    )
    if target_before.health <= 20:
        assert target_after is None
        assert after.scrap == before.scrap + 3
    else:
        assert target_after is not None
        assert target_after.health == target_before.health - 20
        assert after.scrap == before.scrap

    later_fire_ticks = [entry[0] for entry in fires if entry[0] > tick]
    assert later_fire_ticks
    assert later_fire_ticks[0] == tick + 33
    assert session.snapshot.guard.health == 180
    assert session.snapshot.engineer.health == 110


def test_a_turret_shot_leaves_a_fading_trace_from_turret_to_target() -> None:
    session = start_session()
    place_turret(session)
    assert session.snapshot.turret_shots == ()

    result, event = wait_for_first_turret_shot(session)
    shot = result.snapshot.turret_shots[-1]

    assert shot.turret_id == event.turret_id
    assert shot.position == event.position
    assert shot.target_position == event.target_position
    assert shot.remaining_ticks == TURRET_SHOT_EFFECT_TICKS

    remaining = []
    for _ in range(TURRET_SHOT_EFFECT_TICKS - 1):
        result = session.step()
        shots = result.snapshot.turret_shots
        assert len(shots) == 1
        remaining.append(shots[0].remaining_ticks)
    assert remaining == list(range(TURRET_SHOT_EFFECT_TICKS - 1, 0, -1))

    result = session.step()
    assert result.snapshot.turret_shots == ()


def test_a_paused_game_freezes_turret_shot_traces_and_escaping_clears_them() -> None:
    session = start_session()
    place_turret(session)
    result, _ = wait_for_first_turret_shot(session)
    shot = result.snapshot.turret_shots[-1]

    paused = session.step(InputFrame(pause_pressed=True)).snapshot
    assert paused.phase is Phase.PAUSED
    assert paused.turret_shots == (shot,)
    for _ in range(5):
        frozen = session.step().snapshot
    assert frozen.turret_shots == (shot,)

    resumed = session.step(InputFrame(pause_pressed=True)).snapshot
    assert resumed.phase is Phase.PLAYING
    assert resumed.turret_shots == (shot,)
    after = session.step().snapshot
    assert after.turret_shots[0].remaining_ticks == shot.remaining_ticks - 1

    session.step(InputFrame(pause_pressed=True))
    session.step(InputFrame(cancel_pressed=True))
    session.step(InputFrame(menu_next_pressed=True))
    title = session.step(InputFrame(confirm_pressed=True)).snapshot
    assert title.phase is Phase.TITLE
    assert title.turret_shots == ()


def test_a_single_turret_clears_wave_one_and_crawlers_never_damage_it() -> None:
    session = start_session()
    place_turret(session)
    events = []

    for _ in range(4000):
        result = session.step()
        events.extend(result.events)
        if result.snapshot.phase is not Phase.PLAYING:
            break

    snapshot = session.snapshot
    assert snapshot.phase is Phase.INTERMISSION
    assert snapshot.wave == 1
    assert snapshot.scrap == 24
    assert snapshot.turrets[0].health == 120
    assert snapshot.turrets[0].wreck is False
    assert snapshot.generator.health < snapshot.generator.max_health
    assert not any(isinstance(event, TurretDamaged) for event in events)
    boss_index = next(
        index
        for index, event in enumerate(events)
        if isinstance(event, BossAppeared)
    )
    assert not any(
        isinstance(event, PlayerDamaged) for event in events[:boss_index]
    )
    assert snapshot.guard.health <= snapshot.guard.max_health
    assert snapshot.engineer.health <= snapshot.engineer.max_health
    assert all(
        event.amount == 7
        for event in events
        if isinstance(event, GeneratorDamaged)
    )
    assert len([event for event in events if isinstance(event, TurretFired)]) >= 16


def test_chargers_target_a_working_turret_and_reduce_it_to_a_wreck_that_ignores_them() -> None:
    session = start_session()
    turret_id = _start_wave_two_with_turret_at_left(session).turret_id
    damage_events: list[TurretDamaged] = []
    events = []
    wreck = None
    inside_ids: set[int] = set()
    passed_through = False

    for _ in range(12000):
        result = _guard_fight_step(session)
        snapshot = result.snapshot
        events.extend(result.events)
        for event in result.events:
            if isinstance(event, TurretDamaged) and event.turret_id == turret_id:
                damage_events.append(event)
        if snapshot.turrets[0].wreck:
            if wreck is None:
                wreck = snapshot.turrets[0]
            for enemy in snapshot.enemies:
                if enemy.kind is not EnemyKind.CHARGER:
                    continue
                distance = (enemy.position - wreck.position).length()
                if enemy.mode is EnemyMode.DASHING and distance < wreck.radius:
                    inside_ids.add(enemy.enemy_id)
                elif enemy.enemy_id in inside_ids and distance > wreck.radius + 1.0:
                    passed_through = True
        if snapshot.phase is not Phase.PLAYING:
            break

    assert [event.damage for event in damage_events] == [55, 55, 55]
    assert [event.health for event in damage_events] == [65.0, 10.0, 0.0]
    destroyed_index = next(
        index
        for index, event in enumerate(events)
        if isinstance(event, TurretDestroyed) and event.turret_id == turret_id
    )
    assert not any(
        isinstance(event, TurretFired) and event.turret_id == turret_id
        for event in events[destroyed_index + 1 :]
    )

    snapshot = session.snapshot
    assert snapshot.phase is Phase.INTERMISSION
    assert snapshot.wave == 2
    assert snapshot.guard.health == snapshot.guard.max_health == 180
    assert snapshot.engineer.health == snapshot.engineer.max_health == 110
    assert snapshot.generator.health < snapshot.generator.max_health
    assert len(snapshot.turrets) == 1
    turret = snapshot.turrets[0]
    assert turret.wreck is True
    assert turret.health == 0
    assert snapshot.turret_cap == 1
    assert passed_through

    result = place_turret(session)
    assert len(result.snapshot.turrets) == 1
    assert TurretPlacementRejected(PlacementFailure.AT_CAP) in result.events


def test_a_wreck_can_be_repaired_partially_and_only_returns_to_service_at_full_health() -> None:
    session = start_session()
    _start_wave_two_with_turret_at_left(session)
    for _ in range(12000):
        result = _guard_fight_step(session)
        if result.snapshot.phase is not Phase.PLAYING:
            break

    snapshot = session.snapshot
    assert snapshot.phase is Phase.INTERMISSION
    assert snapshot.turrets[0].wreck is True
    assert snapshot.turrets[0].health == 0
    assert snapshot.generator.health < snapshot.generator.max_health
    generator_health = snapshot.generator.health
    turret = snapshot.turrets[0]

    move_engineer_to(
        session, Vec2(turret.position.x + 90.0, turret.position.y)
    )
    for _ in range(15):
        result = session.step(InputFrame(engineer=PlayerInput(interact_held=True)))
        assert not any(isinstance(e, RepairStarted) for e in result.events)
    assert session.snapshot.turrets[0].health == 0
    assert session.snapshot.engineer.repair_channel is None

    move_engineer_to(
        session, Vec2(turret.position.x + 60.0, turret.position.y)
    )
    events = []
    for _ in range(34):
        result = session.step(InputFrame(engineer=PlayerInput(interact_held=True)))
        events.extend(result.events)
    snapshot = session.snapshot
    assert snapshot.turrets[0].health == pytest.approx(15.0)
    assert snapshot.turrets[0].wreck is True
    assert snapshot.engineer.repair_channel is not None
    assert snapshot.engineer.repair_channel.kind is RepairTargetKind.TURRET
    assert snapshot.engineer.repair_channel.turret_id == turret.turret_id
    assert snapshot.engineer.repair_channel.ticks == 20
    assert any(
        isinstance(event, RepairStarted)
        and event.kind is RepairTargetKind.TURRET
        and event.turret_id == turret.turret_id
        for event in events
    )

    result = session.step()
    assert session.snapshot.turrets[0].health == pytest.approx(15.0)
    assert session.snapshot.turrets[0].wreck is True
    assert session.snapshot.engineer.repair_channel is None
    assert any(isinstance(event, RepairStopped) for event in result.events)
    for _ in range(5):
        session.step()
    assert session.snapshot.turrets[0].health == pytest.approx(15.0)

    events = []
    for _ in range(154):
        result = session.step(InputFrame(engineer=PlayerInput(interact_held=True)))
        events.extend(result.events)
    snapshot = session.snapshot
    turret = snapshot.turrets[0]
    assert turret.health == 120
    assert turret.wreck is False
    assert any(
        isinstance(event, TurretRestored) and event.turret_id == turret.turret_id
        for event in events
    )
    assert snapshot.engineer.repair_channel is None

    result = place_turret(session)
    assert len(result.snapshot.turrets) == 1
    assert TurretPlacementRejected(PlacementFailure.AT_CAP) in result.events

    move_engineer_to(session, Vec2(900.0, 500.0))
    result = session.step(
        InputFrame(
            guard=PlayerInput(attack_pressed=True),
            engineer=PlayerInput(attack_pressed=True),
        )
    )
    assert result.snapshot.phase is Phase.PLAYING
    assert result.snapshot.wave == 3
    assert result.snapshot.generator.health == pytest.approx(generator_health)
    assert result.snapshot.turrets[0].wreck is False
    assert result.snapshot.turrets[0].health == 120

    fired = False
    damaged_again: list[TurretDamaged] = []
    for _ in range(12000):
        result = _guard_fight_step(session)
        for event in result.events:
            if isinstance(event, TurretFired) and event.turret_id == turret.turret_id:
                fired = True
            if isinstance(event, TurretDamaged) and event.turret_id == turret.turret_id:
                damaged_again.append(event)
        if fired and damaged_again:
            break
        if result.snapshot.phase is not Phase.PLAYING:
            break
    assert fired
    assert damaged_again
    assert damaged_again[0].damage == 55
    assert damaged_again[0].health == 65.0


def test_engineer_repairs_the_generator_at_45_hp_per_second_in_the_intermission() -> None:
    session = start_session()
    _damage_generator_and_clear_wave_one(session, 700)
    assert session.snapshot.phase is Phase.INTERMISSION
    assert session.snapshot.generator.health < 700

    before_guard_attempt = session.snapshot.generator.health
    for _ in range(15):
        result = session.step(InputFrame(guard=PlayerInput(interact_held=True)))
        assert not any(isinstance(e, RepairStarted) for e in result.events)
    assert session.snapshot.generator.health == pytest.approx(before_guard_attempt)

    move_engineer_to(session, Vec2(580.0, 360.0))
    start_health = session.snapshot.generator.health
    events = []
    # E must be held for 0.25 s next to the generator before repairing starts;
    # releasing sooner would open the upgrade catalogue instead.
    for tick in range(15):
        result = session.step(
            InputFrame(
                engineer=PlayerInput(
                    interact_held=True,
                    interact_pressed=(tick == 0),
                )
            )
        )
        events.extend(result.events)
    assert not session.snapshot.catalogue_open
    assert result.snapshot.generator.health == pytest.approx(
        start_health + 45.0 / 60.0
    )
    repair_start_health = result.snapshot.generator.health
    for _ in range(60):
        result = session.step(InputFrame(engineer=PlayerInput(interact_held=True)))
        events.extend(result.events)
    snapshot = session.snapshot
    assert snapshot.generator.health == pytest.approx(
        repair_start_health + 45.0
    )
    assert snapshot.engineer.repair_channel is not None
    assert snapshot.engineer.repair_channel.kind is RepairTargetKind.GENERATOR
    assert snapshot.engineer.repair_channel.ticks == 61
    assert any(isinstance(e, RepairStarted) for e in events)

    stopped_health = snapshot.generator.health
    result = session.step(
        InputFrame(
            engineer=PlayerInput(move=Vec2(-1.0, 0.0), interact_held=True)
        )
    )
    assert session.snapshot.engineer.repair_channel is None
    assert session.snapshot.generator.health == pytest.approx(stopped_health)
    assert result.snapshot.engineer.position.x < 580.0
    assert any(isinstance(e, RepairStopped) for e in result.events)
    result = session.step(
        InputFrame(engineer=PlayerInput(interact_released=True))
    )
    assert result.snapshot.catalogue_open is False
    for _ in range(5):
        session.step()
    assert session.snapshot.generator.health == pytest.approx(stopped_health)

    move_engineer_to(session, Vec2(760.0, 360.0))
    out_of_range_health = session.snapshot.generator.health
    for _ in range(15):
        result = session.step(InputFrame(engineer=PlayerInput(interact_held=True)))
        assert not any(isinstance(e, RepairStarted) for e in result.events)
    assert session.snapshot.engineer.repair_channel is None
    assert session.snapshot.generator.health == pytest.approx(out_of_range_health)

    move_engineer_to(session, Vec2(580.0, 360.0))
    events = []
    for tick in range(15):
        result = session.step(
            InputFrame(
                engineer=PlayerInput(
                    interact_held=True,
                    interact_pressed=(tick == 0),
                )
            )
        )
        events.extend(result.events)
    assert session.snapshot.engineer.repair_channel is not None
    before_actions = session.snapshot.generator.health
    for _ in range(10):
        result = session.step(
            InputFrame(
                engineer=PlayerInput(
                    interact_held=True,
                    attack_held=True,
                )
            )
        )
        events.extend(result.events)
    snapshot = session.snapshot
    assert snapshot.generator.health == pytest.approx(
        before_actions + 10 * 45.0 / 60.0
    )
    assert snapshot.projectiles == ()
    assert not any(isinstance(e, PulseFired) for e in events)
    assert snapshot.engineer.repair_channel is not None

    result = session.step(
        InputFrame(
            engineer=PlayerInput(
                interact_held=True,
                place_turret_pressed=True,
            )
        )
    )
    assert result.snapshot.turrets == ()
    assert not any(isinstance(e, TurretPlaced) for e in result.events)
    assert result.snapshot.engineer.repair_channel is not None

    result = session.step(
        InputFrame(
            engineer=PlayerInput(
                interact_held=True,
                attack_pressed=True,
            )
        )
    )
    assert result.snapshot.engineer.ready is True
    assert result.snapshot.engineer.repair_channel is not None
    assert any(
        isinstance(e, PlayerReadyToggled) and e.role is Role.ENGINEER
        for e in result.events
    )
    assert result.snapshot.guard.ready is False


def test_repair_continues_when_the_engineer_is_hit_and_stops_when_downed() -> None:
    session = start_session()
    _damage_generator_and_clear_wave_one(session, 500)
    move_engineer_to(session, Vec2(580.0, 360.0))
    move_guard_to(session, Vec2(1150.0, 360.0))
    result = session.step(
        InputFrame(
            guard=PlayerInput(attack_pressed=True),
            engineer=PlayerInput(attack_pressed=True),
        )
    )
    assert result.snapshot.phase is Phase.PLAYING
    assert result.snapshot.wave == 2

    hit_channel_ticks = None
    max_channel_ticks = 0
    for _ in range(4000):
        result = session.step(InputFrame(engineer=PlayerInput(interact_held=True)))
        snapshot = result.snapshot
        if snapshot.engineer.repair_channel is not None:
            max_channel_ticks = max(
                max_channel_ticks, snapshot.engineer.repair_channel.ticks
            )
        if hit_channel_ticks is None and snapshot.engineer.health == 55:
            assert not snapshot.engineer.downed
            assert snapshot.engineer.repair_channel is not None
            assert snapshot.engineer.repair_channel.kind is RepairTargetKind.GENERATOR
            assert any(
                isinstance(e, PlayerDamaged) and e.role is Role.ENGINEER
                for e in result.events
            )
            assert not any(isinstance(e, RepairStopped) for e in result.events)
            hit_channel_ticks = snapshot.engineer.repair_channel.ticks
        if snapshot.engineer.downed:
            assert snapshot.engineer.health == 0
            assert snapshot.engineer.repair_channel is None
            assert any(isinstance(e, RepairStopped) for e in result.events)
            break
        if snapshot.phase is not Phase.PLAYING:
            break
    assert hit_channel_ticks is not None
    assert max_channel_ticks > hit_channel_ticks

    events = []
    for _ in range(10):
        result = session.step(
            InputFrame(
                engineer=PlayerInput(
                    interact_held=True,
                    place_turret_pressed=True,
                )
            )
        )
        events.extend(result.events)
    assert session.snapshot.engineer.repair_channel is None
    assert session.snapshot.turrets == ()
    assert not any(isinstance(e, RepairStarted) for e in events)
    assert not any(isinstance(e, TurretPlaced) for e in events)


def test_a_downed_teammate_within_70_pixels_takes_priority_over_repair() -> None:
    session = start_session()
    _damage_generator_and_clear_wave_one(session, 700)
    move_engineer_to(session, Vec2(580.0, 360.0))
    move_guard_to(session, Vec2(540.0, 360.0))
    assert (
        session.snapshot.guard.position - session.snapshot.engineer.position
    ).length() <= 70.0
    result = session.step(
        InputFrame(
            guard=PlayerInput(attack_pressed=True),
            engineer=PlayerInput(attack_pressed=True),
        )
    )
    assert result.snapshot.phase is Phase.PLAYING
    assert result.snapshot.wave == 2

    events = []
    for _ in range(4000):
        result = session.step(InputFrame(engineer=PlayerInput(interact_held=True)))
        events.extend(result.events)
        snapshot = result.snapshot
        if (
            snapshot.guard.downed
            and snapshot.guard.revive_progress_ticks >= 2
            and snapshot.generator.health < snapshot.generator.max_health
        ):
            break
        if snapshot.phase is not Phase.PLAYING:
            break

    snapshot = session.snapshot
    assert snapshot.phase is Phase.PLAYING
    assert snapshot.guard.downed
    assert snapshot.guard.revive_progress_ticks >= 2
    assert snapshot.engineer.repair_channel is None
    assert (
        snapshot.engineer.position - snapshot.guard.position
    ).length() <= 70.0
    assert (
        snapshot.engineer.position - snapshot.generator.position
    ).length() <= 96.0
    assert snapshot.generator.health < snapshot.generator.max_health
    downed_index = next(
        index
        for index, event in enumerate(events)
        if isinstance(event, PlayerDowned) and event.role is Role.GUARD
    )
    assert not any(
        isinstance(event, RepairStarted) for event in events[downed_index + 1 :]
    )


def test_generator_destroyed_while_being_repaired_still_loses_immediately() -> None:
    session = start_session()
    for _ in range(4000):
        result = session.step()
        if result.snapshot.generator.health <= 350:
            break
    else:
        raise AssertionError("the generator was not damaged enough")
    assert session.snapshot.phase is Phase.PLAYING

    move_engineer_to(session, Vec2(580.0, 360.0))
    for _ in range(4000):
        result = session.step(InputFrame(engineer=PlayerInput(interact_held=True)))
        if result.snapshot.phase is not Phase.PLAYING:
            break

    snapshot = session.snapshot
    assert snapshot.phase is Phase.DEFEAT
    assert snapshot.generator.health == 0
    assert snapshot.engineer.repair_channel is None


def test_clearing_a_wave_ends_the_active_repair_channel_without_auto_repairing() -> None:
    session = start_session()
    for _ in range(4000):
        result = session.step()
        if result.snapshot.generator.health <= 300:
            break
    else:
        raise AssertionError("the generator was not damaged enough")
    assert session.snapshot.phase is Phase.PLAYING

    move_engineer_to(session, Vec2(580.0, 360.0))
    result = None
    for _ in range(20000):
        before = session.snapshot
        result = session.step(
            InputFrame(
                guard=guard_fight_input(before),
                engineer=PlayerInput(interact_held=True),
            )
        )
        if result.snapshot.phase is not Phase.PLAYING:
            break

    assert result is not None
    snapshot = result.snapshot
    assert snapshot.phase is Phase.INTERMISSION
    assert before.engineer.repair_channel is not None
    assert snapshot.engineer.repair_channel is None
    assert any(
        isinstance(event, RepairStopped)
        and event.kind is RepairTargetKind.GENERATOR
        for event in result.events
    )
    assert any(isinstance(event, IntermissionStarted) for event in result.events)
    assert snapshot.generator.health < snapshot.generator.max_health


def test_partially_repaired_wreck_keeps_its_health_into_the_next_wave() -> None:
    session = start_session()
    _start_wave_two_with_turret_at_left(session)
    for _ in range(12000):
        result = _guard_fight_step(session)
        if result.snapshot.phase is not Phase.PLAYING:
            break
    snapshot = session.snapshot
    assert snapshot.phase is Phase.INTERMISSION
    turret = snapshot.turrets[0]
    assert turret.wreck is True
    assert turret.health == 0

    move_engineer_to(session, Vec2(turret.position.x, turret.position.y + 60.0))
    for _ in range(34):
        result = session.step(InputFrame(engineer=PlayerInput(interact_held=True)))
    assert result.snapshot.turrets[0].health == pytest.approx(15.0)
    assert result.snapshot.turrets[0].wreck is True
    assert result.snapshot.engineer.repair_channel is not None
    generator_health = result.snapshot.generator.health

    result = session.step(
        InputFrame(
            guard=PlayerInput(attack_pressed=True),
            engineer=PlayerInput(attack_pressed=True),
        )
    )
    snapshot = result.snapshot
    assert snapshot.phase is Phase.PLAYING
    assert snapshot.wave == 3
    assert snapshot.turrets[0].health == pytest.approx(15.0)
    assert snapshot.turrets[0].wreck is True
    assert snapshot.engineer.repair_channel is None
    assert snapshot.generator.health == pytest.approx(generator_health)


# ---------------------------------------------------------------------------
# Helpers that play into wave two using the existing session-level loop.
# ---------------------------------------------------------------------------


def _clear_wave_one(session: GameSession) -> None:
    position_guard_at_generator(session)
    fight_at_generator_until(
        session, lambda snapshot: snapshot.phase is Phase.INTERMISSION
    )


def _wave_two_with_downed_guard_near_engineer() -> GameSession:
    session = start_session()
    down_guard_near_engineer(session)
    return session


def _guard_fight_step(
    session: GameSession, engineer_input: PlayerInput | None = None
) -> StepResult:
    if session.snapshot.hex_choice is not None:
        return session.step(InputFrame(cancel_pressed=True))
    return session.step(
        InputFrame(
            guard=guard_fight_input(session.snapshot),
            engineer=engineer_input or PlayerInput(),
        )
    )


def _damage_generator_and_clear_wave_one(
    session: GameSession, target_health: float
) -> None:
    for _ in range(4000):
        result = session.step()
        if result.snapshot.generator.health <= target_health:
            break
    else:
        raise AssertionError("the generator was not damaged enough")
    for _ in range(20000):
        result = _guard_fight_step(session)
        if result.snapshot.phase is Phase.INTERMISSION:
            return
    raise AssertionError("wave one was not cleared")


def _start_wave_two_with_turret_at_left(session: GameSession) -> TurretSnapshot:
    _clear_wave_one(session)
    move_engineer_to(session, Vec2(200.0, 360.0))
    place_turret(session)
    move_engineer_to(session, Vec2(900.0, 500.0))
    result = session.step(
        InputFrame(
            guard=PlayerInput(attack_pressed=True),
            engineer=PlayerInput(attack_pressed=True),
        )
    )
    assert result.snapshot.phase is Phase.PLAYING
    assert result.snapshot.wave == 2
    return result.snapshot.turrets[0]
