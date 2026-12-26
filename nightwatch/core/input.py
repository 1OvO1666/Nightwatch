from __future__ import annotations

from dataclasses import dataclass, replace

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
    hex_confirm_pressed: bool = False
    hex_select: int | None = None
    exit_confirm_choice: int | None = None


def combine_input_frames(
    base: InputFrame, overlay: InputFrame
) -> InputFrame:
    """Merge global single-step edges from two adapters.

    Player movement and actions always come from ``base`` (the keyboard).
    ``overlay`` contributes only menu/global edges, with OR for flags and the
    explicit selection fields winning when supplied.
    """
    return replace(
        base,
        confirm_pressed=base.confirm_pressed or overlay.confirm_pressed,
        cancel_pressed=base.cancel_pressed or overlay.cancel_pressed,
        pause_pressed=base.pause_pressed or overlay.pause_pressed,
        mute_pressed=base.mute_pressed or overlay.mute_pressed,
        menu_previous_pressed=(
            base.menu_previous_pressed or overlay.menu_previous_pressed
        ),
        menu_next_pressed=(
            base.menu_next_pressed or overlay.menu_next_pressed
        ),
        hex_confirm_pressed=(
            base.hex_confirm_pressed or overlay.hex_confirm_pressed
        ),
        hex_select=(
            overlay.hex_select
            if overlay.hex_select is not None
            else base.hex_select
        ),
        exit_confirm_choice=(
            overlay.exit_confirm_choice
            if overlay.exit_confirm_choice is not None
            else base.exit_confirm_choice
        ),
    )
