"""The Pygame application shell.

It collects keyboard and pointer input, drives :class:`GameSession` at a fixed
60 Hz with an accumulator, and hands immutable snapshots to the procedural
renderer.
"""

from __future__ import annotations

from pathlib import Path

import pygame

from .audio import AudioPlayer
from .core import FIXED_DT, GameSession, InputFrame, Phase
from .core.input import combine_input_frames
from .keyboard import KeyboardInput
from .mouse import PointerInput
from .render import (
    GAME_TITLE,
    QuitConfirmView,
    SETTINGS_ROW_COUNT,
    WINDOW_SIZE,
    Renderer,
    SettingsView,
)
from .savegame import default_save_path, load_snapshot, save_snapshot
from .ui import ButtonAction, active_buttons

FPS = 60
MAX_FRAME_SECONDS = 0.25
_STEP_EPSILON = 1e-12
_NOTICE_FRAMES = 180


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

    def __init__(self, *, save_path: Path | str | None = None) -> None:
        pygame.display.init()
        pygame.font.init()
        self.screen = pygame.display.set_mode(WINDOW_SIZE)
        pygame.display.set_caption(GAME_TITLE)
        _quiet_ime()
        self.clock = pygame.time.Clock()
        self.session = GameSession()
        self.esc_pauses = True
        self.keyboard = KeyboardInput(esc_pauses=self.esc_pauses)
        self.pointer = PointerInput()
        self.renderer = Renderer(self.screen)
        self.audio = AudioPlayer()
        self.fullscreen = False
        self.settings_open = False
        self.settings_index = 0
        self.quit_confirm_open = False
        self.quit_confirm_highlight = 0
        self.save_path = (
            Path(save_path) if save_path is not None else default_save_path()
        )
        self._notice: str | None = None
        self._notice_frames = 0
        self._accumulator = 0.0
        self._running = True
        self.draw()

    # -- notices -----------------------------------------------------------

    def _set_notice(self, text: str) -> None:
        self._notice = text
        self._notice_frames = _NOTICE_FRAMES

    # -- window ------------------------------------------------------------

    def set_fullscreen(self, fullscreen: bool) -> None:
        """Switch between the 1280x720 window and a scaled fullscreen view."""
        if fullscreen == self.fullscreen:
            return
        self.fullscreen = fullscreen
        flags = (pygame.FULLSCREEN | pygame.SCALED) if fullscreen else 0
        self.screen = pygame.display.set_mode(WINDOW_SIZE, flags)
        self.renderer.surface = self.screen
        _quiet_ime()
        self._set_notice("已切换到全屏" if fullscreen else "已返回窗口模式")

    # -- settings ----------------------------------------------------------

    def _handle_settings_key(self, key: int) -> None:
        if key in (pygame.K_ESCAPE, pygame.K_o):
            self.settings_open = False
        elif key in (pygame.K_w, pygame.K_UP):
            self.settings_index = (self.settings_index - 1) % SETTINGS_ROW_COUNT
        elif key in (pygame.K_s, pygame.K_DOWN):
            self.settings_index = (self.settings_index + 1) % SETTINGS_ROW_COUNT
        elif key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER):
            self._activate_settings_row(self.settings_index)

    def _activate_settings_row(self, index: int) -> None:
        if index == 0:
            self.set_fullscreen(not self.fullscreen)
        elif index == 1:
            self.esc_pauses = not self.esc_pauses
            self.keyboard.esc_pauses = self.esc_pauses
            self._set_notice(
                "Esc 暂停：开启" if self.esc_pauses else "Esc 暂停：关闭"
            )
        else:
            self.settings_open = False

    # -- save / load -------------------------------------------------------

    def quick_save(self) -> None:
        snapshot = self.session.snapshot
        if snapshot.phase not in (
            Phase.PLAYING,
            Phase.INTERMISSION,
            Phase.PAUSED,
        ):
            self._set_notice("当前不在可以存档的局面")
            return
        try:
            save_snapshot(snapshot, self.save_path)
        except (OSError, TypeError, ValueError):
            self._set_notice("存档失败：无法写入存档文件")
            return
        self._set_notice(f"已存档 · 第 {snapshot.wave} 波")

    def quick_load(self) -> None:
        try:
            snapshot = load_snapshot(self.save_path)
        except FileNotFoundError:
            self._set_notice("还没有存档")
            return
        except (OSError, ValueError, TypeError, KeyError):
            self._set_notice("存档无法读取")
            return
        self.session = GameSession.restore(snapshot)
        self.settings_open = False
        self._accumulator = 0.0
        self.keyboard = KeyboardInput(esc_pauses=self.esc_pauses)
        self.pointer.reset()
        self._set_notice(f"已读档 · 第 {snapshot.wave} 波")

    # -- pointer buttons ---------------------------------------------------

    def _active_buttons(self):
        return active_buttons(
            self.session.snapshot,
            settings_open=self.settings_open,
            quit_confirm_open=self.quit_confirm_open,
        )

    def _handle_pointer_action(self, action: ButtonAction) -> None:
        """Apply the app-owned part of a click; core edges stay queued."""
        phase = self.session.snapshot.phase
        if action is ButtonAction.OPEN_SETTINGS:
            if phase in (Phase.TITLE, Phase.PAUSED):
                self.settings_open = True
                self.settings_index = 0
        elif action is ButtonAction.TOGGLE_MUTE:
            if phase in (Phase.TITLE, Phase.PAUSED):
                self.audio.toggle_mute()
        elif action is ButtonAction.EXIT_APP:
            if phase is Phase.TITLE:
                self._running = False
            else:
                self._request_quit()
        elif action is ButtonAction.QUIT_APP_CANCEL:
            self.quit_confirm_open = False
        elif action is ButtonAction.QUIT_APP_ACCEPT:
            self._running = False
        elif action is ButtonAction.SETTINGS_FULLSCREEN:
            self._activate_settings_row(0)
        elif action is ButtonAction.SETTINGS_ESC_PAUSE:
            self._activate_settings_row(1)
        elif action is ButtonAction.SETTINGS_BACK:
            self._activate_settings_row(2)

    def _handle_pointer_event(self, event: pygame.event.Event) -> None:
        action = self.pointer.handle_event(event, self._active_buttons())
        if action is not None:
            self._handle_pointer_action(action)

    # -- quit confirmation -------------------------------------------------

    def _request_quit(self) -> bool:
        """Handle a window-close request; return True to close immediately."""
        if self.quit_confirm_open:
            return False
        phase = self.session.snapshot.phase
        if phase in (Phase.TITLE, Phase.VICTORY, Phase.DEFEAT):
            return True
        if phase in (Phase.PLAYING, Phase.INTERMISSION):
            result = self.session.step(InputFrame(pause_pressed=True))
            self.audio.play_events(result.events)
        self.settings_open = False
        self.keyboard = KeyboardInput(esc_pauses=self.esc_pauses)
        self.pointer.reset()
        self.quit_confirm_open = True
        self.quit_confirm_highlight = 0
        return False

    def _handle_quit_confirm_key(self, key: int) -> None:
        if key == pygame.K_ESCAPE:
            self.quit_confirm_open = False
        elif key in (pygame.K_w, pygame.K_UP, pygame.K_s, pygame.K_DOWN):
            self.quit_confirm_highlight = 1 - self.quit_confirm_highlight
        elif key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER):
            if self.quit_confirm_highlight == 1:
                self._running = False
            else:
                self.quit_confirm_open = False

    # -- event pump --------------------------------------------------------

    def pump_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                if self._request_quit():
                    self._running = False
                continue
            if event.type == pygame.WINDOWFOCUSGAINED:
                _quiet_ime()
            if event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN):
                self._handle_pointer_event(event)
                continue
            if event.type == pygame.KEYDOWN:
                if self.quit_confirm_open:
                    self._handle_quit_confirm_key(event.key)
                    continue
                if event.key == pygame.K_F11:
                    self.set_fullscreen(not self.fullscreen)
                    continue
                if event.key == pygame.K_F5:
                    self.quick_save()
                    continue
                if event.key == pygame.K_F9:
                    self.quick_load()
                    continue
                if self.settings_open:
                    self._handle_settings_key(event.key)
                    continue
                if event.key == pygame.K_o and self.session.snapshot.phase in (
                    Phase.TITLE,
                    Phase.PAUSED,
                ):
                    self.settings_open = True
                    self.settings_index = 0
                    continue
            if self.settings_open:
                continue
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
                frame = combine_input_frames(
                    self.keyboard.consume_frame(held),
                    self.pointer.consume_frame(),
                )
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
        settings = None
        if self.settings_open:
            settings = SettingsView(
                index=self.settings_index,
                fullscreen=self.fullscreen,
                esc_pauses=self.esc_pauses,
            )
        notice = self._notice if self._notice_frames > 0 else None
        quit_confirm = (
            QuitConfirmView(highlight=self.quit_confirm_highlight)
            if self.quit_confirm_open
            else None
        )
        self.renderer.draw(
            self.session.snapshot,
            muted=self.audio.muted,
            settings=settings,
            quit_confirm=quit_confirm,
            notice=notice,
            hovered=self.pointer.hovered_action,
        )
        pygame.display.flip()

    def run(self, *, max_frames: int | None = None) -> None:
        frames = 0
        while self._running and (max_frames is None or frames < max_frames):
            elapsed_ms = self.clock.tick(FPS)
            self.pump_events()
            self.advance(elapsed_ms / 1000.0)
            self.draw()
            if self._notice_frames > 0:
                self._notice_frames -= 1
            frames += 1


def main() -> int:
    app = GameApp()
    try:
        app.run()
    finally:
        pygame.quit()
    return 0
