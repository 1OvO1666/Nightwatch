from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class GameStarted:
    """A fresh game was started from the title screen."""


@dataclass(frozen=True, slots=True)
class GamePaused:
    """Active play was paused."""


@dataclass(frozen=True, slots=True)
class GameResumed:
    """A paused game resumed without losing simulation time."""


@dataclass(frozen=True, slots=True)
class ReturnedToTitle:
    """The session left play and reset itself to the title screen."""


GameEvent = GameStarted | GamePaused | GameResumed | ReturnedToTitle
