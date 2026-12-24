from dataclasses import replace
import math

import pytest

from nightwatch.core import (
    EnemyDefeated,
    EnemyKind,
    FIELD_HEIGHT,
    FIELD_WIDTH,
    GameLost,
    GameSession,
    GameStarted,
    GameWon,
    GuardSlashed,
    InputFrame,
    IntermissionStarted,
    Phase,
    PlayerInput,
    PlayerReadyToggled,
    PulseFired,
    PulseHit,
    ReturnedToTitle,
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


def fight_at_generator_until(
    session: GameSession, predicate, *, max_ticks: int = 20000
) -> None:
    center = GENERATOR_POSITION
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

    for _ in range(max_ticks):
        snapshot = session.snapshot
        if predicate(snapshot):
            return
        move = Vec2()
        attack = False
        if snapshot.guard.attack_cooldown_ticks == 0 and snapshot.enemies:
            best_direction: Vec2 | None = None
            best_score = -1
            best_distance = math.inf
            for direction in directions:
                normalized = direction.normalized()
                score = 0
                nearest = math.inf
                for enemy in snapshot.enemies:
                    offset = enemy.position - snapshot.guard.position
                    distance = offset.length()
                    if distance > GUARD_ATTACK_RANGE:
                        continue
                    if (
                        distance == 0.0
                        or normalized.dot(offset.normalized()) >= minimum_dot - 1e-9
                    ):
                        score += 1
                        nearest = min(nearest, distance)
                if score > best_score or (
                    score == best_score and score > 0 and nearest < best_distance
                ):
                    best_direction = normalized
                    best_score = score
                    best_distance = nearest
            if best_direction is not None:
                move = best_direction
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
    assert len(snapshot.spawn_warnings) == 1
    assert snapshot.spawn_warnings[0].warning_id != first_warning.warning_id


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
    assert snapshot.pending_spawns == 9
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

    for wave in range(1, 11):
        assert session.snapshot.wave == wave
        scrap_before = session.snapshot.scrap
        fight_at_generator_until(
            session, lambda snapshot: snapshot.phase is not Phase.PLAYING
        )
        assert session.snapshot.scrap - scrap_before == expected_crawlers[wave - 1] * 3
        if wave < 10:
            assert session.snapshot.phase is Phase.INTERMISSION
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
    assert victory.scrap == 528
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
