import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame

from nightwatch.app import FPS, GameApp
from nightwatch.core import FIXED_DT, Phase


def post_key(key: int) -> None:
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key))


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
