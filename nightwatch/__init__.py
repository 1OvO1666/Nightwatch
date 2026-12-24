"""Nightwatch: a two-player, single-keyboard survival game."""

from .core import (
    FIELD_HEIGHT,
    FIELD_WIDTH,
    FIXED_DT,
    FIXED_FPS,
    GameEvent,
    GamePaused,
    GameResumed,
    GameSession,
    GameSnapshot,
    GameStarted,
    GeneratorSnapshot,
    InputFrame,
    Phase,
    PlayerInput,
    PlayerSnapshot,
    ReturnedToTitle,
    Role,
    StepResult,
    TurretSnapshot,
    Vec2,
)

__version__ = "0.1.0"

__all__ = [
    "FIELD_HEIGHT",
    "FIELD_WIDTH",
    "FIXED_DT",
    "FIXED_FPS",
    "GameEvent",
    "GamePaused",
    "GameResumed",
    "GameSession",
    "GameSnapshot",
    "GameStarted",
    "GeneratorSnapshot",
    "InputFrame",
    "Phase",
    "PlayerInput",
    "PlayerSnapshot",
    "ReturnedToTitle",
    "Role",
    "StepResult",
    "TurretSnapshot",
    "Vec2",
]
