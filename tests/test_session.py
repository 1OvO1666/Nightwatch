from dataclasses import FrozenInstanceError, replace
import math
import subprocess
import sys

import pytest

from nightwatch.core import (
    GamePaused,
    GameResumed,
    GameSession,
    GameStarted,
    InputFrame,
    Phase,
    PlayerInput,
    ReturnedToTitle,
    Vec2,
)


def start_session() -> GameSession:
    session = GameSession()
    result = session.step(InputFrame(confirm_pressed=True))
    assert result.snapshot.phase is Phase.PLAYING
    return session


def test_enter_starts_a_fresh_game_with_full_health_and_no_turrets() -> None:
    session = GameSession()

    assert session.snapshot.phase is Phase.TITLE

    result = session.step(InputFrame(confirm_pressed=True))
    snapshot = result.snapshot

    assert snapshot.phase is Phase.PLAYING
    assert snapshot.tick == 0
    assert snapshot.scrap == 0
    assert snapshot.guard.health == snapshot.guard.max_health == 180
    assert snapshot.engineer.health == snapshot.engineer.max_health == 110
    assert snapshot.generator.health == snapshot.generator.max_health == 1000
    assert snapshot.turrets == ()
    assert snapshot is session.snapshot


def test_both_players_move_at_their_own_speed_along_the_field_axes() -> None:
    session = start_session()
    initial = session.snapshot

    result = session.step(
        InputFrame(
            guard=PlayerInput(move=Vec2(1.0, 0.0)),
            engineer=PlayerInput(move=Vec2(0.0, -1.0)),
        )
    )
    snapshot = result.snapshot

    assert snapshot.tick == 1
    assert snapshot.guard.position.x == pytest.approx(initial.guard.position.x + 210.0 / 60.0)
    assert snapshot.guard.position.y == pytest.approx(initial.guard.position.y)
    assert snapshot.engineer.position.x == pytest.approx(initial.engineer.position.x)
    assert snapshot.engineer.position.y == pytest.approx(initial.engineer.position.y - 260.0 / 60.0)


def test_diagonal_movement_keeps_the_same_speed_as_cardinal_movement() -> None:
    session = start_session()
    initial = session.snapshot

    session.step(
        InputFrame(
            guard=PlayerInput(move=Vec2(1.0, 1.0)),
            engineer=PlayerInput(move=Vec2(-1.0, 1.0)),
        )
    )
    snapshot = session.snapshot

    for before, after, speed in (
        (initial.guard, snapshot.guard, 210.0),
        (initial.engineer, snapshot.engineer, 260.0),
    ):
        dx = after.position.x - before.position.x
        dy = after.position.y - before.position.y
        assert math.hypot(dx, dy) == pytest.approx(speed / 60.0)
        assert abs(dx) == pytest.approx(abs(dy))
        assert after.facing.length() == pytest.approx(1.0)


def test_players_are_stopped_by_the_field_boundary() -> None:
    session = start_session()

    corner_input = InputFrame(
        guard=PlayerInput(move=Vec2(1.0, 1.0)),
        engineer=PlayerInput(move=Vec2(-1.0, -1.0)),
    )
    for _ in range(600):
        session.step(corner_input)

    snapshot = session.snapshot
    guard = snapshot.guard
    engineer = snapshot.engineer

    assert guard.position.x == pytest.approx(1280.0 - guard.radius)
    assert guard.position.y == pytest.approx(720.0 - guard.radius)
    assert engineer.position.x == pytest.approx(engineer.radius)
    assert engineer.position.y == pytest.approx(engineer.radius)

    session.step(corner_input)
    assert session.snapshot.guard.position == guard.position
    assert session.snapshot.engineer.position == engineer.position

    session.step(
        InputFrame(
            guard=PlayerInput(move=Vec2(-1.0, 0.0)),
            engineer=PlayerInput(move=Vec2(0.0, 1.0)),
        )
    )
    assert session.snapshot.guard.position.x < guard.position.x
    assert session.snapshot.engineer.position.y > engineer.position.y


def test_facing_follows_the_latest_nonzero_move_and_persists_while_idle() -> None:
    session = start_session()
    initial = session.snapshot

    assert initial.guard.facing == Vec2(0.0, 1.0)
    assert initial.engineer.facing == Vec2(0.0, 1.0)

    session.step(InputFrame(guard=PlayerInput(move=Vec2(1.0, 0.0))))
    assert session.snapshot.guard.facing == Vec2(1.0, 0.0)
    assert session.snapshot.engineer.facing == Vec2(0.0, 1.0)

    session.step(InputFrame())
    assert session.snapshot.guard.facing == Vec2(1.0, 0.0)

    session.step(
        InputFrame(
            guard=PlayerInput(move=Vec2(-1.0, -1.0)),
            engineer=PlayerInput(move=Vec2(0.0, -1.0)),
        )
    )
    diagonal = -1.0 / math.sqrt(2.0)
    assert session.snapshot.guard.facing.x == pytest.approx(diagonal)
    assert session.snapshot.guard.facing.y == pytest.approx(diagonal)
    assert session.snapshot.engineer.facing == Vec2(0.0, -1.0)

    session.step(InputFrame(engineer=PlayerInput(move=Vec2(1.0, 0.0))))
    assert session.snapshot.engineer.facing == Vec2(1.0, 0.0)
    assert session.snapshot.guard.facing.x == pytest.approx(diagonal)

    session.step(InputFrame())
    assert session.snapshot.guard.facing.x == pytest.approx(diagonal)
    assert session.snapshot.engineer.facing == Vec2(1.0, 0.0)


def test_players_pass_through_each_other_and_the_generator() -> None:
    session = start_session()
    initial = session.snapshot

    towards_each_other = InputFrame(
        guard=PlayerInput(move=Vec2(1.0, 0.0)),
        engineer=PlayerInput(move=Vec2(-1.0, 0.0)),
    )
    for _ in range(41):
        session.step(towards_each_other)

    snapshot = session.snapshot
    assert snapshot.guard.position.x == pytest.approx(
        initial.guard.position.x + 41 * 210.0 / 60.0
    )
    assert snapshot.engineer.position.x == pytest.approx(
        initial.engineer.position.x - 41 * 260.0 / 60.0
    )
    assert snapshot.guard.position.x > snapshot.engineer.position.x

    session = start_session()
    for _ in range(70):
        session.step(InputFrame(guard=PlayerInput(move=Vec2(1.0, -1.0))))

    guard = session.snapshot.guard
    generator = session.snapshot.generator
    assert math.hypot(
        guard.position.x - generator.position.x,
        guard.position.y - generator.position.y,
    ) < generator.radius


def test_pause_freezes_the_simulation_and_p_resumes_exactly_where_it_stopped() -> None:
    session = start_session()
    assert session.events == (GameStarted(),)

    move = InputFrame(
        guard=PlayerInput(move=Vec2(1.0, 0.0)),
        engineer=PlayerInput(move=Vec2(0.0, 1.0)),
    )
    for _ in range(10):
        session.step(move)
    running = session.snapshot

    paused_result = session.step(InputFrame(pause_pressed=True))
    paused = paused_result.snapshot
    assert paused.phase is Phase.PAUSED
    assert paused.tick == running.tick
    assert paused.guard == running.guard
    assert paused.engineer == running.engineer
    assert paused_result.events == (GamePaused(),)

    for _ in range(20):
        frozen_result = session.step(move)
        assert frozen_result.snapshot == paused
        assert frozen_result.events == ()

    resumed_result = session.step(
        InputFrame(pause_pressed=True, guard=PlayerInput(move=Vec2(1.0, 0.0)))
    )
    resumed = resumed_result.snapshot
    assert resumed.phase is Phase.PLAYING
    assert resumed.tick == running.tick
    assert resumed.guard == running.guard
    assert resumed.engineer == running.engineer
    assert resumed_result.events == (GameResumed(),)

    session.step(move)
    continued = session.snapshot
    assert continued.tick == running.tick + 1
    assert continued.guard.position.x == pytest.approx(running.guard.position.x + 210.0 / 60.0)
    assert continued.engineer.position.y == pytest.approx(
        running.engineer.position.y + 260.0 / 60.0
    )


def test_escape_from_pause_returns_to_a_clean_title_and_restart_has_no_old_state() -> None:
    fresh = GameSession()
    fresh_title = fresh.snapshot

    session = start_session()
    move = InputFrame(
        guard=PlayerInput(move=Vec2(1.0, 0.0)),
        engineer=PlayerInput(move=Vec2(0.0, 1.0)),
    )
    for _ in range(90):
        session.step(move)
    paused = session.step(InputFrame(pause_pressed=True)).snapshot
    assert paused.phase is Phase.PAUSED

    opened = session.step(InputFrame(cancel_pressed=True))
    assert opened.snapshot.phase is Phase.PAUSED
    assert opened.snapshot.exit_confirm_open is True
    assert opened.snapshot.exit_confirm_highlight == 0
    assert opened.events == ()

    moved = session.step(InputFrame(menu_next_pressed=True))
    assert moved.snapshot.exit_confirm_highlight == 1

    result = session.step(InputFrame(confirm_pressed=True))
    assert result.snapshot.phase is Phase.TITLE
    assert result.snapshot == fresh_title
    assert result.events == (ReturnedToTitle(),)

    ignored_on_title = session.step(
        InputFrame(
            guard=PlayerInput(move=Vec2(1.0, 0.0)),
            pause_pressed=True,
        )
    )
    assert ignored_on_title.snapshot == fresh_title
    assert ignored_on_title.events == ()

    restarted = session.step(InputFrame(confirm_pressed=True))
    assert restarted.snapshot.phase is Phase.PLAYING
    assert restarted.snapshot.tick == 0
    assert restarted.snapshot.guard.position == fresh_title.guard.position
    assert restarted.snapshot.engineer.position == fresh_title.engineer.position
    assert restarted.snapshot.guard.position != paused.guard.position
    assert restarted.events == (GameStarted(),)


def test_exit_confirmation_can_be_cancelled_and_resumed_without_leaving() -> None:
    session = start_session()
    paused = session.step(InputFrame(pause_pressed=True)).snapshot
    assert paused.phase is Phase.PAUSED

    opened = session.step(InputFrame(cancel_pressed=True)).snapshot
    assert opened.phase is Phase.PAUSED
    assert opened.exit_confirm_open is True
    assert opened.exit_confirm_highlight == 0

    cancelled = session.step(InputFrame(confirm_pressed=True)).snapshot
    assert cancelled.phase is Phase.PAUSED
    assert cancelled.exit_confirm_open is False
    assert cancelled.exit_confirm_highlight == 0

    session.step(InputFrame(cancel_pressed=True))
    escaped = session.step(InputFrame(cancel_pressed=True)).snapshot
    assert escaped.phase is Phase.PAUSED
    assert escaped.exit_confirm_open is False

    session.step(InputFrame(cancel_pressed=True))
    resumed_result = session.step(InputFrame(pause_pressed=True))
    assert resumed_result.snapshot.phase is Phase.PLAYING
    assert resumed_result.snapshot.exit_confirm_open is False
    assert resumed_result.events == (GameResumed(),)


def test_exit_confirmation_requires_choosing_the_confirm_button() -> None:
    session = start_session()
    session.step(InputFrame(pause_pressed=True))
    session.step(InputFrame(cancel_pressed=True))

    moved = session.step(InputFrame(menu_next_pressed=True)).snapshot
    assert moved.exit_confirm_highlight == 1

    result = session.step(
        InputFrame(guard=PlayerInput(attack_pressed=True))
    )
    assert result.snapshot.phase is Phase.TITLE
    assert result.events == (ReturnedToTitle(),)


def test_snapshots_are_immutable_and_earlier_snapshots_do_not_change() -> None:
    session = start_session()
    snapshot = session.snapshot

    with pytest.raises(FrozenInstanceError):
        snapshot.tick = 99  # type: ignore[misc]
    with pytest.raises(FrozenInstanceError):
        snapshot.guard.position.x = 0.0  # type: ignore[misc]
    with pytest.raises(FrozenInstanceError):
        snapshot.guard.facing.y = 0.0  # type: ignore[misc]
    with pytest.raises(FrozenInstanceError):
        snapshot.phase = Phase.TITLE  # type: ignore[misc]

    session.step(InputFrame(guard=PlayerInput(move=Vec2(1.0, 0.0))))

    assert snapshot.tick == 0
    assert snapshot.guard.facing == Vec2(0.0, 1.0)
    assert session.snapshot is not snapshot


def test_identical_input_sequences_produce_identical_snapshots_and_events() -> None:
    directions = (
        Vec2(1.0, 0.0),
        Vec2(1.0, 1.0),
        Vec2(0.0, 1.0),
        Vec2(-1.0, 1.0),
        Vec2(-1.0, 0.0),
        Vec2(-1.0, -1.0),
        Vec2(0.0, -1.0),
        Vec2(1.0, -1.0),
        Vec2(),
    )

    frames = [InputFrame(confirm_pressed=True)]
    for index in range(240):
        guard_move = directions[(index // 7) % len(directions)]
        engineer_move = directions[(index // 11 + 3) % len(directions)]
        frame = InputFrame(
            guard=PlayerInput(move=guard_move),
            engineer=PlayerInput(move=engineer_move),
        )
        if index in (80, 85, 160):
            frame = replace(frame, pause_pressed=True)
        elif index == 165:
            frame = replace(frame, cancel_pressed=True)
        elif index == 170:
            frame = replace(frame, menu_next_pressed=True)
        elif index == 175:
            frame = replace(frame, confirm_pressed=True)
        elif index == 180:
            frame = replace(frame, confirm_pressed=True)
        frames.append(frame)

    first = GameSession()
    second = GameSession()
    first_results = [first.step(frame) for frame in frames]
    second_results = [second.step(frame) for frame in frames]

    assert first_results == second_results
    assert first.snapshot == second.snapshot
    assert first.events == second.events
    assert [event for result in first_results for event in result.events].count(GameStarted()) == 2


def test_rule_core_imports_neither_pygame_nor_random() -> None:
    completed = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import sys; import nightwatch.core; "
                "assert 'pygame' not in sys.modules; "
                "assert 'random' not in sys.modules"
            ),
        ],
        capture_output=True,
        text=True,
    )

    assert completed.returncode == 0, completed.stderr
