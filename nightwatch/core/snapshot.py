from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from .geometry import Vec2


class Phase(Enum):
    TITLE = "title"
    PLAYING = "playing"
    PAUSED = "paused"


class Role(Enum):
    GUARD = "guard"
    ENGINEER = "engineer"


@dataclass(frozen=True, slots=True)
class PlayerSnapshot:
    role: Role
    position: Vec2
    facing: Vec2
    radius: float
    health: int
    max_health: int


@dataclass(frozen=True, slots=True)
class GeneratorSnapshot:
    position: Vec2
    radius: float
    health: int
    max_health: int


@dataclass(frozen=True, slots=True)
class TurretSnapshot:
    turret_id: int
    position: Vec2
    radius: float
    health: int
    max_health: int


@dataclass(frozen=True, slots=True)
class GameSnapshot:
    """Everything a renderer or test may observe about the current game."""

    phase: Phase
    tick: int
    guard: PlayerSnapshot
    engineer: PlayerSnapshot
    generator: GeneratorSnapshot
    scrap: int
    turrets: tuple[TurretSnapshot, ...] = ()

    @property
    def players(self) -> tuple[PlayerSnapshot, PlayerSnapshot]:
        return (self.guard, self.engineer)

    def player(self, role: Role) -> PlayerSnapshot:
        if role is Role.GUARD:
            return self.guard
        if role is Role.ENGINEER:
            return self.engineer
        raise ValueError(f"unknown role: {role!r}")
