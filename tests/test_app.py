import os
from dataclasses import replace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from nightwatch.audio import AudioPlayer, SOUND_NAMES
from nightwatch.app import FPS, GameApp
from nightwatch.core import (
    FIXED_DT,
    GameSession,
    HexChoiceSnapshot,
    HexKind,
    HexOfferSnapshot,
    Phase,
)
from nightwatch.savegame import load_snapshot
from nightwatch.ui import ButtonAction, active_buttons


def post_key(key: int) -> None:
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key))


def click_button(app: GameApp, action: ButtonAction) -> None:
    buttons = active_buttons(
        app.session.snapshot,
        settings_open=app.settings_open,
        quit_confirm_open=app.quit_confirm_open,
    )
    button = next(button for button in buttons if button.action is action)
    x, y, width, height = button.rect
    position = (x + width // 2, y + height // 2)
    pygame.event.post(
        pygame.event.Event(pygame.MOUSEMOTION, pos=position, rel=(0, 0))
    )
    pygame.event.post(
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=position, button=1)
    )
    app.pump_events()


class FakeSound:
    def __init__(self) -> None:
        self.plays = 0

    def play(self) -> None:
        self.plays += 1


def test_headless_app_opens_a_1280x720_window_and_enters_the_field_on_enter() -> None:
    app = GameApp()
    try:
        assert FPS == 60
        assert app.screen.get_size() == (1280, 720)
        assert pygame.display.get_caption()[0] == "守夜人 / Nightwatch"
        assert app.session.snapshot.phase is Phase.TITLE

        app.draw()

        post_key(pygame.K_RETURN)
        app.pump_events()
        app.advance(FIXED_DT)

        assert app.session.snapshot.phase is Phase.PLAYING
        assert app.session.snapshot.tick == 0
        assert app.session.snapshot.wave == 1
        assert len(app.session.snapshot.spawn_warnings) == 1
        app.draw()

        app.run(max_frames=2)
        assert app.session.snapshot.phase is Phase.PLAYING
    finally:
        pygame.quit()


def test_headless_app_treats_pause_presses_as_single_step_edges() -> None:
    app = GameApp()
    try:
        post_key(pygame.K_RETURN)
        app.pump_events()
        app.advance(FIXED_DT)
        assert app.session.snapshot.phase is Phase.PLAYING

        app.advance(FIXED_DT)
        assert app.session.snapshot.tick == 1
        before_pause = app.session.snapshot

        post_key(pygame.K_p)
        app.pump_events()
        app.advance(FIXED_DT * 3)

        paused = app.session.snapshot
        assert paused.phase is Phase.PAUSED
        assert paused.tick == before_pause.tick
        assert paused.guard.position == before_pause.guard.position

        app.advance(FIXED_DT * 4)
        assert app.session.snapshot == paused

        post_key(pygame.K_p)
        app.pump_events()
        app.advance(FIXED_DT)
        resumed = app.session.snapshot
        assert resumed.phase is Phase.PLAYING
        assert resumed.tick == paused.tick
        assert resumed.guard.position == paused.guard.position

        app.advance(FIXED_DT)
        assert app.session.snapshot.tick == paused.tick + 1
    finally:
        pygame.quit()


def test_headless_app_m_mutes_only_in_title_or_pause_without_changing_snapshot() -> None:
    app = GameApp()
    try:
        assert app.audio.muted is False
        title = app.session.snapshot

        post_key(pygame.K_m)
        app.pump_events()
        app.advance(FIXED_DT)
        assert app.audio.muted is True
        assert app.session.snapshot == title

        post_key(pygame.K_m)
        app.pump_events()
        app.advance(FIXED_DT)
        assert app.audio.muted is False

        post_key(pygame.K_RETURN)
        app.pump_events()
        app.advance(FIXED_DT)
        assert app.session.snapshot.phase is Phase.PLAYING
        before = app.session.snapshot

        post_key(pygame.K_m)
        app.pump_events()
        app.advance(FIXED_DT)
        assert app.audio.muted is False
        assert app.session.snapshot.tick == before.tick + 1

        post_key(pygame.K_p)
        app.pump_events()
        app.advance(FIXED_DT)
        paused = app.session.snapshot
        assert paused.phase is Phase.PAUSED

        post_key(pygame.K_m)
        app.pump_events()
        app.advance(FIXED_DT)
        assert app.audio.muted is True
        assert app.session.snapshot == paused

        post_key(pygame.K_p)
        app.pump_events()
        app.advance(FIXED_DT)
        assert app.session.snapshot.phase is Phase.PLAYING
        assert app.audio.muted is True
    finally:
        pygame.quit()


def test_headless_app_restarts_with_sound_unmuted() -> None:
    app = GameApp()
    try:
        app.audio.toggle_mute()
        assert app.audio.muted is True
    finally:
        pygame.quit()

    restarted = GameApp()
    try:
        assert restarted.audio.muted is False
    finally:
        pygame.quit()


def test_headless_app_routes_domain_events_to_audio_and_respects_its_mute() -> None:
    app = GameApp()
    try:
        sounds = {name: FakeSound() for name in SOUND_NAMES}
        app.audio = AudioPlayer(sounds=sounds)

        post_key(pygame.K_m)
        app.pump_events()
        app.advance(FIXED_DT)
        assert app.audio.muted is True

        post_key(pygame.K_RETURN)
        app.pump_events()
        app.advance(FIXED_DT)
        assert app.session.snapshot.phase is Phase.PLAYING

        post_key(pygame.K_RETURN)
        app.pump_events()
        app.advance(FIXED_DT)
        assert sounds["pulse"].plays == 0

        post_key(pygame.K_p)
        app.pump_events()
        app.advance(FIXED_DT)
        assert app.session.snapshot.phase is Phase.PAUSED
        post_key(pygame.K_m)
        app.pump_events()
        app.advance(FIXED_DT)
        assert app.audio.muted is False

        post_key(pygame.K_p)
        app.pump_events()
        app.advance(FIXED_DT)
        post_key(pygame.K_SPACE)
        app.pump_events()
        app.advance(FIXED_DT)
        assert sounds["slash"].plays == 1

        for _ in range(25):
            app.advance(FIXED_DT)
        assert app.session.snapshot.engineer.attack_cooldown_ticks == 0
        post_key(pygame.K_RETURN)
        app.pump_events()
        app.advance(FIXED_DT)
        assert sounds["pulse"].plays == 1
    finally:
        pygame.quit()


def test_m_uses_the_phase_left_by_earlier_edges_in_the_same_frame() -> None:
    app = GameApp()
    try:
        post_key(pygame.K_RETURN)
        app.pump_events()
        app.advance(FIXED_DT)
        assert app.session.snapshot.phase is Phase.PLAYING

        post_key(pygame.K_p)
        post_key(pygame.K_m)
        app.pump_events()
        app.advance(FIXED_DT)
        assert app.session.snapshot.phase is Phase.PAUSED
        assert app.audio.muted is True

        post_key(pygame.K_p)
        post_key(pygame.K_m)
        app.pump_events()
        app.advance(FIXED_DT)
        assert app.session.snapshot.phase is Phase.PLAYING
        assert app.audio.muted is True
    finally:
        pygame.quit()


def test_app_switches_text_input_off_at_startup_and_when_focus_returns(
    monkeypatch,
) -> None:
    # A Windows IME in composition mode turns unmodified letter keys into
    # TEXTEDITING events; SDL text input must stay off for the game's keys
    # (WASD, P, Esc, ...) to keep arriving as KEYDOWN events.
    calls: list[str] = []
    stop_text_input = pygame.key.stop_text_input

    def recording_stop_text_input() -> None:
        calls.append("stop")
        stop_text_input()

    monkeypatch.setattr(pygame.key, "stop_text_input", recording_stop_text_input)

    app = GameApp()
    try:
        assert calls == ["stop"], "startup must disable IME text input"

        pygame.event.clear()
        calls.clear()
        pygame.event.post(pygame.event.Event(pygame.WINDOWFOCUSGAINED))
        app.pump_events()

        assert calls == ["stop"], "focus gained must disable IME text input again"
    finally:
        pygame.quit()


def test_f11_toggles_fullscreen_and_back(monkeypatch) -> None:
    app = GameApp()
    try:
        calls = []
        original_screen = app.screen

        def recording_set_mode(size, flags=0):
            calls.append((tuple(size), flags))
            return original_screen

        monkeypatch.setattr(pygame.display, "set_mode", recording_set_mode)

        post_key(pygame.K_F11)
        app.pump_events()
        assert app.fullscreen is True
        assert calls[-1][0] == (1280, 720)
        assert calls[-1][1] & pygame.FULLSCREEN

        post_key(pygame.K_F11)
        app.pump_events()
        assert app.fullscreen is False
        assert calls[-1][1] == 0
    finally:
        pygame.quit()


def test_o_opens_settings_and_space_toggles_the_esc_pause_setting() -> None:
    app = GameApp()
    try:
        post_key(pygame.K_o)
        app.pump_events()
        assert app.settings_open is True

        post_key(pygame.K_s)
        app.pump_events()
        assert app.settings_index == 1

        post_key(pygame.K_SPACE)
        app.pump_events()
        assert app.esc_pauses is False
        assert app.keyboard.esc_pauses is False

        post_key(pygame.K_SPACE)
        app.pump_events()
        assert app.esc_pauses is True
        assert app.keyboard.esc_pauses is True

        post_key(pygame.K_ESCAPE)
        app.pump_events()
        assert app.settings_open is False
        assert app.session.snapshot.phase is Phase.TITLE
    finally:
        pygame.quit()


def test_escape_in_play_pauses_and_exit_needs_confirmation() -> None:
    app = GameApp()
    try:
        post_key(pygame.K_RETURN)
        app.pump_events()
        app.advance(FIXED_DT)
        assert app.session.snapshot.phase is Phase.PLAYING

        post_key(pygame.K_ESCAPE)
        app.pump_events()
        app.advance(FIXED_DT)
        assert app.session.snapshot.phase is Phase.PAUSED

        post_key(pygame.K_ESCAPE)
        app.pump_events()
        app.advance(FIXED_DT)
        assert app.session.snapshot.phase is Phase.PAUSED
        assert app.session.snapshot.exit_confirm_open is True
        assert app.session.snapshot.exit_confirm_highlight == 0

        post_key(pygame.K_ESCAPE)
        app.pump_events()
        app.advance(FIXED_DT)
        assert app.session.snapshot.phase is Phase.PAUSED
        assert app.session.snapshot.exit_confirm_open is False

        post_key(pygame.K_ESCAPE)
        app.pump_events()
        app.advance(FIXED_DT)
        assert app.session.snapshot.exit_confirm_open is True

        post_key(pygame.K_s)
        app.pump_events()
        app.advance(FIXED_DT)
        assert app.session.snapshot.exit_confirm_highlight == 1

        post_key(pygame.K_RETURN)
        app.pump_events()
        app.advance(FIXED_DT)
        assert app.session.snapshot.phase is Phase.TITLE
    finally:
        pygame.quit()


def test_closing_the_window_during_a_run_asks_for_confirmation() -> None:
    app = GameApp()
    try:
        post_key(pygame.K_RETURN)
        app.pump_events()
        app.advance(FIXED_DT)
        assert app.session.snapshot.phase is Phase.PLAYING

        pygame.event.post(pygame.event.Event(pygame.QUIT))
        app.pump_events()
        assert app._running is True
        assert app.quit_confirm_open is True
        assert app.session.snapshot.phase is Phase.PAUSED

        post_key(pygame.K_ESCAPE)
        app.pump_events()
        assert app.quit_confirm_open is False
        assert app._running is True

        pygame.event.post(pygame.event.Event(pygame.QUIT))
        app.pump_events()
        assert app.quit_confirm_open is True
        post_key(pygame.K_s)
        post_key(pygame.K_RETURN)
        app.pump_events()
        assert app._running is False
    finally:
        pygame.quit()


def test_closing_the_window_on_the_title_screen_quits_immediately() -> None:
    app = GameApp()
    try:
        pygame.event.post(pygame.event.Event(pygame.QUIT))
        app.pump_events()
        assert app._running is False
        assert app.quit_confirm_open is False
    finally:
        pygame.quit()


def test_turning_off_the_esc_pause_setting_leaves_play_running() -> None:
    app = GameApp()
    try:
        app.esc_pauses = False
        app.keyboard.esc_pauses = False
        post_key(pygame.K_RETURN)
        app.pump_events()
        app.advance(FIXED_DT)
        tick = app.session.snapshot.tick

        post_key(pygame.K_ESCAPE)
        app.pump_events()
        app.advance(FIXED_DT)

        assert app.session.snapshot.phase is Phase.PLAYING
        assert app.session.snapshot.tick == tick + 1
    finally:
        pygame.quit()


def test_f5_saves_and_f9_restores_the_run_through_the_app(tmp_path) -> None:
    path = tmp_path / "save.json"
    app = GameApp(save_path=path)
    try:
        post_key(pygame.K_RETURN)
        app.pump_events()
        app.advance(FIXED_DT * 5)
        saved = app.session.snapshot
        assert saved.phase is Phase.PLAYING

        post_key(pygame.K_F5)
        app.pump_events()
        assert path.exists()
        assert load_snapshot(path) == saved
        assert "已存档" in (app._notice or "")

        app.advance(FIXED_DT * 10)
        assert app.session.snapshot != saved

        post_key(pygame.K_F9)
        app.pump_events()
        assert app.session.snapshot == saved
        assert "已读档" in (app._notice or "")

        app.advance(FIXED_DT)
        assert app.session.snapshot.tick == saved.tick + 1
    finally:
        pygame.quit()


def test_f9_with_a_broken_save_shows_a_notice_instead_of_crashing(tmp_path) -> None:
    path = tmp_path / "save.json"
    path.write_text("not json", encoding="utf-8")
    app = GameApp(save_path=path)
    try:
        before = app.session.snapshot
        post_key(pygame.K_F9)
        app.pump_events()

        assert app.session.snapshot == before
        assert app._notice == "存档无法读取"
    finally:
        pygame.quit()


def test_mouse_buttons_start_pause_resume_and_return_to_title_through_confirm() -> None:
    app = GameApp()
    try:
        assert app.session.snapshot.phase is Phase.TITLE
        click_button(app, ButtonAction.START_GAME)
        app.advance(FIXED_DT)
        assert app.session.snapshot.phase is Phase.PLAYING
        assert app.session.snapshot.wave == 1

        click_button(app, ButtonAction.PAUSE)
        app.advance(FIXED_DT)
        paused = app.session.snapshot
        assert paused.phase is Phase.PAUSED
        app.advance(FIXED_DT * 3)
        assert app.session.snapshot == paused

        click_button(app, ButtonAction.RESUME)
        app.advance(FIXED_DT)
        assert app.session.snapshot.phase is Phase.PLAYING

        click_button(app, ButtonAction.PAUSE)
        app.advance(FIXED_DT)
        click_button(app, ButtonAction.RETURN_TO_TITLE)
        app.advance(FIXED_DT)
        assert app.session.snapshot.exit_confirm_open is True

        click_button(app, ButtonAction.EXIT_CONFIRM_CANCEL)
        app.advance(FIXED_DT)
        assert app.session.snapshot.phase is Phase.PAUSED
        assert app.session.snapshot.exit_confirm_open is False

        click_button(app, ButtonAction.RETURN_TO_TITLE)
        app.advance(FIXED_DT)
        click_button(app, ButtonAction.EXIT_CONFIRM_ACCEPT)
        app.advance(FIXED_DT)
        assert app.session.snapshot.phase is Phase.TITLE
    finally:
        pygame.quit()


def test_mouse_title_buttons_open_settings_toggle_mute_and_exit() -> None:
    app = GameApp()
    try:
        title = app.session.snapshot
        click_button(app, ButtonAction.TOGGLE_MUTE)
        assert app.audio.muted is True
        assert app.session.snapshot == title

        click_button(app, ButtonAction.OPEN_SETTINGS)
        assert app.settings_open is True
        assert app.settings_index == 0

        click_button(app, ButtonAction.SETTINGS_ESC_PAUSE)
        assert app.esc_pauses is False
        assert app.keyboard.esc_pauses is False
        click_button(app, ButtonAction.SETTINGS_ESC_PAUSE)
        assert app.esc_pauses is True

        click_button(app, ButtonAction.SETTINGS_BACK)
        assert app.settings_open is False

        click_button(app, ButtonAction.EXIT_APP)
        assert app._running is False
        assert app.quit_confirm_open is False
    finally:
        pygame.quit()


def test_mouse_pause_exit_button_asks_for_confirmation_and_can_close_the_app() -> None:
    app = GameApp()
    try:
        click_button(app, ButtonAction.START_GAME)
        app.advance(FIXED_DT)
        click_button(app, ButtonAction.PAUSE)
        app.advance(FIXED_DT)

        click_button(app, ButtonAction.EXIT_APP)
        assert app.quit_confirm_open is True
        assert app._running is True
        assert app.session.snapshot.phase is Phase.PAUSED

        click_button(app, ButtonAction.QUIT_APP_CANCEL)
        assert app.quit_confirm_open is False
        assert app._running is True
        assert app.session.snapshot.phase is Phase.PAUSED

        click_button(app, ButtonAction.EXIT_APP)
        assert app.quit_confirm_open is True
        click_button(app, ButtonAction.QUIT_APP_ACCEPT)
        assert app._running is False
    finally:
        pygame.quit()


def test_mouse_selects_and_confirms_a_hex_while_space_and_enter_do_nothing() -> None:
    app = GameApp()
    try:
        click_button(app, ButtonAction.START_GAME)
        app.advance(FIXED_DT)
        choice = HexChoiceSnapshot(
            offers=(
                HexOfferSnapshot(HexKind.POWER, 1),
                HexOfferSnapshot(HexKind.HASTE, 2),
                HexOfferSnapshot(HexKind.LUCK, 3),
            ),
            highlight=0,
        )
        app.session = GameSession.restore(
            replace(app.session.snapshot, hex_choice=choice, kills=25)
        )
        frozen_tick = app.session.snapshot.tick
        assert ButtonAction.PAUSE not in {
            button.action
            for button in active_buttons(app.session.snapshot)
        }

        click_button(app, ButtonAction.HEX_CARD_2)
        app.advance(FIXED_DT)
        selected = app.session.snapshot
        assert selected.hex_choice is not None
        assert selected.hex_choice.highlight == 2
        assert selected.tick == frozen_tick

        post_key(pygame.K_SPACE)
        post_key(pygame.K_RETURN)
        app.pump_events()
        app.advance(FIXED_DT * 2)
        ignored = app.session.snapshot
        assert ignored.hex_choice is not None
        assert ignored.hex_levels == selected.hex_levels
        assert ignored.tick == frozen_tick

        click_button(app, ButtonAction.HEX_CONFIRM)
        app.advance(FIXED_DT)
        chosen = app.session.snapshot
        assert chosen.hex_choice is None
        assert chosen.hex_level(HexKind.LUCK) == 3
        assert chosen.hex_level(HexKind.POWER) == 0

        # The dedicated F key is still a keyboard path to the same button.
        app.session = GameSession.restore(
            replace(
                chosen,
                hex_choice=HexChoiceSnapshot(
                    offers=(HexOfferSnapshot(HexKind.POWER, 1),),
                    highlight=0,
                ),
            )
        )
        post_key(pygame.K_f)
        app.pump_events()
        app.advance(FIXED_DT)
        assert app.session.snapshot.hex_choice is None
        assert app.session.snapshot.hex_level(HexKind.POWER) == 1
    finally:
        pygame.quit()
