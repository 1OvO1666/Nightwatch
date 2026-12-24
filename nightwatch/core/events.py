from __future__ import annotations

from dataclasses import dataclass

from .geometry import Vec2
from .snapshot import Role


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


@dataclass(frozen=True, slots=True)
class GuardSlashed:
    """The guard swung a cone attack."""

    position: Vec2
    facing: Vec2


@dataclass(frozen=True, slots=True)
class EnemyDefeated:
    """A monster was killed and its scrap reward was added to the shared pool."""

    enemy_id: int
    position: Vec2


@dataclass(frozen=True, slots=True)
class PulseFired:
    """The engineer fired one pulse projectile."""

    position: Vec2
    direction: Vec2


@dataclass(frozen=True, slots=True)
class PulseHit:
    """A pulse projectile hit the first monster on its path and vanished."""

    position: Vec2


@dataclass(frozen=True, slots=True)
class IntermissionStarted:
    """A wave was cleared and the no-countdown intermission began."""

    wave: int


@dataclass(frozen=True, slots=True)
class GameWon:
    """The tenth wave was cleared and dawn arrived."""


@dataclass(frozen=True, slots=True)
class GameLost:
    """The generator reached zero health."""


@dataclass(frozen=True, slots=True)
class PlayerReadyToggled:
    """A player toggled their ready state during an intermission."""

    role: Role
    ready: bool


@dataclass(frozen=True, slots=True)
class WaveStarted:
    """Both players readied and the next wave began."""

    wave: int


GameEvent = (
    GameStarted
    | GamePaused
    | GameResumed
    | ReturnedToTitle
    | GuardSlashed
    | EnemyDefeated
    | PulseFired
    | PulseHit
    | IntermissionStarted
    | GameWon
    | GameLost
    | PlayerReadyToggled
    | WaveStarted
)
