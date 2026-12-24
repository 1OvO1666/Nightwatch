from dataclasses import replace

import pygame

from nightwatch.core import (
    EnemyKind,
    EnemySnapshot,
    GameSession,
    InputFrame,
    Phase,
    PlayerInput,
    ProjectileSnapshot,
    Vec2,
)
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
    assert set(controls) == {"Enter", "W A S D", "空格", "方向键", "P", "Esc"}
    assert "开始" in controls["Enter"]
    assert "工程师" in controls["Enter"]
    assert "就绪" in controls["Enter"]
    assert "守卫" in controls["W A S D"]
    assert "挥砍" in controls["空格"]
    assert "就绪" in controls["空格"]
    assert "工程师" in controls["方向键"]
    assert "暂停" in controls["P"]
    assert "标题" in controls["Esc"]

    pause_controls = {hint.keys: hint.action for hint in PAUSE_CONTROLS}
    assert set(pause_controls) == set(controls)
    assert "P" in pause_controls
    assert "Esc" in pause_controls
    assert "空格" in pause_controls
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


def test_renderer_draws_combatants_warnings_hud_intermission_readiness_and_results() -> None:
    session = GameSession()
    session.step(InputFrame(confirm_pressed=True))
    surface = pygame.Surface(WINDOW_SIZE)
    renderer = Renderer(surface)

    base = session.snapshot
    renderer.draw(base)
    warning_frame = frame_bytes(surface)
    assert warning_frame != b""

    empty = replace(base, spawn_warnings=())
    renderer.draw(empty)
    empty_frame = frame_bytes(surface)
    assert empty_frame != warning_frame

    crawler = EnemySnapshot(
        enemy_id=1,
        kind=EnemyKind.CRAWLER,
        position=Vec2(640.0, 420.0),
        radius=14.0,
        health=26,
        max_health=26,
    )
    projectile = ProjectileSnapshot(
        projectile_id=1,
        position=Vec2(600.0, 360.0),
        direction=Vec2(1.0, 0.0),
        remaining_distance=500.0,
    )
    combat = replace(empty, enemies=(crawler,), projectiles=(projectile,))
    renderer.draw(combat)
    combat_frame = frame_bytes(surface)
    assert combat_frame != empty_frame

    renderer.draw(replace(base, wave=5))
    assert frame_bytes(surface) != warning_frame
    renderer.draw(replace(base, wave_count=12))
    assert frame_bytes(surface) != warning_frame
    renderer.draw(replace(base, scrap=27))
    assert frame_bytes(surface) != warning_frame

    intermission = replace(
        base,
        phase=Phase.INTERMISSION,
        spawn_warnings=(),
        pending_spawns=0,
    )
    renderer.draw(intermission)
    intermission_frame = frame_bytes(surface)
    assert intermission_frame != empty_frame

    guard_ready = replace(
        intermission, guard=replace(intermission.guard, ready=True)
    )
    renderer.draw(guard_ready)
    guard_ready_frame = frame_bytes(surface)
    assert guard_ready_frame != intermission_frame

    both_ready = replace(
        guard_ready, engineer=replace(guard_ready.engineer, ready=True)
    )
    renderer.draw(both_ready)
    assert frame_bytes(surface) != guard_ready_frame

    victory = replace(intermission, phase=Phase.VICTORY, wave=10, scrap=528)
    renderer.draw(victory)
    victory_frame = frame_bytes(surface)
    assert victory_frame != intermission_frame

    defeat = replace(
        intermission,
        phase=Phase.DEFEAT,
        generator=replace(intermission.generator, health=0),
    )
    renderer.draw(defeat)
    assert frame_bytes(surface) != victory_frame
