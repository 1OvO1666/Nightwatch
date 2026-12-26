from dataclasses import replace

import pygame

from nightwatch.core import (
    CatalogueFailure,
    CatalogueFeedback,
    EffectKind,
    EffectSnapshot,
    EnemyKind,
    EnemyMode,
    EnemySnapshot,
    EnemyTargetKind,
    GameSession,
    HexChoiceSnapshot,
    HexKind,
    HexOfferSnapshot,
    InputFrame,
    Phase,
    PlacementFailure,
    PlacementFeedback,
    PlayerInput,
    ProjectileSnapshot,
    RepairChannelSnapshot,
    RepairTargetKind,
    TurretShotSnapshot,
    UpgradeKind,
    UpgradeOwner,
    Vec2,
)
from nightwatch.core.data import TURRET_SHOT_EFFECT_TICKS
from nightwatch.render import (
    GAME_TITLE,
    PAUSE_CONTROLS,
    TITLE_CONTROLS,
    WINDOW_SIZE,
    QuitConfirmView,
    Renderer,
    SettingsView,
    HEALTH_BAR_GOOD,
    HEALTH_BAR_LOW,
    _catalogue_failure_text,
)
from nightwatch.ui import ButtonAction


def frame_bytes(surface: pygame.Surface) -> bytes:
    return pygame.image.tobytes(surface, "RGB")


def test_title_copy_names_the_game_and_lists_the_complete_controls() -> None:
    assert GAME_TITLE == "守夜人 / Nightwatch"
    assert WINDOW_SIZE == (1280, 720)

    controls = {hint.keys: hint.action for hint in TITLE_CONTROLS}
    assert set(controls) == {
        "Enter",
        "W A S D",
        "空格",
        "方向键",
        "Shift",
        "E",
        "R",
        "P",
        "Esc",
        "M",
        "Q / U",
        "击杀 25",
        "1 2 3 / 7 8 9",
        "F5 / F9",
        "F11 / O",
    }
    assert "开始" in controls["Enter"]
    assert "工程师" in controls["Enter"]
    assert "就绪" in controls["Enter"]
    assert "守卫" in controls["W A S D"]
    assert "挥砍" in controls["空格"]
    assert "就绪" in controls["空格"]
    assert "工程师" in controls["方向键"]
    assert "举盾" in controls["Shift"]
    assert "救援" in controls["E"]
    assert "修理" in controls["E"]
    assert "目录" in controls["E"]
    assert "放置炮塔" in controls["R"]
    assert "工程师" in controls["R"]
    assert "暂停" in controls["P"]
    assert "退出" in controls["Esc"]
    assert "海克斯" in controls["击杀 25"]
    assert "静音" in controls["M"]
    assert "目录" in controls["Enter"]
    assert "目录" in controls["W A S D"]
    assert "目录" in controls["空格"]
    assert "目录" in controls["方向键"]
    assert "关闭" in controls["E"]
    assert "关闭" in controls["Esc"]
    assert "大招" in controls["Q / U"]
    assert "武器" in controls["1 2 3 / 7 8 9"]
    assert "存档" in controls["F5 / F9"]
    assert "全屏" in controls["F11 / O"]

    pause_controls = {hint.keys: hint.action for hint in PAUSE_CONTROLS}
    assert set(pause_controls) == (set(controls) - {"击杀 25"}) | {"海克斯"}
    assert "P" in pause_controls
    assert "Esc" in pause_controls
    assert "空格" in pause_controls
    assert "Shift" in pause_controls
    assert "E" in pause_controls
    assert "目录" in pause_controls["E"]
    assert "M" in pause_controls
    assert "静音" in pause_controls["M"]
    assert "R" in pause_controls
    assert "放置炮塔" in pause_controls["R"]
    assert "继续" in pause_controls["P"]
    assert "标题" in pause_controls["Esc"]
    assert "三选一" in pause_controls["海克斯"]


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


def test_renderer_draws_a_bright_slash_fan_in_front_of_the_guard() -> None:
    session = GameSession()
    session.step(InputFrame(confirm_pressed=True))
    surface = pygame.Surface(WINDOW_SIZE)
    renderer = Renderer(surface)

    active = session.step(
        InputFrame(guard=PlayerInput(attack_pressed=True))
    ).snapshot
    effect = active.slash_effect
    assert effect is not None

    front_point = (505, 565)
    behind_point = (480, 480)
    side_point = (540, 520)
    right_point = (525, 520)

    renderer.draw(active)
    lit_front = tuple(surface.get_at(front_point))
    lit_behind = tuple(surface.get_at(behind_point))
    lit_side = tuple(surface.get_at(side_point))
    active_frame = frame_bytes(surface)

    renderer.draw(replace(active, slash_effect=None))
    plain_front = tuple(surface.get_at(front_point))
    plain_behind = tuple(surface.get_at(behind_point))
    plain_side = tuple(surface.get_at(side_point))
    plain_right = tuple(surface.get_at(right_point))
    plain_frame = frame_bytes(surface)

    assert active_frame != plain_frame
    assert sum(lit_front[:3]) > sum(plain_front[:3])
    assert lit_behind == plain_behind
    assert lit_side == plain_side

    # The fan is anchored to the swing and keeps that swing's direction.
    turned = replace(
        active, slash_effect=replace(effect, facing=Vec2(1.0, 0.0))
    )
    renderer.draw(turned)
    assert sum(tuple(surface.get_at(right_point))[:3]) > sum(plain_right[:3])
    assert tuple(surface.get_at(front_point)) == plain_front

    # Shortening the remaining ticks fades the fan; zero ticks draws nothing.
    faded = replace(active, slash_effect=replace(effect, remaining_ticks=1))
    renderer.draw(faded)
    assert frame_bytes(surface) != active_frame

    expired = replace(active, slash_effect=replace(effect, remaining_ticks=0))
    renderer.draw(expired)
    expired_frame = frame_bytes(surface)
    renderer.draw(replace(active, slash_effect=None))
    assert expired_frame == plain_frame


def test_renderer_draws_a_fading_turret_tracer_from_muzzle_to_target() -> None:
    session = GameSession()
    session.step(InputFrame(confirm_pressed=True))
    base = session.snapshot
    surface = pygame.Surface(WINDOW_SIZE)
    renderer = Renderer(surface)

    shot = TurretShotSnapshot(
        turret_id=1,
        position=Vec2(300.0, 600.0),
        target_position=Vec2(500.0, 600.0),
        remaining_ticks=TURRET_SHOT_EFFECT_TICKS,
    )
    on_line = (400, 600)
    off_line = (400, 635)

    renderer.draw(base)
    plain_frame = frame_bytes(surface)
    plain_on = tuple(surface.get_at(on_line))
    plain_off = tuple(surface.get_at(off_line))

    active = replace(base, turret_shots=(shot,))
    renderer.draw(active)
    assert frame_bytes(surface) != plain_frame
    assert sum(tuple(surface.get_at(on_line))[:3]) > sum(plain_on[:3])
    assert tuple(surface.get_at(off_line)) == plain_off
    active_on = sum(tuple(surface.get_at(on_line))[:3])

    faded = replace(active, turret_shots=(replace(shot, remaining_ticks=1),))
    renderer.draw(faded)
    faded_on = sum(tuple(surface.get_at(on_line))[:3])
    assert faded_on < active_on
    assert faded_on > sum(plain_on[:3])

    expired = replace(active, turret_shots=(replace(shot, remaining_ticks=0),))
    renderer.draw(expired)
    expired_frame = frame_bytes(surface)
    renderer.draw(base)
    assert expired_frame == plain_frame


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
        spawn_queue=(),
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


def test_renderer_draws_charger_telegraphs_shield_downed_and_invulnerable_states() -> None:
    session = GameSession()
    session.step(InputFrame(confirm_pressed=True))
    surface = pygame.Surface(WINDOW_SIZE)
    renderer = Renderer(surface)
    base = replace(session.snapshot, spawn_warnings=())

    renderer.draw(base)
    base_frame = frame_bytes(surface)

    charger = EnemySnapshot(
        enemy_id=1,
        kind=EnemyKind.CHARGER,
        position=Vec2(500.0, 360.0),
        radius=18.0,
        health=110,
        max_health=110,
        mode=EnemyMode.CHARGING,
        charge_ticks_remaining=20,
        dash_direction=Vec2(1.0, 0.0),
    )
    renderer.draw(replace(base, enemies=(charger,)))
    charging_frame = frame_bytes(surface)
    assert charging_frame != base_frame

    renderer.draw(
        replace(
            base,
            enemies=(
                replace(
                    charger,
                    mode=EnemyMode.DASHING,
                    charge_ticks_remaining=0,
                    dash_remaining_distance=400.0,
                ),
            ),
        )
    )
    dashing_frame = frame_bytes(surface)
    assert dashing_frame != charging_frame

    renderer.draw(
        replace(
            base,
            enemies=(
                replace(
                    charger,
                    mode=EnemyMode.STUNNED,
                    charge_ticks_remaining=0,
                ),
            ),
        )
    )
    assert frame_bytes(surface) != dashing_frame

    renderer.draw(
        replace(
            base,
            guard=replace(
                base.guard,
                shield_active=True,
                shield_remaining_ticks=100,
            ),
        )
    )
    assert frame_bytes(surface) != base_frame

    renderer.draw(
        replace(
            base,
            guard=replace(
                base.guard,
                health=0,
                downed=True,
                downed_remaining_ticks=200,
                revive_progress_ticks=45,
            ),
        )
    )
    assert frame_bytes(surface) != base_frame

    renderer.draw(
        replace(
            base,
            engineer=replace(base.engineer, invulnerable_ticks=90),
        )
    )
    assert frame_bytes(surface) != base_frame


def test_renderer_draws_turrets_wrecks_repair_channels_and_placement_feedback() -> None:
    session = GameSession()
    session.step(InputFrame(confirm_pressed=True))
    session.step(InputFrame(engineer=PlayerInput(place_turret_pressed=True)))
    surface = pygame.Surface(WINDOW_SIZE)
    renderer = Renderer(surface)
    base = replace(session.snapshot, spawn_warnings=())
    turret = base.turrets[0]

    renderer.draw(base)
    turret_frame = frame_bytes(surface)

    renderer.draw(replace(base, turrets=()))
    no_turret_frame = frame_bytes(surface)
    assert no_turret_frame != turret_frame

    renderer.draw(replace(base, turrets=(replace(turret, health=60),)))
    damaged_frame = frame_bytes(surface)
    assert damaged_frame != turret_frame

    wreck = replace(turret, health=0, wreck=True)
    renderer.draw(replace(base, turrets=(wreck,)))
    wreck_frame = frame_bytes(surface)
    assert wreck_frame != turret_frame
    assert wreck_frame != damaged_frame

    partially_repaired_wreck = replace(turret, health=45, wreck=True)
    renderer.draw(replace(base, turrets=(partially_repaired_wreck,)))
    assert frame_bytes(surface) != wreck_frame

    renderer.draw(replace(base, turret_cap=2))
    assert frame_bytes(surface) != turret_frame

    generator_channel = RepairChannelSnapshot(
        kind=RepairTargetKind.GENERATOR, turret_id=None, ticks=12
    )
    renderer.draw(
        replace(base, engineer=replace(base.engineer, repair_channel=generator_channel))
    )
    generator_channel_frame = frame_bytes(surface)
    assert generator_channel_frame != turret_frame

    turret_channel = RepairChannelSnapshot(
        kind=RepairTargetKind.TURRET, turret_id=turret.turret_id, ticks=12
    )
    renderer.draw(
        replace(base, engineer=replace(base.engineer, repair_channel=turret_channel))
    )
    turret_channel_frame = frame_bytes(surface)
    assert turret_channel_frame != generator_channel_frame

    at_cap = PlacementFeedback(
        failure=PlacementFailure.AT_CAP, remaining_ticks=90
    )
    renderer.draw(replace(base, placement_feedback=at_cap))
    at_cap_frame = frame_bytes(surface)
    assert at_cap_frame != turret_frame

    illegal = PlacementFeedback(
        failure=PlacementFailure.ILLEGAL_POSITION, remaining_ticks=90
    )
    renderer.draw(replace(base, placement_feedback=illegal))
    illegal_frame = frame_bytes(surface)
    assert illegal_frame != at_cap_frame


def test_renderer_distinguishes_bloaters_fuse_countdowns_and_blast_warnings() -> None:
    session = GameSession()
    session.step(InputFrame(confirm_pressed=True))
    surface = pygame.Surface(WINDOW_SIZE)
    renderer = Renderer(surface)
    base = replace(session.snapshot, spawn_warnings=())

    renderer.draw(base)
    base_frame = frame_bytes(surface)

    bloater = EnemySnapshot(
        enemy_id=1,
        kind=EnemyKind.BLOATER,
        position=Vec2(500.0, 360.0),
        radius=20.0,
        health=64,
        max_health=64,
    )
    renderer.draw(replace(base, enemies=(bloater,)))
    bloater_frame = frame_bytes(surface)
    assert bloater_frame != base_frame

    fusing = replace(
        bloater,
        mode=EnemyMode.FUSING,
        fuse_ticks_remaining=72,
        target_kind=EnemyTargetKind.GENERATOR,
    )
    renderer.draw(replace(base, enemies=(fusing,)))
    fuse_frame = frame_bytes(surface)
    assert fuse_frame != bloater_frame

    renderer.draw(
        replace(base, enemies=(replace(fusing, fuse_ticks_remaining=24),))
    )
    assert frame_bytes(surface) != fuse_frame


def test_renderer_draws_the_catalogue_highlight_levels_prices_feedback_and_readiness() -> None:
    session = GameSession()
    session.step(InputFrame(confirm_pressed=True))
    surface = pygame.Surface(WINDOW_SIZE)
    renderer = Renderer(surface)
    base = replace(
        session.snapshot,
        phase=Phase.INTERMISSION,
        spawn_warnings=(),
        spawn_queue=(),
    )

    renderer.draw(base)
    closed_frame = frame_bytes(surface)
    opened = replace(base, catalogue_open=True)
    renderer.draw(opened)
    opened_frame = frame_bytes(surface)
    assert opened_frame != closed_frame

    renderer.draw(
        replace(opened, catalogue_highlight=UpgradeKind.TURRET_CAP)
    )
    highlight_frame = frame_bytes(surface)
    assert highlight_frame != opened_frame

    renderer.draw(
        replace(opened, upgrade_levels=(1, 0, 0, 0, 0, 0, 0, 0, 0))
    )
    assert frame_bytes(surface) != opened_frame

    renderer.draw(replace(opened, upgrade_levels=(3,) * 9))
    maxed_frame = frame_bytes(surface)
    assert maxed_frame != opened_frame

    renderer.draw(replace(opened, scrap=999))
    assert frame_bytes(surface) != opened_frame

    feedback_frames = set()
    for failure in CatalogueFailure:
        renderer.draw(
            replace(
                opened,
                catalogue_feedback=CatalogueFeedback(failure, 60),
            )
        )
        feedback_frames.add(frame_bytes(surface))
    assert len(feedback_frames) == len(CatalogueFailure)
    assert opened_frame not in feedback_frames

    renderer.draw(
        replace(opened, guard=replace(opened.guard, ready=True))
    )
    guard_ready_frame = frame_bytes(surface)
    assert guard_ready_frame != opened_frame
    renderer.draw(
        replace(opened, engineer=replace(opened.engineer, ready=True))
    )
    assert frame_bytes(surface) != guard_ready_frame


def test_renderer_shows_mute_status_on_title_and_pause_only() -> None:
    session = GameSession()
    surface = pygame.Surface(WINDOW_SIZE)
    renderer = Renderer(surface)
    title = session.snapshot

    renderer.draw(title, muted=False)
    title_unmuted = frame_bytes(surface)
    renderer.draw(title, muted=True)
    title_muted = frame_bytes(surface)
    assert title_muted != title_unmuted
    assert session.snapshot == title

    session.step(InputFrame(confirm_pressed=True))
    surface_frame = replace(session.snapshot, spawn_warnings=(), spawn_queue=())
    renderer.draw(surface_frame, muted=False)
    playing_unmuted = frame_bytes(surface)
    renderer.draw(surface_frame, muted=True)
    assert frame_bytes(surface) == playing_unmuted

    session.step(InputFrame(pause_pressed=True))
    renderer.draw(session.snapshot, muted=False)
    pause_unmuted = frame_bytes(surface)
    renderer.draw(session.snapshot, muted=True)
    pause_muted = frame_bytes(surface)
    assert pause_muted != pause_unmuted
    assert session.snapshot.phase is Phase.PAUSED


def test_combat_catalogue_failure_explains_that_upgrades_wait_for_the_break() -> None:
    message = _catalogue_failure_text(
        CatalogueFailure.NOT_INTERMISSION, UpgradeOwner.SHARED
    )
    assert "战斗" in message
    assert "这一波" in message
    assert "整备期" in message


def test_renderer_draws_the_view_only_catalogue_during_a_combat_wave() -> None:
    session = GameSession()
    session.step(InputFrame(confirm_pressed=True))
    surface = pygame.Surface(WINDOW_SIZE)
    renderer = Renderer(surface)
    playing = replace(session.snapshot, spawn_warnings=(), spawn_queue=())

    renderer.draw(playing)
    plain_frame = frame_bytes(surface)
    opened = replace(playing, catalogue_open=True)
    renderer.draw(opened)
    opened_frame = frame_bytes(surface)

    assert opened_frame != plain_frame

    renderer.draw(
        replace(
            opened,
            catalogue_feedback=CatalogueFeedback(
                CatalogueFailure.NOT_INTERMISSION, 60
            ),
        )
    )
    assert frame_bytes(surface) != opened_frame


def test_renderer_draws_the_settings_overlay_and_notice_toast() -> None:
    session = GameSession()
    surface = pygame.Surface(WINDOW_SIZE)
    renderer = Renderer(surface)

    renderer.draw(session.snapshot)
    plain_frame = frame_bytes(surface)

    renderer.draw(
        session.snapshot,
        settings=SettingsView(index=0, fullscreen=False, esc_pauses=True),
    )
    overlay_frame = frame_bytes(surface)
    assert overlay_frame != plain_frame

    renderer.draw(
        session.snapshot,
        settings=SettingsView(index=1, fullscreen=True, esc_pauses=False),
    )
    assert frame_bytes(surface) != overlay_frame

    renderer.draw(session.snapshot, notice="已存档 · 第 1 波")
    assert frame_bytes(surface) != plain_frame


def test_renderer_distinguishes_shield_states_guidance_and_defeat_reasons() -> None:
    session = GameSession()
    session.step(InputFrame(confirm_pressed=True))
    surface = pygame.Surface(WINDOW_SIZE)
    renderer = Renderer(surface)
    base = replace(session.snapshot, spawn_warnings=(), spawn_queue=())

    renderer.draw(base)
    ready_frame = frame_bytes(surface)

    renderer.draw(
        replace(base, guard=replace(base.guard, shield_cooldown_ticks=80))
    )
    cooldown_frame = frame_bytes(surface)
    assert cooldown_frame != ready_frame

    renderer.draw(
        replace(
            base,
            guard=replace(
                base.guard, shield_active=True, shield_remaining_ticks=90
            ),
        )
    )
    active_frame = frame_bytes(surface)
    assert active_frame != ready_frame
    assert active_frame != cooldown_frame

    channel = RepairChannelSnapshot(
        kind=RepairTargetKind.GENERATOR, ticks=10
    )
    renderer.draw(
        replace(
            base,
            engineer=replace(base.engineer, repair_channel=channel),
        )
    )
    repair_frame = frame_bytes(surface)
    assert repair_frame != ready_frame

    renderer.draw(
        replace(
            base,
            guard=replace(
                base.guard,
                health=0,
                downed=True,
                downed_remaining_ticks=150,
                revive_progress_ticks=45,
            ),
        )
    )
    revive_frame = frame_bytes(surface)
    assert revive_frame != ready_frame

    generator_defeat = replace(
        base,
        phase=Phase.DEFEAT,
        generator=replace(base.generator, health=0),
    )
    renderer.draw(generator_defeat)
    generator_defeat_frame = frame_bytes(surface)

    both_downed = replace(
        base,
        phase=Phase.DEFEAT,
        guard=replace(base.guard, health=0, downed=True),
        engineer=replace(base.engineer, health=0, downed=True),
    )
    renderer.draw(both_downed)
    both_downed_frame = frame_bytes(surface)
    assert both_downed_frame != generator_defeat_frame

    single_down = replace(
        base,
        phase=Phase.DEFEAT,
        guard=replace(base.guard, health=0, downed=True),
    )
    renderer.draw(single_down)
    assert frame_bytes(surface) != generator_defeat_frame
    assert frame_bytes(surface) != both_downed_frame


def test_renderer_draws_a_colour_health_bar_below_each_player() -> None:
    session = GameSession()
    session.step(InputFrame(confirm_pressed=True))
    surface = pygame.Surface(WINDOW_SIZE)
    renderer = Renderer(surface)
    base = replace(session.snapshot, spawn_warnings=(), spawn_queue=())

    renderer.draw(base)
    guard_pixel = tuple(surface.get_at((453, 548)))
    engineer_pixel = tuple(surface.get_at((800, 546)))
    assert guard_pixel[:3] == HEALTH_BAR_GOOD
    assert engineer_pixel[:3] == HEALTH_BAR_GOOD

    hurt_guard = replace(
        base, guard=replace(base.guard, health=30)
    )
    renderer.draw(hurt_guard)
    assert tuple(surface.get_at((453, 548)))[:3] == HEALTH_BAR_LOW
    assert tuple(surface.get_at((800, 546)))[:3] == HEALTH_BAR_GOOD


def test_renderer_draws_every_effect_kind_distinctly() -> None:
    session = GameSession()
    session.step(InputFrame(confirm_pressed=True))
    surface = pygame.Surface(WINDOW_SIZE)
    renderer = Renderer(surface)
    base = replace(session.snapshot, spawn_warnings=(), spawn_queue=())

    renderer.draw(base)
    plain_frame = frame_bytes(surface)

    frames = set()
    for kind in EffectKind:
        effect = EffectSnapshot(
            kind=kind,
            position=Vec2(640.0, 360.0),
            radius=110.0,
            remaining_ticks=16,
            max_ticks=24,
        )
        renderer.draw(replace(base, effects=(effect,)))
        frames.add(frame_bytes(surface))

    assert len(frames) == len(EffectKind)
    assert plain_frame not in frames


def test_renderer_draws_the_boss_sprite_and_boss_bar() -> None:
    session = GameSession()
    session.step(InputFrame(confirm_pressed=True))
    surface = pygame.Surface(WINDOW_SIZE)
    renderer = Renderer(surface)
    base = replace(session.snapshot, spawn_warnings=(), spawn_queue=())

    renderer.draw(base)
    plain_frame = frame_bytes(surface)

    boss = EnemySnapshot(
        enemy_id=77,
        kind=EnemyKind.BOSS,
        position=Vec2(640.0, 430.0),
        radius=30.0,
        health=300,
        max_health=400,
        boss_wave=4,
    )
    renderer.draw(replace(base, boss=boss, boss_pending=False))

    assert frame_bytes(surface) != plain_frame


def test_renderer_draws_the_hex_choice_and_exit_confirm_overlays() -> None:
    session = GameSession()
    session.step(InputFrame(confirm_pressed=True))
    surface = pygame.Surface(WINDOW_SIZE)
    renderer = Renderer(surface)
    base = replace(session.snapshot, spawn_warnings=(), spawn_queue=())

    renderer.draw(base)
    plain_frame = frame_bytes(surface)

    choice = HexChoiceSnapshot(
        offers=(
            HexOfferSnapshot(HexKind.FIRE, 2),
            HexOfferSnapshot(HexKind.LUCK, 1),
            HexOfferSnapshot(HexKind.CRIT_CHANCE, 3),
        ),
        highlight=1,
    )
    renderer.draw(replace(base, hex_choice=choice, kills=50))
    choice_frame = frame_bytes(surface)
    assert choice_frame != plain_frame

    renderer.draw(replace(base, hex_choice=replace(choice, highlight=2), kills=50))
    assert frame_bytes(surface) != choice_frame

    paused = replace(base, phase=Phase.PAUSED)
    renderer.draw(paused)
    pause_frame = frame_bytes(surface)
    renderer.draw(
        replace(paused, exit_confirm_open=True, exit_confirm_highlight=1)
    )
    assert frame_bytes(surface) != pause_frame

    renderer.draw(paused, quit_confirm=QuitConfirmView(highlight=0))
    quit_frame = frame_bytes(surface)
    renderer.draw(paused, quit_confirm=QuitConfirmView(highlight=1))
    assert frame_bytes(surface) != quit_frame


def test_renderer_shows_button_hover_without_changing_the_snapshot() -> None:
    snapshot = GameSession().snapshot
    surface = pygame.Surface(WINDOW_SIZE)
    renderer = Renderer(surface)

    renderer.draw(snapshot)
    plain = frame_bytes(surface)

    renderer.draw(snapshot, hovered=ButtonAction.START_GAME)
    hovered = frame_bytes(surface)
    assert hovered != plain
    assert snapshot == GameSession().snapshot

    # An action that is not visible on the title screen is ignored.
    renderer.draw(snapshot, hovered=ButtonAction.PAUSE)
    assert frame_bytes(surface) == plain
