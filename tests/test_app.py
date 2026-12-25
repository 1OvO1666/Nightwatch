import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from nightwatch.audio import AudioPlayer, SOUND_NAMES
from nightwatch.app import FPS, GameApp
from nightwatch.core import FIXED_DT, Phase


def post_key(key: int) -> None:
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key))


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
