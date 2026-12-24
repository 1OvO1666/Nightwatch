from dataclasses import replace
import math

import pytest

from nightwatch.core import (
    EnemyDefeated,
    EnemyKind,
    EnemyMode,
    FIELD_HEIGHT,
    FIELD_WIDTH,
    GameLost,
    GameSession,
    GameStarted,
    GameWon,
    GeneratorDamaged,
    GuardSlashed,
    InputFrame,
    IntermissionStarted,
    Phase,
    PlayerInput,
    PlayerDamaged,
    PlayerRevived,
    PlayerReadyToggled,
    PulseFired,
    PulseHit,
    ReturnedToTitle,
    Role,
    ShieldBlocked,
    Vec2,
    WaveStarted,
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


def wait_for_all_crawlers_to_stop_at_the_generator(
    session: GameSession, count: int
) -> None:
    for _ in range(2000):
        snapshot = session.snapshot
        if (
            snapshot.pending_spawns == 0
            and not snapshot.spawn_warnings
            and len(snapshot.enemies) == count
            and all(
                abs(
                    math.hypot(
                        enemy.position.x - snapshot.generator.position.x,
                        enemy.position.y - snapshot.generator.position.y,
                    )
                    - (snapshot.generator.radius + enemy.radius)
                )
                < 1e-6
                for enemy in snapshot.enemies
            )
        ):
            return
        session.step()
    raise AssertionError("crawlers did not all reach the generator")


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


def fight_at_generator_until(
    session: GameSession, predicate, *, max_ticks: int = 20000
) -> None:
    center = GENERATOR_POSITION

    for _ in range(max_ticks):
        snapshot = session.snapshot
        if predicate(snapshot):
            return
        move = Vec2()
        attack = False
        if snapshot.guard.attack_cooldown_ticks <= 1 and snapshot.enemies:
            target = aim_guard(snapshot)
            if target is not None:
                move = target
                attack = True
        if not attack:
            offset = center - snapshot.guard.position
            if offset.length() > 1e-6:
                move = offset.normalized()
        session.step(InputFrame(guard=PlayerInput(move=move, attack_held=attack)))
    raise AssertionError("the fight did not reach the expected state")


def test_enter_starts_wave_one_with_a_crawler_spawn_warning() -> None:
    session = start_session()
    snapshot = session.snapshot

    assert snapshot.wave == 1
    assert snapshot.wave_count == 10
    assert snapshot.enemies == ()
    assert len(snapshot.spawn_warnings) == 1

    warning = snapshot.spawn_warnings[0]
    assert warning.kind is EnemyKind.CRAWLER
    assert warning.remaining_ticks == 60
    assert (
        warning.position.x < 0
        or warning.position.x > FIELD_WIDTH
        or warning.position.y < 0
        or warning.position.y > FIELD_HEIGHT
    )


def test_every_warning_expires_before_a_crawler_enters_from_outside_the_field() -> None:
    session = start_session()
    first_warning = session.snapshot.spawn_warnings[0]

    for _ in range(first_warning.remaining_ticks - 1):
        session.step()

    assert session.snapshot.enemies == ()
    assert any(
        warning.warning_id == first_warning.warning_id
        for warning in session.snapshot.spawn_warnings
    )

    session.step()
    snapshot = session.snapshot
    crawler = next(enemy for enemy in snapshot.enemies if enemy.enemy_id == 1)

    assert crawler.kind is EnemyKind.CRAWLER
    assert crawler.health == crawler.max_health == 26
    assert (
        crawler.position.x < 0
        or crawler.position.x > FIELD_WIDTH
        or crawler.position.y < 0
        or crawler.position.y > FIELD_HEIGHT
    )
    assert snapshot.spawn_warnings == ()
    for _ in range(200):
        session.step()
        if session.snapshot.spawn_warnings:
            break
    assert len(session.snapshot.spawn_warnings) == 1
    assert (
        session.snapshot.spawn_warnings[0].warning_id
        != first_warning.warning_id
    )


def test_crawler_walks_to_the_generator_stops_and_hits_it_for_seven_every_45_ticks() -> None:
    session = start_session()

    while session.snapshot.generator.health == 1000:
        session.step()
        assert session.snapshot.tick < 1000

    first_hit = session.snapshot
    crawler = next(enemy for enemy in first_hit.enemies if enemy.enemy_id == 1)
    stop_distance = first_hit.generator.radius + crawler.radius

    assert first_hit.generator.health == 993
    assert math.hypot(
        crawler.position.x - first_hit.generator.position.x,
        crawler.position.y - first_hit.generator.position.y,
    ) == pytest.approx(stop_distance)
    assert crawler.attack_cooldown_ticks == 45

    first_hit_tick = first_hit.tick
    stopped_at = crawler.position
    for _ in range(44):
        session.step()

    assert session.snapshot.generator.health == 993
    assert session.snapshot.tick == first_hit_tick + 44
    assert next(
        enemy for enemy in session.snapshot.enemies if enemy.enemy_id == 1
    ).position == stopped_at

    session.step()
    assert session.snapshot.tick == first_hit_tick + 45
    assert session.snapshot.generator.health == 986


def test_guard_holds_space_to_slash_on_a_0_46_second_cooldown() -> None:
    session = start_session()
    slash_ticks: list[int] = []

    for _ in range(120):
        session.step(InputFrame(guard=PlayerInput(attack_held=True)))
        if any(isinstance(event, GuardSlashed) for event in session.events):
            slash_ticks.append(session.snapshot.tick)

    assert slash_ticks == [1, 29, 57, 85, 113]


def test_guard_slash_hits_every_crawler_in_its_facing_cone_within_92_pixels() -> None:
    session = start_session()
    for _ in range(46):
        session.step(InputFrame(guard=PlayerInput(move=Vec2(0.0, -1.0))))
    for _ in range(29):
        session.step(InputFrame(guard=PlayerInput(move=Vec2(1.0, 0.0))))

    wait_for_all_crawlers_to_stop_at_the_generator(session, 8)
    before = session.snapshot
    assert before.guard.facing == Vec2(1.0, 0.0)
    assert before.scrap == 0

    result = session.step(InputFrame(guard=PlayerInput(attack_pressed=True)))
    after = result.snapshot
    remaining_ids = {enemy.enemy_id for enemy in after.enemies}

    assert remaining_ids == {2, 4, 5, 6, 7, 8}
    assert after.scrap == 6
    assert sum(isinstance(event, GuardSlashed) for event in result.events) == 1
    assert len([event for event in result.events if isinstance(event, EnemyDefeated)]) == 2


def test_engineer_holds_enter_to_fire_a_single_pulse_every_0_36_seconds() -> None:
    session = start_session()
    fired_ticks: list[int] = []

    for _ in range(70):
        session.step(InputFrame(engineer=PlayerInput(attack_held=True)))
        if any(isinstance(event, PulseFired) for event in session.events):
            fired_ticks.append(session.snapshot.tick)

    assert fired_ticks == [1, 23, 45, 67]


def test_engineer_pulse_travels_at_760_pixels_per_second_and_expires_at_520() -> None:
    session = start_session()
    result = session.step(InputFrame(engineer=PlayerInput(attack_pressed=True)))
    projectile = result.snapshot.projectiles[0]
    step = 760.0 / 60.0

    assert projectile.direction == Vec2(0.0, 1.0)
    assert projectile.position.y - 520.0 == pytest.approx(step)
    assert projectile.remaining_distance == pytest.approx(520.0 - step)

    result = session.step()
    moved = result.snapshot.projectiles[0]
    assert moved.position.y - projectile.position.y == pytest.approx(step)
    last = moved

    for _ in range(100):
        result = session.step()
        if not result.snapshot.projectiles:
            break
        last = result.snapshot.projectiles[0]

    assert result.snapshot.projectiles == ()
    distance = last.position.y - 520.0
    assert distance < 520.0
    assert 520.0 - distance <= step + 1e-9


def test_engineer_pulse_hits_only_the_first_crawler_for_14_and_never_pierces() -> None:
    session = start_session()
    for _ in range(37):
        session.step(InputFrame(engineer=PlayerInput(move=Vec2(0.0, -1.0))))
    for _ in range(78):
        session.step(InputFrame(engineer=PlayerInput(move=Vec2(-1.0, 0.0))))
    session.step(InputFrame(engineer=PlayerInput(move=Vec2(1.0, 0.0))))

    wait_for_all_crawlers_to_stop_at_the_generator(session, 8)
    assert session.snapshot.engineer.facing == Vec2(1.0, 0.0)

    result = session.step(InputFrame(engineer=PlayerInput(attack_pressed=True)))
    events = list(result.events)
    while result.snapshot.projectiles:
        result = session.step()
        events.extend(result.events)

    snapshot = result.snapshot
    hit_target = next(enemy for enemy in snapshot.enemies if enemy.enemy_id == 2)
    assert hit_target.health == 12
    assert all(
        enemy.health == 26 for enemy in snapshot.enemies if enemy.enemy_id != 2
    )
    assert snapshot.scrap == 0
    assert any(isinstance(event, PulseHit) for event in events)

    while session.snapshot.engineer.attack_cooldown_ticks > 0:
        session.step()

    result = session.step(InputFrame(engineer=PlayerInput(attack_pressed=True)))
    events = list(result.events)
    while result.snapshot.projectiles:
        result = session.step()
        events.extend(result.events)

    snapshot = result.snapshot
    assert all(enemy.enemy_id != 2 for enemy in snapshot.enemies)
    assert all(enemy.health == 26 for enemy in snapshot.enemies)
    assert snapshot.scrap == 3
    assert any(isinstance(event, PulseHit) for event in events)


def test_clearing_wave_one_enters_an_intermission_with_no_countdown() -> None:
    session = start_session()
    position_guard_at_generator(session)
    fight_at_generator_until(
        session, lambda snapshot: snapshot.phase is Phase.INTERMISSION
    )
    snapshot = session.snapshot

    assert snapshot.phase is Phase.INTERMISSION
    assert snapshot.wave == 1
    assert snapshot.scrap == 24
    assert snapshot.enemies == ()
    assert snapshot.spawn_warnings == ()
    assert snapshot.projectiles == ()
    assert snapshot.pending_spawns == 0
    assert not snapshot.guard.ready
    assert not snapshot.engineer.ready
    assert snapshot.generator.health > 0

    generator_health = snapshot.generator.health
    tick = snapshot.tick
    for _ in range(600):
        session.step()

    waited = session.snapshot
    assert waited.phase is Phase.INTERMISSION
    assert waited.wave == 1
    assert waited.tick == tick + 600
    assert waited.generator.health == generator_health
    assert waited.enemies == ()
    assert waited.spawn_warnings == ()
    assert waited.scrap == 24


def test_a_kill_before_every_planned_crawler_has_spawned_does_not_clear_the_wave() -> None:
    session = start_session()
    position_guard_at_generator(session)
    fight_at_generator_until(session, lambda snapshot: snapshot.scrap > 0)

    early = session.snapshot
    assert early.phase is Phase.PLAYING
    assert early.scrap > 0
    assert early.pending_spawns > 0 or early.spawn_warnings

    fight_at_generator_until(
        session, lambda snapshot: snapshot.phase is Phase.INTERMISSION
    )
    assert session.snapshot.phase is Phase.INTERMISSION
    assert session.snapshot.scrap == 24


def test_players_toggle_their_own_ready_and_both_ready_starts_the_next_wave() -> None:
    session = start_session()
    position_guard_at_generator(session)
    fight_at_generator_until(
        session, lambda snapshot: snapshot.phase is Phase.INTERMISSION
    )

    for _ in range(10):
        session.step(InputFrame(guard=PlayerInput(attack_held=True)))
    assert not session.snapshot.guard.ready

    result = session.step(InputFrame(guard=PlayerInput(attack_pressed=True)))
    assert result.snapshot.phase is Phase.INTERMISSION
    assert result.snapshot.guard.ready
    assert not result.snapshot.engineer.ready
    assert any(
        isinstance(event, PlayerReadyToggled) and event.ready is True
        for event in result.events
    )

    result = session.step(InputFrame(guard=PlayerInput(attack_pressed=True)))
    assert not result.snapshot.guard.ready

    result = session.step(InputFrame(engineer=PlayerInput(attack_pressed=True)))
    assert result.snapshot.phase is Phase.INTERMISSION
    assert not result.snapshot.guard.ready
    assert result.snapshot.engineer.ready

    result = session.step(InputFrame(guard=PlayerInput(attack_pressed=True)))
    snapshot = result.snapshot
    assert snapshot.phase is Phase.PLAYING
    assert snapshot.wave == 2
    assert not snapshot.guard.ready
    assert not snapshot.engineer.ready
    assert snapshot.pending_spawns == 11
    assert len(snapshot.spawn_warnings) == 1
    assert any(isinstance(event, WaveStarted) and event.wave == 2 for event in result.events)


def test_pause_freezes_the_intermission_and_resumes_it_with_p() -> None:
    session = start_session()
    position_guard_at_generator(session)
    fight_at_generator_until(
        session, lambda snapshot: snapshot.phase is Phase.INTERMISSION
    )
    before_pause = session.snapshot

    paused = session.step(InputFrame(pause_pressed=True)).snapshot
    assert paused.phase is Phase.PAUSED
    assert paused.tick == before_pause.tick
    assert paused.guard == before_pause.guard
    assert paused.engineer == before_pause.engineer

    for _ in range(30):
        frozen = session.step(InputFrame(guard=PlayerInput(move=Vec2(1.0, 0.0))))
        assert frozen.snapshot == paused

    resumed = session.step(InputFrame(pause_pressed=True)).snapshot
    assert resumed.phase is Phase.INTERMISSION
    assert resumed.tick == before_pause.tick
    assert resumed.guard == before_pause.guard
    assert resumed.engineer == before_pause.engineer


def test_generator_reaching_zero_immediately_loses_and_enter_starts_a_fresh_game() -> None:
    session = start_session()
    events = []

    for _ in range(3000):
        result = session.step()
        events.extend(result.events)
        if session.snapshot.phase is Phase.DEFEAT:
            break

    defeated = session.snapshot
    assert defeated.phase is Phase.DEFEAT
    assert defeated.generator.health == 0
    assert defeated.guard.health == defeated.guard.max_health == 180
    assert defeated.engineer.health == defeated.engineer.max_health == 110
    assert any(isinstance(event, GameLost) for event in events)

    for _ in range(20):
        frozen = session.step(InputFrame(guard=PlayerInput(move=Vec2(1.0, 0.0))))
        assert frozen.snapshot == defeated

    result = session.step(InputFrame(confirm_pressed=True))
    fresh = result.snapshot
    assert result.events == (GameStarted(),)
    assert fresh.phase is Phase.PLAYING
    assert fresh.tick == 0
    assert fresh.wave == 1
    assert fresh.scrap == 0
    assert fresh.generator.health == fresh.generator.max_health == 1000
    assert fresh.enemies == ()
    assert len(fresh.spawn_warnings) == 1
    assert fresh.guard.position == Vec2(480.0, 520.0)
    assert fresh.engineer.position == Vec2(800.0, 520.0)


def test_clearing_wave_ten_enters_victory_without_an_intermission_and_enter_restarts() -> None:
    session = start_session()
    position_guard_at_generator(session)
    expected_crawlers = (8, 10, 12, 14, 16, 18, 20, 22, 26, 30)
    expected_chargers = (0, 2, 3, 4, 5, 6, 7, 8, 9, 11)

    for wave in range(1, 11):
        assert session.snapshot.wave == wave
        scrap_before = session.snapshot.scrap
        if wave == 1:
            fight_at_generator_until(
                session, lambda snapshot: snapshot.phase is not Phase.PLAYING
            )
        else:
            play_wave_with_chargers_until(
                session, lambda snapshot: snapshot.phase is not Phase.PLAYING
            )
        expected_scrap = (
            expected_crawlers[wave - 1] * 3
            + expected_chargers[wave - 1] * 8
        )
        assert session.snapshot.scrap - scrap_before == expected_scrap
        if wave < 10:
            assert session.snapshot.phase is Phase.INTERMISSION
            if wave > 1:
                move_guard_to(session, GENERATOR_POSITION)
                move_engineer_to(session, Vec2(700.0, 360.0))
            result = session.step(
                InputFrame(
                    guard=PlayerInput(attack_pressed=True),
                    engineer=PlayerInput(attack_pressed=True),
                )
            )
            assert result.snapshot.phase is Phase.PLAYING
            assert result.snapshot.wave == wave + 1
            assert any(isinstance(event, WaveStarted) for event in result.events)
        else:
            assert session.snapshot.phase is Phase.VICTORY
            assert any(isinstance(event, GameWon) for event in session.events)

    victory = session.snapshot
    assert victory.wave == 10
    assert victory.scrap == 968
    assert victory.enemies == ()
    assert victory.spawn_warnings == ()
    assert victory.projectiles == ()
    assert victory.pending_spawns == 0
    assert victory.generator.health > 0

    for _ in range(300):
        session.step()
    assert session.snapshot == victory

    result = session.step(InputFrame(confirm_pressed=True))
    fresh = result.snapshot
    assert result.events == (GameStarted(),)
    assert fresh.phase is Phase.PLAYING
    assert fresh.tick == 0
    assert fresh.wave == 1
    assert fresh.scrap == 0
    assert fresh.generator.health == fresh.generator.max_health == 1000
    assert fresh.enemies == ()
    assert len(fresh.spawn_warnings) == 1
    assert fresh.guard.position == Vec2(480.0, 520.0)
    assert fresh.engineer.position == Vec2(800.0, 520.0)
    assert not fresh.guard.ready
    assert not fresh.engineer.ready


def test_escape_from_a_result_returns_to_a_clean_title() -> None:
    session = start_session()
    for _ in range(3000):
        session.step()
        if session.snapshot.phase is Phase.DEFEAT:
            break
    assert session.snapshot.phase is Phase.DEFEAT

    result = session.step(InputFrame(cancel_pressed=True))
    assert result.snapshot.phase is Phase.TITLE
    assert result.snapshot == GameSession().snapshot
    assert result.events == (ReturnedToTitle(),)


def test_both_players_move_while_attacking_without_hurting_each_other() -> None:
    session = start_session()
    initial = session.snapshot
    events = []
    frame = InputFrame(
        guard=PlayerInput(move=Vec2(1.0, 0.0), attack_held=True),
        engineer=PlayerInput(move=Vec2(-1.0, 0.0), attack_held=True),
    )

    for _ in range(41):
        result = session.step(frame)
        events.extend(result.events)

    snapshot = result.snapshot
    assert snapshot.guard.position.x == pytest.approx(
        initial.guard.position.x + 41 * 210.0 / 60.0
    )
    assert snapshot.engineer.position.x == pytest.approx(
        initial.engineer.position.x - 41 * 260.0 / 60.0
    )
    assert snapshot.guard.position.x > snapshot.engineer.position.x
    assert snapshot.guard.health == snapshot.guard.max_health == 180
    assert snapshot.engineer.health == snapshot.engineer.max_health == 110
    assert any(isinstance(event, GuardSlashed) for event in events)
    assert any(isinstance(event, PulseFired) for event in events)


def test_guard_slash_never_hurts_the_engineer() -> None:
    session = start_session()
    for _ in range(85):
        session.step(
            InputFrame(guard=PlayerInput(move=Vec2(1.0, 0.0), attack_held=True))
        )

    snapshot = session.snapshot
    assert snapshot.guard.position.x == pytest.approx(480.0 + 85 * 210.0 / 60.0)
    assert snapshot.engineer.position == Vec2(800.0, 520.0)
    assert snapshot.engineer.health == snapshot.engineer.max_health == 110


def test_engineer_pulse_never_hurts_the_guard_while_the_engineer_moves() -> None:
    session = start_session()
    for _ in range(60):
        session.step(
            InputFrame(
                engineer=PlayerInput(
                    move=Vec2(-1.0, 0.0),
                    attack_held=True,
                )
            )
        )

    snapshot = session.snapshot
    assert snapshot.engineer.position.x == pytest.approx(
        800.0 - 60 * 260.0 / 60.0
    )
    assert snapshot.guard.position == Vec2(480.0, 520.0)
    assert snapshot.guard.health == snapshot.guard.max_health == 180


def test_wave_two_spawns_a_charger_with_110_health_after_its_warning() -> None:
    session = start_session()
    position_guard_at_generator(session)
    fight_at_generator_until(
        session, lambda snapshot: snapshot.phase is Phase.INTERMISSION
    )
    result = session.step(
        InputFrame(
            guard=PlayerInput(attack_pressed=True),
            engineer=PlayerInput(attack_pressed=True),
        )
    )
    assert result.snapshot.phase is Phase.PLAYING
    assert result.snapshot.wave == 2

    for _ in range(300):
        session.step()
        if any(enemy.kind is EnemyKind.CHARGER for enemy in session.snapshot.enemies):
            break

    chargers = [
        enemy
        for enemy in session.snapshot.enemies
        if enemy.kind is EnemyKind.CHARGER
    ]
    assert chargers
    assert all(charger.health == charger.max_health == 110 for charger in chargers)


def test_charger_approaches_charges_locks_dashes_520_and_rests_for_one_second() -> None:
    session = start_session()
    start_wave_two_with_guard_at(session, Vec2(700.0, 600.0))

    for _ in range(300):
        session.step()
        if any(enemy.kind is EnemyKind.CHARGER for enemy in session.snapshot.enemies):
            break

    charger = next(
        enemy
        for enemy in session.snapshot.enemies
        if enemy.kind is EnemyKind.CHARGER
    )
    charger_id = charger.enemy_id
    first_position = charger.position
    session.step()
    charger = next(
        enemy for enemy in session.snapshot.enemies if enemy.enemy_id == charger_id
    )
    assert (charger.position - first_position).length() == pytest.approx(135.0 / 60.0)

    for _ in range(200):
        if charger.mode is EnemyMode.CHARGING:
            break
        session.step()
        charger = next(
            enemy for enemy in session.snapshot.enemies if enemy.enemy_id == charger_id
        )
    assert charger.mode is EnemyMode.CHARGING
    charge_tick = session.snapshot.tick
    charge_position = charger.position
    charge_direction = charger.dash_direction
    assert charger.charge_ticks_remaining == 36

    for _ in range(10):
        session.step(InputFrame(guard=PlayerInput(move=Vec2(-1.0, 1.0))))
    charger = next(
        enemy for enemy in session.snapshot.enemies if enemy.enemy_id == charger_id
    )
    assert charger.dash_direction == charge_direction

    while charger.mode is EnemyMode.CHARGING:
        session.step()
        charger = next(
            enemy for enemy in session.snapshot.enemies if enemy.enemy_id == charger_id
        )
    assert session.snapshot.tick - charge_tick == 36
    assert charger.mode is EnemyMode.DASHING
    assert charger.position == charge_position
    dash_start = charger.position
    session.step()
    charger = next(
        enemy for enemy in session.snapshot.enemies if enemy.enemy_id == charger_id
    )
    assert (charger.position - dash_start).length() == pytest.approx(680.0 / 60.0)

    travelled = (charger.position - dash_start).length()
    last_position = charger.position
    while charger.mode is EnemyMode.DASHING:
        session.step()
        charger = next(
            enemy for enemy in session.snapshot.enemies if enemy.enemy_id == charger_id
        )
        travelled += (charger.position - last_position).length()
        last_position = charger.position

    assert travelled == pytest.approx(520.0)
    assert charger.mode is EnemyMode.RESTING
    assert charger.recovery_ticks_remaining == 60
    for _ in range(59):
        session.step()
        charger = next(
            enemy for enemy in session.snapshot.enemies if enemy.enemy_id == charger_id
        )
        assert charger.mode is EnemyMode.RESTING
    session.step()
    charger = next(
        enemy for enemy in session.snapshot.enemies if enemy.enemy_id == charger_id
    )
    assert charger.mode is EnemyMode.APPROACH


def test_guard_shield_slows_movement_blocks_slashing_and_expires_into_cooldown() -> None:
    session = start_session()
    result = session.step(
        InputFrame(
            guard=PlayerInput(
                move=Vec2(1.0, 0.0),
                shield_held=True,
                attack_held=True,
            )
        )
    )
    snapshot = result.snapshot
    assert snapshot.guard.shield_active
    assert snapshot.guard.position.x == pytest.approx(
        480.0 + 210.0 * 0.55 / 60.0
    )
    assert snapshot.guard.attack_cooldown_ticks == 0
    assert not any(isinstance(event, GuardSlashed) for event in result.events)

    for _ in range(119):
        session.step(InputFrame(guard=PlayerInput(shield_held=True)))
    assert session.snapshot.guard.shield_active
    assert session.snapshot.guard.shield_remaining_ticks == 1

    session.step(InputFrame(guard=PlayerInput(shield_held=True)))
    snapshot = session.snapshot
    assert not snapshot.guard.shield_active
    assert snapshot.guard.shield_cooldown_ticks == 150

    for _ in range(149):
        session.step(InputFrame(guard=PlayerInput(shield_held=True)))
    assert not session.snapshot.guard.shield_active
    assert session.snapshot.guard.shield_cooldown_ticks == 1

    session.step(InputFrame(guard=PlayerInput(shield_held=True)))
    assert session.snapshot.guard.shield_active


def start_wave_two(session: GameSession) -> None:
    position_guard_at_generator(session)
    fight_at_generator_until(
        session, lambda snapshot: snapshot.phase is Phase.INTERMISSION
    )
    result = session.step(
        InputFrame(
            guard=PlayerInput(attack_pressed=True),
            engineer=PlayerInput(attack_pressed=True),
        )
    )
    assert result.snapshot.phase is Phase.PLAYING
    assert result.snapshot.wave == 2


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

        engineer_move = Vec2()
        engineer_attack = False
        if snapshot.engineer.attack_cooldown_ticks <= 1:
            chargers = [
                enemy
                for enemy in snapshot.enemies
                if enemy.kind is EnemyKind.CHARGER
            ]
            right_crawlers = [
                enemy
                for enemy in snapshot.enemies
                if enemy.kind is EnemyKind.CRAWLER and enemy.position.x > 660.0
            ]
            targets = chargers if chargers else right_crawlers
            if targets:
                target = min(
                    targets,
                    key=lambda enemy: (
                        enemy.position - snapshot.engineer.position
                    ).length(),
                )
                offset = target.position - snapshot.engineer.position
                if offset.length() > 0.0:
                    engineer_move = offset.normalized()
                    engineer_attack = True
        if not engineer_attack:
            offset = engineer_home - snapshot.engineer.position
            if offset.length() > 5.0:
                engineer_move = offset.normalized()

        chargers = [
            enemy
            for enemy in snapshot.enemies
            if enemy.kind is EnemyKind.CHARGER
        ]
        charger_alert = bool(chargers) or any(
            warning.kind is EnemyKind.CHARGER
            for warning in snapshot.spawn_warnings
        )
        guard_home = intercept if charger_alert else center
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
            target = (
                aim_guard(
                    snapshot,
                    (
                        EnemyKind.CRAWLER
                        if not charger_alert
                        else EnemyKind.CHARGER
                    ),
                )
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


def start_wave_two_with_guard_at(session: GameSession, target: Vec2) -> None:
    position_guard_at_generator(session)
    fight_at_generator_until(
        session, lambda snapshot: snapshot.phase is Phase.INTERMISSION
    )
    move_guard_to(session, target)
    session.step(
        InputFrame(
            guard=PlayerInput(attack_pressed=True),
            engineer=PlayerInput(attack_pressed=True),
        )
    )
    assert session.snapshot.phase is Phase.PLAYING
    assert session.snapshot.wave == 2


def down_engineer_near_guard(session: GameSession) -> None:
    position_guard_at_generator(session)
    fight_at_generator_until(
        session, lambda snapshot: snapshot.phase is Phase.INTERMISSION
    )
    for _ in range(83):
        session.step(InputFrame(guard=PlayerInput(move=Vec2(-1.0, 0.0))))
    for _ in range(11):
        session.step(InputFrame(guard=PlayerInput(move=Vec2(0.0, 1.0))))
    for _ in range(115):
        session.step(InputFrame(engineer=PlayerInput(move=Vec2(-1.0, 0.0))))
    for _ in range(37):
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
        result = session.step(InputFrame(guard=PlayerInput(interact_held=True)))
        if result.snapshot.engineer.downed:
            break
        assert result.snapshot.phase is Phase.PLAYING
    assert session.snapshot.engineer.downed
    assert session.snapshot.engineer.health == 0
    assert session.snapshot.engineer.downed_remaining_ticks == 300
    assert session.snapshot.guard.health == 180


def clear_chargers_with_guard(session: GameSession) -> None:
    for _ in range(300):
        chargers = [
            enemy
            for enemy in session.snapshot.enemies
            if enemy.kind is EnemyKind.CHARGER
        ]
        if not chargers:
            return
        nearest = min(
            chargers,
            key=lambda enemy: (
                enemy.position - session.snapshot.guard.position
            ).length(),
        )
        offset = nearest.position - session.snapshot.guard.position
        move = offset.normalized() if offset.length() > 5.0 else Vec2()
        shield = any(charger.mode is EnemyMode.DASHING for charger in chargers)
        session.step(
            InputFrame(
                guard=PlayerInput(
                    move=move,
                    attack_held=not shield,
                    shield_held=shield,
                )
            )
        )
        if not any(
            enemy.kind is EnemyKind.CHARGER
            for enemy in session.snapshot.enemies
        ):
            return
        assert session.snapshot.phase is Phase.PLAYING
    raise AssertionError("the guard did not clear the chargers")


def reach_one_charger_with_no_crawlers(session: GameSession) -> None:
    center = GENERATOR_POSITION
    left_post = Vec2(150.0, 360.0)
    vertical = 1.0

    for _ in range(30000):
        snapshot = session.snapshot
        assert snapshot.phase is Phase.PLAYING
        crawlers = [
            enemy
            for enemy in snapshot.enemies
            if enemy.kind is EnemyKind.CRAWLER
        ]
        chargers = [
            enemy
            for enemy in snapshot.enemies
            if enemy.kind is EnemyKind.CHARGER
        ]
        crawler_pending = any(
            warning.kind is EnemyKind.CRAWLER
            for warning in snapshot.spawn_warnings
        ) or any(
            kind is EnemyKind.CRAWLER for kind in snapshot.spawn_queue
        )
        if not crawlers and not crawler_pending and len(chargers) == 1:
            return

        engineer_move = Vec2()
        dashing = [
            charger
            for charger in chargers
            if charger.mode in (EnemyMode.CHARGING, EnemyMode.DASHING)
        ]
        if dashing:
            charger = dashing[0]
            perpendicular = Vec2(
                -charger.dash_direction.y,
                charger.dash_direction.x,
            )
            if (
                perpendicular.dot(
                    snapshot.engineer.position - charger.position
                )
                < 0.0
            ):
                perpendicular = Vec2(
                    -perpendicular.x,
                    -perpendicular.y,
                )
            engineer_move = perpendicular.normalized()
        else:
            offset = left_post - snapshot.engineer.position
            if offset.length() > 20.0:
                engineer_move = offset.normalized()
            else:
                y = snapshot.engineer.position.y
                if y < 180.0:
                    vertical = 1.0
                elif y > 540.0:
                    vertical = -1.0
                engineer_move = Vec2(0.0, vertical)

        target = (
            aim_guard(snapshot, only_kind=EnemyKind.CRAWLER)
            if snapshot.guard.attack_cooldown_ticks <= 1
            else None
        )
        if target is not None:
            guard_move = target
            attack = True
        else:
            offset = center - snapshot.guard.position
            guard_move = (
                offset.normalized() if offset.length() > 1e-6 else Vec2()
            )
            attack = False
        session.step(
            InputFrame(
                guard=PlayerInput(move=guard_move, attack_held=attack),
                engineer=PlayerInput(move=engineer_move),
            )
        )
    raise AssertionError("the crawler phase did not leave one charger")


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


def test_guard_shield_blocks_a_charger_from_the_front_and_stuns_it() -> None:
    session = start_session()
    start_wave_two_with_guard_at(session, Vec2(300.0, 360.0))

    events = []
    charger_id = None
    for _ in range(300):
        result = session.step()
        events.extend(result.events)
        chargers = [
            enemy
            for enemy in result.snapshot.enemies
            if enemy.kind is EnemyKind.CHARGER
        ]
        if chargers:
            charger_id = chargers[0].enemy_id
            break
        assert result.snapshot.phase is Phase.PLAYING
    assert charger_id is not None

    for _ in range(200):
        result = session.step(InputFrame(guard=PlayerInput(shield_held=True)))
        events.extend(result.events)
        charger = next(
            enemy
            for enemy in result.snapshot.enemies
            if enemy.enemy_id == charger_id
        )
        if charger.mode is EnemyMode.STUNNED:
            break
        assert result.snapshot.phase is Phase.PLAYING

    charger = next(
        enemy for enemy in session.snapshot.enemies if enemy.enemy_id == charger_id
    )
    assert charger.mode is EnemyMode.STUNNED
    assert charger.recovery_ticks_remaining == 60
    assert session.snapshot.guard.health == 180
    assert any(isinstance(event, ShieldBlocked) for event in events)
    assert not any(
        isinstance(event, PlayerDamaged) and event.role is Role.GUARD
        for event in events
    )


def test_guard_takes_55_from_a_charger_behind_its_shield() -> None:
    session = start_session()
    start_wave_two_with_guard_at(session, Vec2(300.0, 360.0))
    session.step(InputFrame(guard=PlayerInput(move=Vec2(1.0, 0.0))))

    events = []
    for _ in range(400):
        result = session.step(InputFrame(guard=PlayerInput(shield_held=True)))
        events.extend(result.events)
        if result.snapshot.guard.health < 180:
            break
        assert result.snapshot.phase is Phase.PLAYING

    assert session.snapshot.guard.health == 125
    assert any(
        isinstance(event, PlayerDamaged)
        and event.role is Role.GUARD
        and event.damage == 55
        for event in events
    )


def test_guard_takes_55_from_a_charger_without_raising_the_shield() -> None:
    session = start_session()
    start_wave_two_with_guard_at(session, Vec2(300.0, 360.0))

    for _ in range(400):
        session.step()
        if session.snapshot.guard.health < 180:
            break
        assert session.snapshot.phase is Phase.PLAYING

    assert session.snapshot.guard.health == 125


def test_charger_dash_hits_the_generator_first_for_55_and_then_rests() -> None:
    session = start_session()
    position_guard_at_generator(session)
    fight_at_generator_until(
        session, lambda snapshot: snapshot.phase is Phase.INTERMISSION
    )
    for _ in range(74):
        session.step(InputFrame(guard=PlayerInput(move=Vec2(1.0, 0.0))))
    for _ in range(11):
        session.step(InputFrame(guard=PlayerInput(move=Vec2(0.0, 1.0))))
    for _ in range(46):
        session.step(InputFrame(engineer=PlayerInput(move=Vec2(1.0, 0.0))))
    for _ in range(5):
        session.step(InputFrame(engineer=PlayerInput(move=Vec2(0.0, -1.0))))
    assert session.snapshot.guard.position.x > 850.0
    assert session.snapshot.engineer.position.x > 950.0

    session.step(
        InputFrame(
            guard=PlayerInput(attack_pressed=True),
            engineer=PlayerInput(attack_pressed=True),
        )
    )
    assert session.snapshot.wave == 2

    baseline = session.snapshot.generator.health
    events = []
    for _ in range(600):
        result = session.step()
        events.extend(result.events)
        if any(
            isinstance(event, GeneratorDamaged) and event.amount == 55
            for event in events
        ):
            break
        assert session.snapshot.phase is Phase.PLAYING

    assert session.snapshot.generator.health == baseline - 55
    chargers = [
        enemy
        for enemy in session.snapshot.enemies
        if enemy.kind is EnemyKind.CHARGER
    ]
    assert any(charger.mode is EnemyMode.RESTING for charger in chargers)


def test_guard_holds_e_for_1_5_seconds_to_revive_a_downed_engineer() -> None:
    session = start_session()
    down_engineer_near_guard(session)
    events = []

    for _ in range(89):
        result = session.step(InputFrame(guard=PlayerInput(interact_held=True)))
        events.extend(result.events)
        assert session.snapshot.engineer.downed
    assert session.snapshot.engineer.revive_progress_ticks == 89

    result = session.step(InputFrame(guard=PlayerInput(interact_held=True)))
    events.extend(result.events)
    revived = result.snapshot.engineer
    assert not revived.downed
    assert revived.health == 55
    assert revived.invulnerable_ticks == 90
    assert revived.revive_progress_ticks == 0
    assert any(
        isinstance(event, PlayerRevived) and event.role is Role.ENGINEER
        for event in events
    )

    events = []
    invulnerable_hit = None
    for _ in range(60):
        result = session.step(InputFrame(guard=PlayerInput(interact_held=True)))
        events.extend(result.events)
        snapshot = result.snapshot
        if snapshot.engineer.invulnerable_ticks <= 0:
            break
        invulnerable_hit = next(
            (
                enemy
                for enemy in snapshot.enemies
                if enemy.kind is EnemyKind.CHARGER
                and enemy.mode is EnemyMode.RESTING
                and (enemy.position - snapshot.engineer.position).length()
                <= snapshot.engineer.radius + 1e-6
            ),
            None,
        )
        if invulnerable_hit is not None:
            break

    assert invulnerable_hit is not None
    assert session.snapshot.engineer.health == 55
    assert session.snapshot.guard.health == 180
    assert session.snapshot.engineer.invulnerable_ticks > 0
    assert not any(
        isinstance(event, PlayerDamaged) and event.role is Role.ENGINEER
        for event in events
    )


def test_releasing_moving_or_leaving_range_resets_revive_progress() -> None:
    session = start_session()
    down_engineer_near_guard(session)

    for _ in range(10):
        session.step(InputFrame(guard=PlayerInput(interact_held=True)))
    assert session.snapshot.engineer.revive_progress_ticks == 10

    session.step()
    assert session.snapshot.engineer.revive_progress_ticks == 0

    for _ in range(10):
        session.step(InputFrame(guard=PlayerInput(interact_held=True)))
    assert session.snapshot.engineer.revive_progress_ticks == 10
    session.step(
        InputFrame(
            guard=PlayerInput(
                move=Vec2(1.0, 0.0),
                interact_held=True,
            )
        )
    )
    assert session.snapshot.engineer.revive_progress_ticks == 0
    assert (
        session.snapshot.guard.position - session.snapshot.engineer.position
    ).length() <= 70.0

    for _ in range(10):
        session.step(InputFrame(guard=PlayerInput(interact_held=True)))
    assert session.snapshot.engineer.revive_progress_ticks == 10
    for _ in range(10):
        session.step(
            InputFrame(
                guard=PlayerInput(
                    move=Vec2(1.0, 0.0),
                    interact_held=True,
                )
            )
        )
    assert (
        session.snapshot.guard.position - session.snapshot.engineer.position
    ).length() > 70.0
    assert session.snapshot.engineer.revive_progress_ticks == 0


def test_rescuer_being_hit_interrupts_revive_and_resets_progress() -> None:
    session = start_session()
    down_engineer_near_guard(session)
    for _ in range(20):
        session.step(InputFrame(guard=PlayerInput(interact_held=True)))
    session.step()
    assert session.snapshot.engineer.revive_progress_ticks == 0

    for _ in range(200):
        session.step(InputFrame(guard=PlayerInput(interact_held=True)))
        if session.snapshot.guard.health < 180:
            break
        assert session.snapshot.engineer.downed

    snapshot = session.snapshot
    assert snapshot.guard.health == 125
    assert snapshot.engineer.downed
    assert snapshot.engineer.revive_progress_ticks == 0
    assert snapshot.engineer.downed_remaining_ticks > 0


def test_downed_engineer_timer_expiry_loses_while_guard_and_generator_survive() -> None:
    session = start_session()
    down_engineer_near_guard(session)
    clear_chargers_with_guard(session)
    assert not any(
        enemy.kind is EnemyKind.CHARGER for enemy in session.snapshot.enemies
    )

    for _ in range(400):
        session.step()
        if session.snapshot.phase is Phase.DEFEAT:
            break

    snapshot = session.snapshot
    assert snapshot.phase is Phase.DEFEAT
    assert snapshot.engineer.downed
    assert snapshot.engineer.downed_remaining_ticks == 0
    assert not snapshot.guard.downed
    assert snapshot.guard.health > 0
    assert snapshot.generator.health > 0


def test_both_players_downed_immediately_loses_before_the_timer_expires() -> None:
    session = start_session()
    down_engineer_near_guard(session)

    events = []
    for _ in range(400):
        result = session.step()
        events.extend(result.events)
        if session.snapshot.phase is Phase.DEFEAT:
            break

    snapshot = session.snapshot
    assert snapshot.phase is Phase.DEFEAT
    assert snapshot.guard.downed
    assert snapshot.engineer.downed
    assert snapshot.engineer.downed_remaining_ticks > 0
    assert not any(
        isinstance(event, PlayerDamaged) and event.role is Role.ENGINEER
        for event in events
    )


def test_guard_channeling_revive_cannot_slash_or_raise_the_shield() -> None:
    session = start_session()
    down_engineer_near_guard(session)

    result = session.step(
        InputFrame(
            guard=PlayerInput(
                attack_held=True,
                shield_held=True,
                interact_held=True,
            )
        )
    )

    assert result.snapshot.engineer.revive_progress_ticks == 1
    assert not result.snapshot.guard.shield_active
    assert not any(isinstance(event, GuardSlashed) for event in result.events)


def test_engineer_channeling_revive_cannot_fire_the_pulse() -> None:
    session = start_session()
    down_guard_near_engineer(session)

    result = session.step(
        InputFrame(
            engineer=PlayerInput(
                attack_held=True,
                interact_held=True,
            )
        )
    )

    assert result.snapshot.guard.revive_progress_ticks == 1
    assert result.snapshot.projectiles == ()
    assert not any(isinstance(event, PulseFired) for event in result.events)


def test_pressing_e_without_a_downed_teammate_has_no_effect() -> None:
    session = start_session()
    before = session.snapshot
    result = session.step(
        InputFrame(
            guard=PlayerInput(interact_held=True),
            engineer=PlayerInput(interact_held=True),
        )
    )
    snapshot = result.snapshot
    assert snapshot.phase is Phase.PLAYING
    assert snapshot.guard.health == before.guard.health
    assert snapshot.engineer.health == before.engineer.health
    assert snapshot.generator.health == before.generator.health
    assert result.events == ()


def test_clearing_a_wave_heals_damaged_players_at_the_intermission() -> None:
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
    reach_one_charger_with_no_crawlers(session)
    move_guard_to(session, Vec2(500.0, 360.0))

    for _ in range(500):
        session.step()
        if session.snapshot.guard.health < 180:
            break
        assert session.snapshot.phase is Phase.PLAYING

    assert session.snapshot.guard.health == 125
    clear_chargers_with_guard(session)
    snapshot = session.snapshot
    assert snapshot.phase is Phase.INTERMISSION
    assert snapshot.guard.health == snapshot.guard.max_health == 180
    assert snapshot.engineer.health == snapshot.engineer.max_health == 110
    assert snapshot.generator.health < snapshot.generator.max_health
