"""The Pygame application shell.

It collects keyboard input, drives :class:`GameSession` at a fixed 60 Hz with
an accumulator, and hands immutable snapshots to the procedural renderer.
"""

from __future__ import annotations

import pygame

from .audio import AudioPlayer
from .core import FIXED_DT, GameSession, Phase
from .keyboard import KeyboardInput
from .render import GAME_TITLE, WINDOW_SIZE, Renderer

FPS = 60
MAX_FRAME_SECONDS = 0.25
_STEP_EPSILON = 1e-12


def _quiet_ime() -> None:
    """Detach the window from the OS input method (IME).

    Pygame enables SDL text input by default. On Windows, a Chinese IME in
    composition mode then turns gameplay keys such as WASD, P and Esc into
    text-editing events instead of ``KEYDOWN``, so the game never sees them.
    Nightwatch accepts no typed text; switching text input off keeps the
    physical keys as keys. SDL only detaches the IME from the focused window,
    so this is also applied whenever the window regains focus.
    """
    pygame.key.stop_text_input()


class GameApp:
    """Window, clock and input loop around the pure-Python rules core."""

    def __init__(self) -> None:
        pygame.display.init()
        pygame.font.init()
        self.screen = pygame.display.set_mode(WINDOW_SIZE)
        pygame.display.set_caption(GAME_TITLE)
        _quiet_ime()
        self.clock = pygame.time.Clock()
        self.session = GameSession()
        self.keyboard = KeyboardInput()
        self.renderer = Renderer(self.screen)
        self.audio = AudioPlayer()
        self._accumulator = 0.0
        self._running = True
        self.draw()

    def pump_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self._running = False
                continue
            if event.type == pygame.WINDOWFOCUSGAINED:
                _quiet_ime()
            self.keyboard.handle_event(event)

    def advance(self, elapsed_seconds: float) -> None:
        """Advance the session by whole fixed steps owed for this frame.

        Key-press edges are consumed by the first fixed step only. Any extra
        catch-up steps see held keys but no repeated presses, so a single P
        press can never toggle pause twice inside one rendered frame.
        """
        self._accumulator = min(
            self._accumulator + max(0.0, elapsed_seconds), MAX_FRAME_SECONDS
        )
        held = pygame.key.get_pressed()
        first_step = True
        while self._accumulator + _STEP_EPSILON >= FIXED_DT:
            self._accumulator -= FIXED_DT
            if self._accumulator < 0.0:
                self._accumulator = 0.0
            if first_step:
                frame = self.keyboard.consume_frame(held)
                first_step = False
            else:
                frame = self.keyboard.held_frame(held)
            result = self.session.step(frame)
            if frame.mute_pressed and result.snapshot.phase in (
                Phase.TITLE,
                Phase.PAUSED,
            ):
                self.audio.toggle_mute()
            self.audio.play_events(result.events)

    def draw(self) -> None:
        self.renderer.draw(
            self.session.snapshot, muted=self.audio.muted
        )
        pygame.display.flip()

    def run(self, *, max_frames: int | None = None) -> None:
        frames = 0
        while self._running and (max_frames is None or frames < max_frames):
            elapsed_ms = self.clock.tick(FPS)
            self.pump_events()
            self.advance(elapsed_ms / 1000.0)
            self.draw()
            frames += 1


def main() -> int:
    app = GameApp()
    try:
        app.run()
    finally:
        pygame.quit()
    return 0
