from __future__ import annotations

from dataclasses import dataclass

from .geometry import Vec2


@dataclass(frozen=True, slots=True)
class PlayerInput:
    """Semantic commands for one player during a single simulation step."""

    move: Vec2 = Vec2()
    attack_held: bool = False
    attack_pressed: bool = False
    shield_held: bool = False
    interact_held: bool = False
    interact_pressed: bool = False
    interact_released: bool = False
    place_turret_pressed: bool = False
    ultimate_pressed: bool = False
    weapon_select: int | None = None


@dataclass(frozen=True, slots=True)
class InputFrame:
    """The semantic input visible to the simulation for one fixed step.

    ``*_pressed`` and ``*_released`` fields are edges for exactly one step.
    The keyboard adapter produces them from key events; the core does not need
    to remember which keys were down on previous steps.
    """

    guard: PlayerInput = PlayerInput()
    engineer: PlayerInput = PlayerInput()
    confirm_pressed: bool = False
    cancel_pressed: bool = False
    pause_pressed: bool = False
    mute_pressed: bool = False
    menu_previous_pressed: bool = False
    menu_next_pressed: bool = False
