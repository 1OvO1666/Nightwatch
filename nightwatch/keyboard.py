"""The Pygame keyboard adapter.

Physical keys are translated into the semantic commands of :class:`InputFrame`.
Key presses and releases become single-step edges; the core never sees Pygame.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import pygame

from .core import InputFrame, PlayerInput, Vec2


class KeyState(Protocol):
    """The part of ``pygame.key.get_pressed()`` the adapter needs."""

    def __getitem__(self, key: int) -> bool: ...


@dataclass(slots=True)
class _PendingEdges:
    guard_attack: bool = False
    engineer_attack: bool = False
    guard_interact_pressed: bool = False
    guard_interact_released: bool = False
    engineer_interact_pressed: bool = False
    engineer_interact_released: bool = False
    engineer_place_turret: bool = False
    confirm: bool = False
    cancel: bool = False
    pause: bool = False
    mute: bool = False
    menu_previous: bool = False
    menu_next: bool = False
    guard_ultimate: bool = False
    engineer_ultimate: bool = False
    guard_weapon: int | None = None
    engineer_weapon: int | None = None
    hex_confirm: bool = False


_FALSE_EDGES = _PendingEdges()


class KeyboardInput:
    """Collects Pygame key events and produces one step's semantic input.

    Edges (``*_pressed`` / ``*_released``) are queued until a simulation step
    consumes them, so a key tapped between two fixed steps is never lost. Only
    the first step in a frame consumes edges; catch-up steps use held state
    alone and cannot toggle pause twice.
    """

    def __init__(self, *, esc_pauses: bool = True) -> None:
        self._pending = _PendingEdges()
        self.esc_pauses = esc_pauses

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            self._press(int(event.key))
        elif event.type == pygame.KEYUP:
            self._release(int(event.key))

    def _press(self, key: int) -> None:
        pending = self._pending
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            pending.confirm = True
            pending.engineer_attack = True
        elif key == pygame.K_ESCAPE:
            pending.cancel = True
        elif key == pygame.K_p:
            pending.pause = True
        elif key == pygame.K_m:
            pending.mute = True
        elif key == pygame.K_SPACE:
            pending.guard_attack = True
        elif key == pygame.K_e:
            pending.guard_interact_pressed = True
            pending.engineer_interact_pressed = True
        elif key == pygame.K_r:
            pending.engineer_place_turret = True
        elif key == pygame.K_q:
            pending.guard_ultimate = True
        elif key == pygame.K_u:
            pending.engineer_ultimate = True
        elif key == pygame.K_f:
            pending.hex_confirm = True
        elif pygame.K_1 <= key <= pygame.K_3:
            pending.guard_weapon = key - pygame.K_1
        elif pygame.K_7 <= key <= pygame.K_9:
            pending.engineer_weapon = key - pygame.K_7
        elif key in (pygame.K_w, pygame.K_UP):
            pending.menu_previous = True
        elif key in (pygame.K_s, pygame.K_DOWN):
            pending.menu_next = True

    def _release(self, key: int) -> None:
        if key == pygame.K_e:
            self._pending.guard_interact_released = True
            self._pending.engineer_interact_released = True

    def consume_frame(self, held: KeyState) -> InputFrame:
        """Return this step's frame with all pending edges, then clear them."""
        pending = self._pending
        self._pending = _PendingEdges()
        return self._build_frame(held, pending)

    def held_frame(self, held: KeyState) -> InputFrame:
        """Return a frame with held state only, leaving pending edges intact."""
        return self._build_frame(held, _FALSE_EDGES)

    def _build_frame(self, held: KeyState, edges: _PendingEdges) -> InputFrame:
        guard_x = int(bool(held[pygame.K_d])) - int(bool(held[pygame.K_a]))
        guard_y = int(bool(held[pygame.K_s])) - int(bool(held[pygame.K_w]))
        engineer_x = int(bool(held[pygame.K_RIGHT])) - int(bool(held[pygame.K_LEFT]))
        engineer_y = int(bool(held[pygame.K_DOWN])) - int(bool(held[pygame.K_UP]))
        interact_held = bool(held[pygame.K_e])
        engineer_enter_held = bool(held[pygame.K_RETURN] or held[pygame.K_KP_ENTER])

        return InputFrame(
            guard=PlayerInput(
                move=Vec2(float(guard_x), float(guard_y)),
                attack_held=bool(held[pygame.K_SPACE]),
                attack_pressed=edges.guard_attack,
                shield_held=bool(held[pygame.K_LSHIFT] or held[pygame.K_RSHIFT]),
                interact_held=interact_held,
                interact_pressed=edges.guard_interact_pressed,
                interact_released=edges.guard_interact_released,
                ultimate_pressed=edges.guard_ultimate,
                weapon_select=edges.guard_weapon,
            ),
            engineer=PlayerInput(
                move=Vec2(float(engineer_x), float(engineer_y)),
                attack_held=engineer_enter_held,
                attack_pressed=edges.engineer_attack,
                interact_held=interact_held,
                interact_pressed=edges.engineer_interact_pressed,
                interact_released=edges.engineer_interact_released,
                place_turret_pressed=edges.engineer_place_turret,
                ultimate_pressed=edges.engineer_ultimate,
                weapon_select=edges.engineer_weapon,
            ),
            confirm_pressed=edges.confirm,
            cancel_pressed=edges.cancel,
            pause_pressed=edges.pause or (edges.cancel and self.esc_pauses),
            mute_pressed=edges.mute,
            menu_previous_pressed=edges.menu_previous,
            menu_next_pressed=edges.menu_next,
            hex_confirm_pressed=edges.hex_confirm,
        )
