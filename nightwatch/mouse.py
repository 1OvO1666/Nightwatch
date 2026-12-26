"""The Pygame pointer adapter for clickable menu and in-game buttons."""

from __future__ import annotations

from dataclasses import dataclass

import pygame

from .core import InputFrame
from .ui import Button, ButtonAction, button_at, hex_card_index


@dataclass(slots=True)
class _PendingPointerEdges:
    confirm: bool = False
    cancel: bool = False
    pause: bool = False
    hex_confirm: bool = False
    hex_select: int | None = None
    exit_confirm_choice: int | None = None


@dataclass(slots=True)
class _PointerState:
    hovered: ButtonAction | None = None
    pending: _PendingPointerEdges | None = None


class PointerInput:
    """Turn left clicks on a visible button into core-facing input edges.

    App-level button actions (settings, mute, immediate exit) are still
    returned to the caller, while core-owned actions are queued until the next
    fixed simulation step.
    """

    def __init__(self) -> None:
        self._state = _PointerState(pending=_PendingPointerEdges())

    @property
    def hovered_action(self) -> ButtonAction | None:
        return self._state.hovered

    def reset(self) -> None:
        self._state = _PointerState(pending=_PendingPointerEdges())

    def clear_hover(self) -> None:
        self._state.hovered = None

    def handle_event(
        self, event: pygame.event.Event, buttons: tuple[Button, ...]
    ) -> ButtonAction | None:
        """Track hover and return the action of a left-button press, if any."""
        if event.type == pygame.MOUSEMOTION:
            button = button_at(buttons, event.pos)
            self._state.hovered = button.action if button is not None else None
            return None
        if event.type == pygame.MOUSEBUTTONDOWN and int(event.button) == 1:
            button = button_at(buttons, event.pos)
            self._state.hovered = button.action if button is not None else None
            if button is None:
                return None
            self._queue(button.action)
            return button.action
        return None

    def _queue(self, action: ButtonAction) -> None:
        pending = self._state.pending
        if pending is None:
            pending = _PendingPointerEdges()
            self._state.pending = pending
        if action in (ButtonAction.START_GAME, ButtonAction.RESULT_RETRY):
            pending.confirm = True
        elif action in (ButtonAction.PAUSE, ButtonAction.RESUME):
            pending.pause = True
        elif action in (
            ButtonAction.RETURN_TO_TITLE,
            ButtonAction.HEX_SKIP,
            ButtonAction.RESULT_TITLE,
        ):
            pending.cancel = True
        elif action is ButtonAction.HEX_CONFIRM:
            pending.hex_confirm = True
        elif (card_index := hex_card_index(action)) is not None:
            pending.hex_select = card_index
        elif action is ButtonAction.EXIT_CONFIRM_CANCEL:
            pending.exit_confirm_choice = 0
        elif action is ButtonAction.EXIT_CONFIRM_ACCEPT:
            pending.exit_confirm_choice = 1

    def consume_frame(self) -> InputFrame:
        """Return queued core-facing edges and clear them for the next step."""
        pending = self._state.pending
        self._state.pending = _PendingPointerEdges()
        if pending is None:
            return InputFrame()
        return InputFrame(
            confirm_pressed=pending.confirm,
            cancel_pressed=pending.cancel,
            pause_pressed=pending.pause,
            hex_confirm_pressed=pending.hex_confirm,
            hex_select=pending.hex_select,
            exit_confirm_choice=pending.exit_confirm_choice,
        )
