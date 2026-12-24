import pygame

from nightwatch.core import GameSession, InputFrame, PlayerInput, Vec2
from nightwatch.render import (
    GAME_TITLE,
    PAUSE_CONTROLS,
    TITLE_CONTROLS,
    WINDOW_SIZE,
    Renderer,
)


def frame_bytes(surface: pygame.Surface) -> bytes:
    return pygame.image.tobytes(surface, "RGB")


def test_title_copy_names_the_game_and_lists_the_implemented_controls() -> None:
    assert GAME_TITLE == "守夜人 / Nightwatch"
    assert WINDOW_SIZE == (1280, 720)

    controls = {hint.keys: hint.action for hint in TITLE_CONTROLS}
    assert set(controls) == {"Enter", "W A S D", "方向键", "P", "Esc"}
    assert "开始" in controls["Enter"]
    assert "守卫" in controls["W A S D"]
    assert "工程师" in controls["方向键"]
    assert "暂停" in controls["P"]
    assert "标题" in controls["Esc"]

    pause_controls = {hint.keys: hint.action for hint in PAUSE_CONTROLS}
    assert set(pause_controls) == set(controls)
    assert "P" in pause_controls
    assert "Esc" in pause_controls
    assert "继续" in pause_controls["P"]
    assert "标题" in pause_controls["Esc"]


def test_renderer_draws_title_field_pause_and_reads_movement_from_the_snapshot() -> None:
    session = GameSession()
    surface = pygame.Surface(WINDOW_SIZE)
    renderer = Renderer(surface)

    renderer.draw(session.snapshot)
    title_frame = frame_bytes(surface)

    session.step(InputFrame(confirm_pressed=True))
    renderer.draw(session.snapshot)
    field_frame = frame_bytes(surface)
    assert field_frame != title_frame

    session.step(InputFrame(guard=PlayerInput(move=Vec2(1.0, 0.0))))
    renderer.draw(session.snapshot)
    moved_frame = frame_bytes(surface)
    assert moved_frame != field_frame

    session.step(InputFrame(pause_pressed=True))
    renderer.draw(session.snapshot)
    pause_frame = frame_bytes(surface)
    assert pause_frame != moved_frame

    renderer.draw(session.snapshot)
    assert frame_bytes(surface) == pause_frame
