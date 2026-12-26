from __future__ import annotations

from dataclasses import dataclass, replace

from .events import GameEvent, GamePaused, GameResumed, GameStarted, ReturnedToTitle
from .input import InputFrame
from .rules import _advance_intermission, _advance_world, initial_snapshot
from .snapshot import GameSnapshot, Phase


@dataclass(frozen=True, slots=True)
class StepResult:
    """The immutable outcome of advancing the session by one fixed step."""

    snapshot: GameSnapshot
    events: tuple[GameEvent, ...]


class GameSession:
    """The single entry point for observing and advancing the game rules."""

    def __init__(self) -> None:
        self._snapshot = initial_snapshot()
        self._events: tuple[GameEvent, ...] = ()

    @classmethod
    def restore(cls, snapshot: GameSnapshot) -> "GameSession":
        """Build a session that continues from a restored snapshot."""
        session = cls()
        session._snapshot = snapshot
        session._events = ()
        return session

    @property
    def snapshot(self) -> GameSnapshot:
        return self._snapshot

    @property
    def events(self) -> tuple[GameEvent, ...]:
        return self._events

    def step(self, frame: InputFrame | None = None) -> StepResult:
        if frame is None:
            frame = InputFrame()

        events: list[GameEvent] = []
        snapshot = self._snapshot

        if snapshot.phase is Phase.TITLE:
            if frame.confirm_pressed:
                snapshot = initial_snapshot(Phase.PLAYING)
                events.append(GameStarted())
        elif snapshot.phase in (Phase.PLAYING, Phase.INTERMISSION):
            if frame.pause_pressed and not (
                (snapshot.catalogue_open or snapshot.hex_choice is not None)
                and frame.cancel_pressed
            ):
                snapshot = replace(
                    snapshot,
                    phase=Phase.PAUSED,
                    paused_from=snapshot.phase,
                )
                events.append(GamePaused())
            elif snapshot.phase is Phase.INTERMISSION:
                snapshot, world_events = _advance_intermission(snapshot, frame)
                events.extend(world_events)
            else:
                snapshot, world_events = _advance_world(snapshot, frame)
                events.extend(world_events)
        elif snapshot.phase is Phase.PAUSED:
            if snapshot.exit_confirm_open:
                if frame.exit_confirm_choice in (0, 1):
                    if frame.exit_confirm_choice == 1:
                        snapshot = initial_snapshot()
                        events.append(ReturnedToTitle())
                    else:
                        snapshot = replace(
                            snapshot,
                            exit_confirm_open=False,
                            exit_confirm_highlight=0,
                        )
                elif frame.cancel_pressed:
                    snapshot = replace(
                        snapshot,
                        exit_confirm_open=False,
                        exit_confirm_highlight=0,
                    )
                elif frame.menu_previous_pressed or frame.menu_next_pressed:
                    snapshot = replace(
                        snapshot,
                        exit_confirm_highlight=1 - snapshot.exit_confirm_highlight,
                    )
                elif frame.pause_pressed:
                    snapshot = replace(
                        snapshot,
                        phase=snapshot.paused_from or Phase.PLAYING,
                        paused_from=None,
                        exit_confirm_open=False,
                        exit_confirm_highlight=0,
                    )
                    events.append(GameResumed())
                elif (
                    frame.confirm_pressed
                    or frame.guard.attack_pressed
                    or frame.engineer.attack_pressed
                ):
                    if snapshot.exit_confirm_highlight == 1:
                        snapshot = initial_snapshot()
                        events.append(ReturnedToTitle())
                    else:
                        snapshot = replace(
                            snapshot,
                            exit_confirm_open=False,
                            exit_confirm_highlight=0,
                        )
            elif frame.cancel_pressed:
                snapshot = replace(
                    snapshot,
                    exit_confirm_open=True,
                    exit_confirm_highlight=0,
                )
            elif frame.pause_pressed:
                snapshot = replace(
                    snapshot,
                    phase=snapshot.paused_from or Phase.PLAYING,
                    paused_from=None,
                )
                events.append(GameResumed())
        elif snapshot.phase in (Phase.VICTORY, Phase.DEFEAT):
            if frame.confirm_pressed:
                snapshot = initial_snapshot(Phase.PLAYING)
                events.append(GameStarted())
            elif frame.cancel_pressed:
                snapshot = initial_snapshot()
                events.append(ReturnedToTitle())

        self._snapshot = snapshot
        self._events = tuple(events)
        return StepResult(snapshot=snapshot, events=self._events)
