"""Procedural Pygame presentation for Nightwatch.

The renderer only reads immutable snapshots and presentation-only UI state. It
owns no rules and never changes session state; every visible shape is drawn
with Pygame primitives.
"""

from __future__ import annotations

from dataclasses import dataclass
import math

import pygame

from .core import (
    CatalogueFailure,
    EffectKind,
    EffectSnapshot,
    EnemyKind,
    EnemyMode,
    EnemySnapshot,
    FIELD_HEIGHT,
    FIELD_WIDTH,
    GameSnapshot,
    GeneratorSnapshot,
    HexKind,
    Phase,
    PlacementFailure,
    PlayerSnapshot,
    ProjectileSnapshot,
    RepairChannelSnapshot,
    RepairTargetKind,
    Role,
    SlashEffectSnapshot,
    SpawnWarning,
    TurretShotSnapshot,
    TurretSnapshot,
    UpgradeKind,
    UpgradeOwner,
    WeaponKind,
    Vec2,
)
from .core.data import (
    BLOATER_EXPLOSION_RADIUS,
    BLOATER_FUSE_TICKS,
    BOSS_NAME,
    CHARGER_CHARGE_TICKS,
    DOWNED_DURATION_TICKS,
    FIXED_FPS,
    HEXES_BY_KIND,
    HEX_KILL_THRESHOLD,
    HEX_KINDS,
    HEX_MAX_LEVEL,
    GUARD_ATTACK_HALF_ANGLE_DEGREES,
    GUARD_ATTACK_RANGE,
    GUARD_SHIELD_COOLDOWN_TICKS,
    GUARD_SHIELD_DURATION_TICKS,
    GUARD_SLASH_EFFECT_TICKS,
    TURRET_SHOT_EFFECT_TICKS,
    UPGRADES,
    UPGRADES_BY_KIND,
    UPGRADE_MAX_LEVEL,
    REVIVE_TICKS,
    WEAPONS_BY_KIND,
    guard_shield_duration_ticks,
)
from .ui import (
    ButtonAction,
    ButtonList,
    ButtonRect,
    SETTINGS_ROW_LEFT,
    SETTINGS_ROW_SPACING,
    SETTINGS_ROW_TOP,
    active_buttons,
    button_rect,
    exit_confirm_buttons,
    hex_card_rects,
    hex_choice_buttons,
    pause_button,
    pause_menu_buttons,
    quit_app_buttons,
    result_buttons,
    settings_buttons,
    title_buttons,
)

WINDOW_SIZE = (int(FIELD_WIDTH), int(FIELD_HEIGHT))

GAME_TITLE = "守夜人 / Nightwatch"
TITLE_SUBTITLE = "双人同屏 · 守住发电机，直到黎明"
TITLE_TAGLINE = "两名玩家，共用一套键盘。"


@dataclass(frozen=True, slots=True)
class ControlHint:
    keys: str
    action: str


SETTINGS_ROW_COUNT = 3


@dataclass(frozen=True, slots=True)
class SettingsView:
    """Presentation state of the settings menu opened over title or pause."""

    index: int = 0
    fullscreen: bool = False
    esc_pauses: bool = True


@dataclass(frozen=True, slots=True)
class QuitConfirmView:
    """Presentation state of the window-close confirmation."""

    highlight: int = 0


TITLE_CONTROLS = (
    ControlHint("Enter", "开始游戏 · 工程师脉冲 / 就绪 / 目录购买"),
    ControlHint("W A S D", "守卫移动 · 目录上下移动"),
    ControlHint("空格", "守卫挥砍 / 就绪 / 目录购买"),
    ControlHint("方向键", "工程师移动 · 目录上下移动"),
    ControlHint("Shift", "守卫举盾（正面格挡）"),
    ControlHint("E", "短按目录 · 按住救援 / 修理 · 目录中关闭"),
    ControlHint("R", "工程师脚下放置炮塔"),
    ControlHint("Q / U", "守卫大招 / 工程师大招（冷却就绪后）"),
    ControlHint("击杀 25", "海克斯三选一 · 方向键选 · F 确认 · Esc 跳过"),
    ControlHint("1 2 3 / 7 8 9", "切换守卫 / 工程师武器"),
    ControlHint("P", "暂停 / 继续"),
    ControlHint("Esc", "暂停（可关闭）· 退出需确认 · 目录中关闭"),
    ControlHint("M", "静音 / 取消静音（标题与暂停）"),
    ControlHint("F5 / F9", "快速存档 / 读档"),
    ControlHint("F11 / O", "全屏 / 设置（标题或暂停）"),
)

PAUSE_CONTROLS = (
    ControlHint("P", "继续游戏"),
    ControlHint("Esc", "返回标题（需确认）"),
    ControlHint("M", "静音 / 取消静音"),
    ControlHint("Enter", "工程师脉冲 / 就绪 / 目录购买"),
    ControlHint("W A S D", "守卫移动 · 目录上下移动"),
    ControlHint("空格", "守卫挥砍 / 就绪 / 目录购买"),
    ControlHint("方向键", "工程师移动 · 目录上下移动"),
    ControlHint("Shift", "守卫举盾（正面格挡）"),
    ControlHint("E", "短按开升级目录 · 按住救援 / 修理 · 目录中关闭"),
    ControlHint("R", "工程师在脚下放置炮塔"),
    ControlHint("Q / U", "守卫大招 / 工程师大招（冷却就绪后）"),
    ControlHint("海克斯", "击杀 25 只三选一 · F 确认 · 空格 / Enter 不确认"),
    ControlHint("1 2 3 / 7 8 9", "切换守卫 / 工程师武器"),
    ControlHint("F5 / F9", "快速存档 / 读档"),
    ControlHint("F11 / O", "全屏切换 / 设置"),
)

RESULT_CONTROLS = (
    ControlHint("Enter", "再来一局"),
    ControlHint("Esc", "返回标题"),
)

# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------

NIGHT_TOP = (7, 11, 26)
NIGHT_BOTTOM = (19, 29, 55)
STAGE_BASE = (11, 18, 34)
STAGE_GRID = (20, 32, 56)
STAGE_EDGE = (44, 64, 104)
PANEL_FILL = (13, 22, 42)
PANEL_EDGE = (54, 79, 123)
PANEL_GLOW = (78, 116, 176)
BODY_TEXT = (232, 239, 250)
MUTED_TEXT = (139, 158, 189)
TITLE_GOLD = (246, 228, 166)
ACCENT_GOLD = (237, 201, 107)
ACCENT_BLUE = (130, 206, 255)
KEY_PILL_FILL = (24, 38, 65)
KEY_PILL_EDGE = (73, 102, 148)
KEY_TEXT = (234, 244, 255)
BUTTON_FILL = (21, 36, 64)
BUTTON_HOVER_FILL = (34, 59, 99)
BUTTON_EDGE = (75, 108, 158)
BUTTON_HOVER_EDGE = ACCENT_BLUE
BUTTON_PRIMARY_FILL = (232, 194, 100)
BUTTON_PRIMARY_HOVER_FILL = (252, 222, 138)
BUTTON_PRIMARY_EDGE = (255, 238, 184)
BUTTON_PRIMARY_TEXT = (27, 26, 23)

GUARD_BODY = (44, 137, 204)
GUARD_OUTLINE = (166, 226, 255)
GUARD_INNER = (21, 77, 128)
GUARD_LABEL = (155, 220, 255)

ENGINEER_BODY = (234, 145, 45)
ENGINEER_OUTLINE = (255, 222, 165)
ENGINEER_INNER = (150, 82, 20)
ENGINEER_LABEL = (255, 201, 122)

CRAWLER_BODY = (176, 57, 90)
CRAWLER_OUTLINE = (255, 148, 170)
CRAWLER_INNER = (92, 24, 50)
CRAWLER_BAR_FILL = (238, 92, 122)
WARNING_COLOUR = (255, 120, 104)
CHARGER_BODY = (124, 74, 190)
CHARGER_OUTLINE = (205, 160, 255)
CHARGER_INNER = (63, 32, 108)
CHARGER_BAR_FILL = (190, 120, 255)
CHARGER_TELEGRAPH = (255, 214, 110)
CHARGER_DASH = (255, 160, 255)
BLOATER_BODY = (122, 156, 52)
BLOATER_OUTLINE = (214, 243, 122)
BLOATER_INNER = (66, 84, 28)
BLOATER_BAR_FILL = (176, 224, 92)
BLOATER_FUSE = (255, 186, 80)
BLOATER_FUSE_BAR_FILL = (255, 220, 120)
BLOATER_BLAST = (255, 96, 74)
SHIELD_ARC = (140, 220, 255)
SHIELD_BAR_FILL = (110, 200, 255)
DOWNED_BODY = (92, 102, 122)
DOWNED_OUTLINE = (164, 174, 194)
REVIVE_BAR_FILL = (120, 230, 170)
INVULNERABLE_RING = (255, 245, 200)
PROJECTILE_GLOW = (255, 190, 80)
PROJECTILE_CORE = (255, 248, 210)
SLASH_FILL = (92, 196, 255)
SLASH_EDGE = (244, 252, 255)
SLASH_TRAIL = (120, 206, 255)
AXE_FILL = (255, 162, 88)
AXE_EDGE = (255, 240, 206)
AXE_TRAIL = (255, 128, 64)
SPEAR_FILL = (120, 255, 222)
SPEAR_EDGE = (236, 255, 248)
SPEAR_TRAIL = (74, 226, 192)
HEALTH_BAR_GOOD = (120, 230, 170)
HEALTH_BAR_WARN = (255, 196, 96)
HEALTH_BAR_LOW = (255, 112, 112)
ULTIMATE_GUARD_FILL = (255, 214, 120)
ULTIMATE_GUARD_EDGE = (255, 250, 224)
ULTIMATE_ENGINEER_FILL = (255, 170, 90)
ULTIMATE_ENGINEER_EDGE = (255, 246, 210)
BOSS_BODY = (150, 44, 110)
BOSS_INNER = (70, 16, 60)
BOSS_OUTLINE = (255, 194, 230)
BOSS_EYE = (255, 230, 150)
BOSS_BAR_FILL = (238, 104, 150)
READY_COLOUR = (132, 228, 170)
NOT_READY_COLOUR = (180, 193, 214)
DEFEAT_COLOUR = (255, 128, 128)

GENERATOR_BODY = (213, 170, 61)
GENERATOR_OUTLINE = (255, 228, 140)
GENERATOR_INNER = (24, 33, 55)
GENERATOR_LABEL = (250, 226, 145)
GENERATOR_BAR_BACK = (17, 27, 47)
GENERATOR_BAR_FILL = (231, 194, 88)

TURRET_BODY = (58, 142, 150)
TURRET_OUTLINE = (164, 236, 232)
TURRET_INNER = (24, 72, 84)
TURRET_LABEL = (168, 232, 224)
TURRET_BAR_FILL = (96, 214, 196)
TURRET_SHOT_GLOW = (64, 214, 202)
TURRET_SHOT_CORE = (214, 253, 245)
WRECK_BODY = (74, 82, 96)
WRECK_OUTLINE = (140, 150, 168)
WRECK_LABEL = (170, 180, 198)
WRECK_BAR_FILL = (146, 156, 174)
REPAIR_BEAM = (126, 232, 170)
REPAIR_LABEL = (150, 240, 184)
REPAIR_BAR_FILL = (104, 226, 152)
PLACEMENT_FEEDBACK_FILL = (38, 16, 22, 224)
PLACEMENT_FEEDBACK_EDGE = (255, 120, 104)
PLACEMENT_FEEDBACK_TEXT = (255, 196, 180)

CATALOGUE_ROW_FILL = (14, 24, 46)
CATALOGUE_ROW_ALT_FILL = (18, 30, 55)
CATALOGUE_ROW_HIGHLIGHT_FILL = (52, 45, 27)
CATALOGUE_ROW_HIGHLIGHT_EDGE = ACCENT_GOLD
CATALOGUE_OWNER_COLOURS = {
    UpgradeOwner.GUARD: GUARD_LABEL,
    UpgradeOwner.ENGINEER: ENGINEER_LABEL,
    UpgradeOwner.SHARED: (150, 236, 190),
}
CATALOGUE_OWNER_LABELS = {
    UpgradeOwner.GUARD: "守卫",
    UpgradeOwner.ENGINEER: "工程师",
    UpgradeOwner.SHARED: "共同",
}
CATALOGUE_FEEDBACK_TEXT = (255, 176, 150)

STATUS_CHIP_FILL = (8, 15, 30, 216)
STATUS_CHIP_EDGE = (52, 76, 116)

HEX_CARD_FILL = (17, 27, 50)
HEX_CARD_HIGHLIGHT_FILL = (46, 38, 22)
HEX_COLOURS = {
    HexKind.CRIT_CHANCE: (255, 198, 98),
    HexKind.CRIT_DAMAGE: (255, 150, 100),
    HexKind.LUCK: (190, 220, 255),
    HexKind.POWER: (255, 168, 118),
    HexKind.HASTE: (140, 226, 255),
    HexKind.VITALITY: (132, 228, 170),
    HexKind.GIANT: (214, 188, 255),
    HexKind.FIRE: (255, 138, 72),
    HexKind.LIGHTNING: (150, 214, 255),
    HexKind.POISON: (130, 226, 130),
}
HEX_SHORT_NAMES = {
    HexKind.CRIT_CHANCE: "暴击",
    HexKind.CRIT_DAMAGE: "暴伤",
    HexKind.LUCK: "幸运",
    HexKind.POWER: "力量",
    HexKind.HASTE: "迅捷",
    HexKind.VITALITY: "生命",
    HexKind.GIANT: "巨大",
    HexKind.FIRE: "烈焰",
    HexKind.LIGHTNING: "雷霆",
    HexKind.POISON: "剧毒",
}
HEX_ELEMENT_PALETTES = {
    HexKind.FIRE: ((255, 130, 60), (255, 225, 150), (255, 180, 100)),
    HexKind.LIGHTNING: ((120, 190, 255), (235, 250, 255), (170, 220, 255)),
    HexKind.POISON: ((110, 210, 110), (215, 255, 200), (150, 235, 150)),
}
HEX_BURN_COLOUR = (255, 150, 60)
HEX_POISON_COLOUR = (120, 230, 120)

FACING_MARK = (252, 246, 228)

HUD_FILL = (7, 12, 26, 208)
HUD_EDGE = (38, 58, 93)

_TAU = math.tau


# ---------------------------------------------------------------------------
# Fonts
# ---------------------------------------------------------------------------

_FONT_CANDIDATES = (
    "microsoftyaheiui",
    "microsoftyahei",
    "notosanssc",
    "simhei",
    "dengxian",
    "notosanscjksc",
    "sourcehansanssc",
    "wenquanyizenhei",
    "wenquanyimicrohei",
    "pingfangsc",
    "droidsansfallback",
    "arialunicode",
)


class _Fonts:
    def __init__(self) -> None:
        if not pygame.font.get_init():
            pygame.font.init()
        self._paths: dict[bool, str | None] = {}
        self._fonts: dict[tuple[int, bool], pygame.font.Font] = {}

    def _path(self, bold: bool) -> str | None:
        if bold not in self._paths:
            path = None
            for name in _FONT_CANDIDATES:
                path = pygame.font.match_font(name, bold=bold)
                if path:
                    break
            self._paths[bold] = path
        return self._paths[bold]

    def get(self, size: int, bold: bool = False) -> pygame.font.Font:
        key = (size, bold)
        font = self._fonts.get(key)
        if font is None:
            path = self._path(bold)
            font = pygame.font.Font(path, size)
            font.set_bold(bold and path is None)
            self._fonts[key] = font
        return font


# ---------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------


def _gear_points(cx: float, cy: float, outer: float, teeth: int = 12) -> list[tuple[float, float]]:
    inner = outer * 0.80
    points: list[tuple[float, float]] = []
    for index in range(teeth * 2):
        angle = index * math.pi / teeth
        radius = outer if index % 2 == 0 else inner
        points.append((cx + math.cos(angle) * radius, cy + math.sin(angle) * radius))
    return points


def _diamond_points(cx: float, cy: float, radius: float) -> list[tuple[float, float]]:
    return [(cx, cy - radius), (cx + radius, cy), (cx, cy + radius), (cx - radius, cy)]


def _health_bar(
    surface: pygame.Surface,
    x: float,
    y: float,
    width: float,
    height: float,
    health: float,
    max_health: int,
    fill_colour: tuple[int, int, int],
) -> None:
    rect = pygame.Rect(round(x), round(y), round(width), round(height))
    pygame.draw.rect(surface, GENERATOR_BAR_BACK, rect, border_radius=max(2, rect.height // 2))
    ratio = 0.0 if max_health <= 0 else max(0.0, min(1.0, health / max_health))
    filled_width = round(rect.width * ratio)
    if filled_width > 0:
        filled = pygame.Rect(rect.x, rect.y, filled_width, rect.height)
        pygame.draw.rect(surface, fill_colour, filled, border_radius=max(2, rect.height // 2))


def _catalogue_failure_text(
    failure: CatalogueFailure, owner: UpgradeOwner
) -> str:
    if failure is CatalogueFailure.NOT_INTERMISSION:
        return "战斗正酣，先守住这一波；清空后到整备期再强化吧"
    if failure is CatalogueFailure.WRONG_ROLE:
        if owner is UpgradeOwner.GUARD:
            return "不是对应角色（只有守卫可以购买）"
        if owner is UpgradeOwner.ENGINEER:
            return "不是对应角色（只有工程师可以购买）"
        return "不是对应角色"
    if failure is CatalogueFailure.INSUFFICIENT_SCRAP:
        return "齿轮不足"
    if failure is CatalogueFailure.MAX_LEVEL:
        return "已满级"
    if failure is CatalogueFailure.PREREQUISITE:
        return "未买上一级"
    raise ValueError(f"unknown catalogue failure: {failure!r}")


def _repair_target_info(
    snapshot: GameSnapshot, channel: RepairChannelSnapshot
) -> tuple[Vec2, float, int, str] | None:
    if channel.kind is RepairTargetKind.GENERATOR:
        generator = snapshot.generator
        return (
            generator.position,
            generator.health,
            generator.max_health,
            "发电机",
        )
    turret = next(
        (
            candidate
            for candidate in snapshot.turrets
            if candidate.turret_id == channel.turret_id
        ),
        None,
    )
    if turret is None:
        return None
    return turret.position, turret.health, turret.max_health, "炮塔"


def _weapon_element_palette(
    snapshot: GameSnapshot,
) -> tuple[tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]] | None:
    """Pick the strongest weapon element palette for slash and projectile tint."""
    best_kind: HexKind | None = None
    best_level = 0
    for kind in (HexKind.FIRE, HexKind.LIGHTNING, HexKind.POISON):
        level = snapshot.hex_level(kind)
        if level > best_level:
            best_kind = kind
            best_level = level
    if best_kind is None:
        return None
    return HEX_ELEMENT_PALETTES[best_kind]


# ---------------------------------------------------------------------------
# Renderer
# ---------------------------------------------------------------------------


class Renderer:
    """Draws one immutable snapshot to the supplied Pygame surface."""

    def __init__(self, surface: pygame.Surface) -> None:
        self.surface = surface
        self._fonts = _Fonts()
        self._title_background = self._build_title_background()
        self._stage_background = self._build_stage_background()
        self._muted = False
        self._hovered: ButtonAction | None = None

    # -- public API --------------------------------------------------------

    def draw(
        self,
        snapshot: GameSnapshot,
        *,
        muted: bool = False,
        settings: SettingsView | None = None,
        quit_confirm: QuitConfirmView | None = None,
        notice: str | None = None,
        hovered: ButtonAction | None = None,
    ) -> None:
        self._muted = muted
        visible_actions = {
            button.action
            for button in active_buttons(
                snapshot,
                settings_open=settings is not None,
                quit_confirm_open=quit_confirm is not None,
            )
        }
        self._hovered = hovered if hovered in visible_actions else None
        if snapshot.phase is Phase.TITLE:
            self._draw_title()
        else:
            self._draw_field(snapshot)
            if snapshot.phase is Phase.INTERMISSION:
                self._draw_intermission_overlay(snapshot)
            elif snapshot.phase is Phase.PLAYING and snapshot.catalogue_open:
                self._draw_catalogue_overlay(snapshot)
            elif snapshot.phase is Phase.VICTORY:
                self._draw_result_overlay(snapshot, victory=True)
            elif snapshot.phase is Phase.DEFEAT:
                self._draw_result_overlay(snapshot, victory=False)
            elif snapshot.phase is Phase.PAUSED:
                self._draw_pause_overlay()
                if snapshot.exit_confirm_open:
                    self._draw_exit_confirm_overlay(snapshot)
            if snapshot.hex_choice is not None and snapshot.phase in (
                Phase.PLAYING,
                Phase.INTERMISSION,
            ):
                self._draw_hex_choice_overlay(snapshot)
        if settings is not None:
            self._draw_settings_overlay(settings)
        if quit_confirm is not None:
            self._draw_quit_confirm_overlay(quit_confirm)
        if notice is not None:
            self._draw_notice(notice)

    # -- text helpers ------------------------------------------------------

    def _font(self, size: int, bold: bool = False) -> pygame.font.Font:
        return self._fonts.get(size, bold)

    def _text(
        self,
        text: str,
        size: int,
        colour: tuple[int, int, int],
        position: tuple[float, float],
        *,
        anchor: str = "center",
        bold: bool = False,
    ) -> pygame.Rect:
        image = self._font(size, bold).render(text, True, colour)
        rect = image.get_rect(**{anchor: (round(position[0]), round(position[1]))})
        self.surface.blit(image, rect)
        return rect

    def _text_width(self, text: str, size: int, bold: bool = False) -> int:
        return self._font(size, bold).size(text)[0]

    # -- static backgrounds ------------------------------------------------

    def _build_title_background(self) -> pygame.Surface:
        width, height = WINDOW_SIZE
        background = pygame.Surface((width, height))
        for y in range(height):
            ratio = y / max(1, height - 1)
            colour = tuple(
                round(NIGHT_TOP[i] + (NIGHT_BOTTOM[i] - NIGHT_TOP[i]) * ratio) for i in range(3)
            )
            pygame.draw.line(background, colour, (0, y), (width, y))

        moon_x, moon_y = 1112, 120
        for index in range(120):
            x = (index * 197 + 71) % width
            y = (index * 89 + 17) % int(height * 0.7)
            if math.hypot(x - moon_x, y - moon_y) < 112:
                continue
            brightness = 112 + (index * 37) % 120
            colour = (brightness, brightness, min(255, brightness + 28))
            radius = 2 if index % 19 == 0 else 1
            pygame.draw.circle(background, colour, (x, y), radius)

        halo = pygame.Surface((width, height), pygame.SRCALPHA)
        for radius, alpha in ((132, 14), (111, 22), (93, 32)):
            pygame.draw.circle(halo, (244, 230, 170, alpha), (moon_x, moon_y), radius)
        background.blit(halo, (0, 0))
        pygame.draw.circle(background, (232, 218, 164), (moon_x, moon_y), 62)
        pygame.draw.circle(background, (249, 239, 196), (moon_x - 16, moon_y - 14), 50)

        return background

    def _build_stage_background(self) -> pygame.Surface:
        width, height = WINDOW_SIZE
        background = pygame.Surface((width, height))
        background.fill(STAGE_BASE)

        for x in range(0, width + 1, 80):
            pygame.draw.line(background, STAGE_GRID, (x, 0), (x, height))
        for y in range(0, height + 1, 80):
            pygame.draw.line(background, STAGE_GRID, (0, y), (width, y))

        glow = pygame.Surface((width, height), pygame.SRCALPHA)
        for radius, alpha in ((330, 10), (250, 14), (180, 18), (120, 20)):
            pygame.draw.circle(glow, (232, 193, 92, alpha), (640, 360), radius)
        background.blit(glow, (0, 0))

        pygame.draw.rect(background, STAGE_EDGE, (0, 0, width, height), width=2)
        return background

    # -- title -------------------------------------------------------------

    def _draw_title(self) -> None:
        self.surface.blit(self._title_background, (0, 0))

        self._draw_player_shape(Role.GUARD, Vec2(104.0, 232.0), Vec2(1.0, 0.0), 30.0)
        self._text("守卫", 22, GUARD_LABEL, (104.0, 270.0), anchor="midtop", bold=True)
        self._draw_player_shape(Role.ENGINEER, Vec2(1176.0, 232.0), Vec2(-1.0, 0.0), 30.0)
        self._text(
            "工程师",
            22,
            ENGINEER_LABEL,
            (1176.0, 270.0),
            anchor="midtop",
            bold=True,
        )

        self._text(GAME_TITLE, 76, TITLE_GOLD, (640.0, 86.0), bold=True)
        self._text(TITLE_SUBTITLE, 24, BODY_TEXT, (640.0, 146.0))

        buttons = title_buttons()
        self._draw_button(
            button_rect(buttons, ButtonAction.START_GAME),
            "开始游戏",
            action=ButtonAction.START_GAME,
            primary=True,
            font_size=30,
            caption="点击按钮或按 Enter",
        )
        self._draw_button(
            button_rect(buttons, ButtonAction.OPEN_SETTINGS),
            "设置  O",
            action=ButtonAction.OPEN_SETTINGS,
            font_size=19,
        )
        self._draw_button(
            button_rect(buttons, ButtonAction.TOGGLE_MUTE),
            "已静音  M" if self._muted else "声音开启  M",
            action=ButtonAction.TOGGLE_MUTE,
            font_size=19,
        )
        self._draw_button(
            button_rect(buttons, ButtonAction.EXIT_APP),
            "退出游戏",
            action=ButtonAction.EXIT_APP,
            font_size=19,
        )

        panel = pygame.Rect(70, 386, 1140, 300)
        self._draw_panel(panel)

        self._text(
            "键位速查",
            21,
            ACCENT_GOLD,
            (96.0, 410.0),
            anchor="midleft",
            bold=True,
        )
        self._draw_mute_status((1184.0, 410.0))
        self._draw_control_rows(
            TITLE_CONTROLS[:8],
            start_y=440.0,
            row_height=30.0,
            key_right=226.0,
            text_left=250.0,
            key_size=15,
            action_size=16,
        )
        self._draw_control_rows(
            TITLE_CONTROLS[8:],
            start_y=440.0,
            row_height=30.0,
            key_right=836.0,
            text_left=860.0,
            key_size=15,
            action_size=16,
        )
        pygame.draw.line(self.surface, PANEL_EDGE, (586, 430), (586, 668))
        self._text(
            "鼠标左键可点击开始、暂停、退出等按钮 · 双人战斗仍用键盘",
            13,
            MUTED_TEXT,
            (640.0, 703.0),
        )

    def _draw_panel(self, rect: pygame.Rect) -> None:
        shadow = pygame.Rect(rect.x + 6, rect.y + 8, rect.width, rect.height)
        shadow_surface = pygame.Surface(shadow.size, pygame.SRCALPHA)
        shadow_surface.fill((0, 0, 0, 90))
        self.surface.blit(shadow_surface, shadow.topleft)
        pygame.draw.rect(self.surface, PANEL_FILL, rect, border_radius=18)
        pygame.draw.rect(self.surface, PANEL_EDGE, rect, width=2, border_radius=18)

    def _draw_button(
        self,
        rect: ButtonRect,
        label: str,
        *,
        action: ButtonAction,
        primary: bool = False,
        selected: bool = False,
        font_size: int = 20,
        caption: str | None = None,
    ) -> None:
        """Draw one shared-layout button and its hover / selected styling."""
        box = pygame.Rect(rect)
        hovered = action is self._hovered
        shadow = box.move(0, 4)
        pygame.draw.rect(self.surface, (4, 8, 18), shadow, border_radius=14)
        if primary:
            fill = (
                BUTTON_PRIMARY_HOVER_FILL if hovered else BUTTON_PRIMARY_FILL
            )
            edge = BUTTON_PRIMARY_EDGE if hovered else ACCENT_GOLD
            text_colour = BUTTON_PRIMARY_TEXT
            caption_colour = (83, 63, 25)
        else:
            if selected:
                fill = CATALOGUE_ROW_HIGHLIGHT_FILL
                edge = ACCENT_GOLD
            elif hovered:
                fill = BUTTON_HOVER_FILL
                edge = BUTTON_HOVER_EDGE
            else:
                fill = BUTTON_FILL
                edge = BUTTON_EDGE
            text_colour = BODY_TEXT
            caption_colour = MUTED_TEXT
        pygame.draw.rect(self.surface, fill, box, border_radius=13)
        pygame.draw.rect(
            self.surface,
            edge,
            box,
            width=3 if (hovered or selected) else 1,
            border_radius=13,
        )
        label_y = box.centery - (8 if caption else 0)
        self._text(
            label,
            font_size,
            text_colour,
            (box.centerx, label_y),
            bold=True,
        )
        if caption:
            self._text(
                caption,
                14,
                caption_colour,
                (box.centerx, box.centery + 19),
                bold=True,
            )

    def _draw_control_rows(
        self,
        controls: tuple[ControlHint, ...],
        *,
        start_y: float,
        row_height: float,
        key_right: float = 602.0,
        text_left: float = 636.0,
        key_size: int = 19,
        action_size: int = 22,
    ) -> None:
        for index, hint in enumerate(controls):
            y = round(start_y + index * row_height)
            key_colour = ACCENT_BLUE if index == 0 else KEY_TEXT
            key_image = self._font(key_size, True).render(
                hint.keys, True, key_colour
            )
            pill = key_image.get_rect(
                midright=(round(key_right), y)
            ).inflate(24, 10)
            pygame.draw.rect(self.surface, KEY_PILL_FILL, pill, border_radius=8)
            pygame.draw.rect(self.surface, KEY_PILL_EDGE, pill, width=1, border_radius=8)
            self.surface.blit(key_image, key_image.get_rect(center=pill.center))
            self._text(
                hint.action,
                action_size,
                BODY_TEXT,
                (text_left, y),
                anchor="midleft",
            )

    def _draw_mute_status(
        self,
        position: tuple[float, float],
        *,
        anchor: str = "midright",
    ) -> None:
        if self._muted:
            text = "声音：静音中（M 开启）"
            colour = WARNING_COLOUR
        else:
            text = "声音：开启（M 静音）"
            colour = READY_COLOUR
        self._text(
            text,
            17,
            colour,
            position,
            anchor=anchor,
            bold=True,
        )

    # -- field -------------------------------------------------------------

    def _draw_field(self, snapshot: GameSnapshot) -> None:
        self.surface.blit(self._stage_background, (0, 0))
        shield_max_ticks = guard_shield_duration_ticks(
            snapshot.upgrade_level(UpgradeKind.GUARD_SHIELD_DURATION)
        )
        element_palette = _weapon_element_palette(snapshot)
        self._draw_generator(snapshot.generator)
        for turret in snapshot.turrets:
            self._draw_turret(turret)
        for warning in snapshot.spawn_warnings:
            self._draw_spawn_warning(warning)
        for enemy in snapshot.enemies:
            self._draw_enemy(enemy)
        if snapshot.boss is not None:
            self._draw_boss(snapshot.boss)
            self._draw_enemy_status(snapshot.boss)
        for shot in snapshot.turret_shots:
            self._draw_turret_shot(shot)
        for projectile in snapshot.projectiles:
            self._draw_projectile(projectile, element_palette)
        if snapshot.slash_effect is not None:
            self._draw_slash_effect(snapshot.slash_effect, element_palette)
        for effect in snapshot.effects:
            self._draw_effect(effect)
        for player in snapshot.players:
            self._draw_player(player, shield_max_ticks=shield_max_ticks)
        self._draw_repair_channels(snapshot)
        self._draw_hud(snapshot)
        self._draw_hex_status(snapshot)
        self._draw_boss_bar(snapshot)
        self._draw_status_chips(snapshot)
        self._draw_placement_feedback(snapshot)
        if (
            snapshot.phase in (Phase.PLAYING, Phase.INTERMISSION)
            and snapshot.hex_choice is None
        ):
            pause = pause_button()
            self._draw_button(
                pause.rect,
                "暂停  P",
                action=pause.action,
                font_size=16,
            )

    def _draw_generator(self, generator: GeneratorSnapshot) -> None:
        cx = round(generator.position.x)
        cy = round(generator.position.y)

        pygame.draw.polygon(
            self.surface,
            GENERATOR_BODY,
            _gear_points(cx, cy, generator.radius),
        )
        pygame.draw.polygon(
            self.surface,
            GENERATOR_OUTLINE,
            _gear_points(cx, cy, generator.radius),
            width=2,
        )
        pygame.draw.circle(self.surface, GENERATOR_INNER, (cx, cy), round(generator.radius * 0.62))
        pygame.draw.circle(
            self.surface,
            GENERATOR_OUTLINE,
            (cx, cy),
            round(generator.radius * 0.62),
            width=2,
        )

        scale = generator.radius / 46.0
        bolt = [
            (-4, -22),
            (10, -22),
            (2, -5),
            (13, -5),
            (-9, 25),
            (-2, 3),
            (-13, 3),
        ]
        pygame.draw.polygon(
            self.surface,
            GENERATOR_LABEL,
            [(cx + x * scale, cy + y * scale) for x, y in bolt],
        )

        self._text("发电机", 20, GENERATOR_LABEL, (cx, cy + generator.radius + 20), bold=True)
        _health_bar(
            self.surface,
            cx - 90,
            cy + generator.radius + 46,
            180,
            9,
            generator.health,
            generator.max_health,
            GENERATOR_BAR_FILL,
        )

    def _draw_turret(self, turret: TurretSnapshot) -> None:
        cx = round(turret.position.x)
        cy = round(turret.position.y)
        r = round(turret.radius)

        shadow = pygame.Rect(cx - r - 2, cy + round(r * 0.5), 2 * r + 4, round(r * 0.65))
        pygame.draw.ellipse(self.surface, (5, 10, 21), shadow)

        if turret.wreck:
            body = _diamond_points(cx, cy, r)
            pygame.draw.polygon(self.surface, WRECK_BODY, body)
            pygame.draw.polygon(self.surface, WRECK_OUTLINE, body, width=2)
            pygame.draw.line(
                self.surface,
                WRECK_OUTLINE,
                (cx - 8, cy - 8),
                (cx + 8, cy + 8),
                width=2,
            )
            pygame.draw.line(
                self.surface,
                WRECK_OUTLINE,
                (cx + 8, cy - 8),
                (cx - 8, cy + 8),
                width=2,
            )
            label = "残骸"
            label_colour = WRECK_LABEL
            bar_colour = WRECK_BAR_FILL
        else:
            pygame.draw.rect(
                self.surface,
                TURRET_OUTLINE,
                pygame.Rect(cx - 4, cy - r - 8, 8, r + 8),
                border_radius=3,
            )
            pygame.draw.circle(self.surface, TURRET_BODY, (cx, cy), r)
            pygame.draw.circle(self.surface, TURRET_OUTLINE, (cx, cy), r, width=3)
            pygame.draw.circle(
                self.surface, TURRET_INNER, (cx, cy), max(3, round(r * 0.45))
            )
            label = "炮塔"
            label_colour = TURRET_LABEL
            bar_colour = TURRET_BAR_FILL

        _health_bar(
            self.surface,
            turret.position.x - turret.radius - 6,
            turret.position.y - turret.radius - 14,
            2 * turret.radius + 12,
            5,
            turret.health,
            turret.max_health,
            bar_colour,
        )
        self._text(
            f"{round(turret.health)} / {turret.max_health}",
            13,
            label_colour,
            (turret.position.x, turret.position.y - turret.radius - 28),
            anchor="midbottom",
            bold=True,
        )
        self._text(
            label,
            15,
            label_colour,
            (turret.position.x, turret.position.y + turret.radius + 10),
            anchor="midtop",
            bold=True,
        )

    def _draw_turret_shot(self, shot: TurretShotSnapshot) -> None:
        """Draw a fading tracer from a firing turret to its target."""
        if shot.remaining_ticks <= 0:
            return
        life = shot.remaining_ticks / TURRET_SHOT_EFFECT_TICKS
        age = 1.0 - life
        sx = round(shot.position.x)
        sy = round(shot.position.y)
        ex = round(shot.target_position.x)
        ey = round(shot.target_position.y)

        pad = 12
        left = min(sx, ex) - pad
        top = min(sy, ey) - pad
        overlay = pygame.Surface(
            (abs(ex - sx) + 2 * pad, abs(ey - sy) + 2 * pad), pygame.SRCALPHA
        )
        start = (sx - left, sy - top)
        end = (ex - left, ey - top)

        pygame.draw.line(
            overlay, (*TURRET_SHOT_GLOW, round(85 * life)), start, end, 9
        )
        pygame.draw.line(
            overlay, (*TURRET_SHOT_CORE, round(255 * life)), start, end, 3
        )

        # A bright round races down the trace, then sparks where it landed.
        travel = min(1.0, age / 0.5)
        head = (
            round(start[0] + (end[0] - start[0]) * travel),
            round(start[1] + (end[1] - start[1]) * travel),
        )
        pygame.draw.circle(
            overlay, (*TURRET_SHOT_GLOW, round(150 * life)), head, 7
        )
        pygame.draw.circle(
            overlay, (*TURRET_SHOT_CORE, round(255 * life)), head, 3
        )
        if travel >= 1.0:
            spark = (age - 0.5) / 0.5
            pygame.draw.circle(
                overlay,
                (*TURRET_SHOT_CORE, round(210 * life)),
                end,
                4 + round(12 * min(1.0, spark)),
                width=2,
            )

        self.surface.blit(overlay, (left, top))

    def _draw_repair_channels(self, snapshot: GameSnapshot) -> None:
        for player in snapshot.players:
            channel = player.repair_channel
            if channel is None:
                continue
            target = _repair_target_info(snapshot, channel)
            if target is None:
                continue
            (
                target_position,
                target_health,
                target_max_health,
                target_label,
            ) = target
            label = f"修理中 · {target_label}"

            start = (round(player.position.x), round(player.position.y))
            end = (round(target_position.x), round(target_position.y))
            pygame.draw.line(self.surface, REPAIR_BEAM, start, end, width=3)
            ring_radius = 4 + (channel.ticks % 6)
            pygame.draw.circle(
                self.surface, REPAIR_BEAM, end, ring_radius, width=2
            )
            self._text(
                label,
                14,
                REPAIR_LABEL,
                (player.position.x, player.position.y - player.radius - 66),
                bold=True,
            )
            _health_bar(
                self.surface,
                player.position.x - 30,
                player.position.y - player.radius - 50,
                60,
                5,
                target_health,
                target_max_health,
                REPAIR_BAR_FILL,
            )

    def _draw_placement_feedback(self, snapshot: GameSnapshot) -> None:
        feedback = snapshot.placement_feedback
        if feedback is None:
            return
        message = (
            "炮塔已达上限"
            if feedback.failure is PlacementFailure.AT_CAP
            else "此处无法放置炮塔"
        )
        image = self._font(20, True).render(message, True, PLACEMENT_FEEDBACK_TEXT)
        rect = image.get_rect(center=(640, 662))
        panel = rect.inflate(36, 18)
        background = pygame.Surface(panel.size, pygame.SRCALPHA)
        pygame.draw.rect(
            background,
            PLACEMENT_FEEDBACK_FILL,
            background.get_rect(),
            border_radius=10,
        )
        self.surface.blit(background, panel.topleft)
        pygame.draw.rect(
            self.surface,
            PLACEMENT_FEEDBACK_EDGE,
            panel,
            width=2,
            border_radius=10,
        )
        self.surface.blit(image, rect)

    def _draw_player(
        self,
        player: PlayerSnapshot,
        *,
        shield_max_ticks: int = GUARD_SHIELD_DURATION_TICKS,
    ) -> None:
        if player.downed:
            self._draw_downed_player(player)
            return
        self._draw_player_shape(player.role, player.position, player.facing, player.radius)
        if player.shield_active:
            self._draw_shield(player, shield_max_ticks)
        elif player.shield_cooldown_ticks > 0:
            _health_bar(
                self.surface,
                player.position.x - player.radius - 8,
                player.position.y - player.radius - 16,
                2 * player.radius + 16,
                3,
                GUARD_SHIELD_COOLDOWN_TICKS - player.shield_cooldown_ticks,
                GUARD_SHIELD_COOLDOWN_TICKS,
                MUTED_TEXT,
            )
        if player.invulnerable_ticks > 0:
            pygame.draw.circle(
                self.surface,
                INVULNERABLE_RING,
                (round(player.position.x), round(player.position.y)),
                round(player.radius + 7),
                width=2,
            )
        ratio = (
            player.health / player.max_health
            if player.max_health > 0
            else 0.0
        )
        if ratio > 0.5:
            health_colour = HEALTH_BAR_GOOD
        elif ratio > 0.25:
            health_colour = HEALTH_BAR_WARN
        else:
            health_colour = HEALTH_BAR_LOW
        _health_bar(
            self.surface,
            player.position.x - player.radius - 10,
            player.position.y + player.radius + 5,
            2 * player.radius + 20,
            6,
            player.health,
            player.max_health,
            health_colour,
        )
        role_label = "守卫" if player.role is Role.GUARD else "工程师"
        weapon_name = WEAPONS_BY_KIND[player.weapon].name
        label = f"{role_label} · {weapon_name}"
        colour = GUARD_LABEL if player.role is Role.GUARD else ENGINEER_LABEL
        self._text(
            label,
            16,
            colour,
            (player.position.x, player.position.y + player.radius + 15),
            anchor="midtop",
            bold=True,
        )

    def _draw_downed_player(self, player: PlayerSnapshot) -> None:
        cx = round(player.position.x)
        cy = round(player.position.y)
        r = round(player.radius)
        body = pygame.Rect(cx - r, cy - round(r * 0.55), 2 * r, round(r * 1.1))
        pygame.draw.ellipse(self.surface, DOWNED_BODY, body)
        pygame.draw.ellipse(self.surface, DOWNED_OUTLINE, body, width=2)
        pygame.draw.line(
            self.surface,
            DOWNED_OUTLINE,
            (cx - 7, cy - 7),
            (cx + 7, cy + 7),
            width=2,
        )
        pygame.draw.line(
            self.surface,
            DOWNED_OUTLINE,
            (cx + 7, cy - 7),
            (cx - 7, cy + 7),
            width=2,
        )
        _health_bar(
            self.surface,
            cx - r - 8,
            cy - r - 16,
            2 * r + 16,
            5,
            player.downed_remaining_ticks,
            DOWNED_DURATION_TICKS,
            DEFEAT_COLOUR,
        )
        if player.revive_progress_ticks > 0:
            _health_bar(
                self.surface,
                cx - r - 8,
                cy - r - 25,
                2 * r + 16,
                5,
                player.revive_progress_ticks,
                REVIVE_TICKS,
                REVIVE_BAR_FILL,
            )
        self._text(
            "倒地",
            16,
            DOWNED_OUTLINE,
            (player.position.x, player.position.y + player.radius + 15),
            anchor="midtop",
            bold=True,
        )

    def _draw_shield(
        self, player: PlayerSnapshot, max_ticks: int = GUARD_SHIELD_DURATION_TICKS
    ) -> None:
        cx = round(player.position.x)
        cy = round(player.position.y)
        radius = round(player.radius) + 12
        angle = math.atan2(player.facing.y, player.facing.x)
        rect = pygame.Rect(cx - radius, cy - radius, 2 * radius, 2 * radius)
        pygame.draw.arc(
            self.surface,
            SHIELD_ARC,
            rect,
            angle - math.pi / 2,
            angle + math.pi / 2,
            width=4,
        )
        _health_bar(
            self.surface,
            player.position.x - player.radius - 8,
            player.position.y - player.radius - 16,
            2 * player.radius + 16,
            4,
            player.shield_remaining_ticks,
            max_ticks,
            SHIELD_BAR_FILL,
        )

    def _draw_player_shape(self, role: Role, center: Vec2, facing: Vec2, radius: float) -> None:
        cx = round(center.x)
        cy = round(center.y)
        r = round(radius)

        shadow = pygame.Rect(cx - r - 2, cy + round(r * 0.5), 2 * r + 4, round(r * 0.65))
        pygame.draw.ellipse(self.surface, (5, 10, 21), shadow)

        if role is Role.GUARD:
            pygame.draw.circle(self.surface, GUARD_BODY, (cx, cy), r)
            pygame.draw.circle(self.surface, GUARD_OUTLINE, (cx, cy), r, width=max(2, r // 5))
            pygame.draw.circle(self.surface, GUARD_INNER, (cx, cy), max(2, round(r * 0.45)))
        else:
            pygame.draw.polygon(self.surface, ENGINEER_BODY, _diamond_points(cx, cy, r))
            pygame.draw.polygon(
                self.surface,
                ENGINEER_OUTLINE,
                _diamond_points(cx, cy, r),
                width=max(2, r // 6),
            )
            pygame.draw.polygon(
                self.surface,
                ENGINEER_INNER,
                _diamond_points(cx, cy, r * 0.48),
            )

        fx, fy = facing.x, facing.y
        if fx == 0.0 and fy == 0.0:
            fx, fy = 0.0, 1.0
        px, py = -fy, fx
        tip = (cx + fx * (r + 10), cy + fy * (r + 10))
        base_x = cx + fx * (r * 0.42)
        base_y = cy + fy * (r * 0.42)
        spread = r * 0.60
        left = (base_x + px * spread, base_y + py * spread)
        right = (base_x - px * spread, base_y - py * spread)
        pygame.draw.polygon(self.surface, FACING_MARK, [tip, left, right])

    def _draw_slash_effect(
        self,
        effect: SlashEffectSnapshot,
        element_palette: tuple[
            tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]
        ]
        | None = None,
    ) -> None:
        """Draw the guard's fading fan, in the direction of the swing."""
        if effect.remaining_ticks <= 0:
            return
        weapon = WEAPONS_BY_KIND[effect.weapon]
        if effect.weapon is WeaponKind.AXE:
            fill, edge, trail = AXE_FILL, AXE_EDGE, AXE_TRAIL
        elif effect.weapon is WeaponKind.SPEAR:
            fill, edge, trail = SPEAR_FILL, SPEAR_EDGE, SPEAR_TRAIL
        else:
            fill, edge, trail = SLASH_FILL, SLASH_EDGE, SLASH_TRAIL
        if element_palette is not None:
            fill, edge, trail = element_palette
        reach = effect.reach if effect.reach is not None else weapon.reach
        life = effect.remaining_ticks / GUARD_SLASH_EFFECT_TICKS
        fx, fy = effect.facing.x, effect.facing.y
        if fx == 0.0 and fy == 0.0:
            fx, fy = 0.0, 1.0
        centre_angle = math.atan2(fy, fx)
        half_angle = math.radians(weapon.half_angle_degrees)

        # The blade sweeps outwards during the first half of the flash, then
        # the whole fan simply fades away.
        sweep = min(1.0, (1.0 - life) / 0.55)
        radius = reach * (0.62 + 0.38 * sweep)
        inner = max(24.0, radius - 30.0)

        pad = 8
        half_size = int(math.ceil(reach)) + pad
        overlay = pygame.Surface((half_size * 2, half_size * 2), pygame.SRCALPHA)
        origin = half_size
        steps = 28
        outer_arc: list[tuple[int, int]] = []
        inner_arc: list[tuple[int, int]] = []
        for index in range(steps + 1):
            angle = centre_angle - half_angle + 2.0 * half_angle * index / steps
            cos_a, sin_a = math.cos(angle), math.sin(angle)
            outer_arc.append(
                (round(origin + cos_a * radius), round(origin + sin_a * radius))
            )
            inner_arc.append(
                (round(origin + cos_a * inner), round(origin + sin_a * inner))
            )

        pygame.draw.polygon(
            overlay, (*fill, round(120 * life)), outer_arc + inner_arc[::-1]
        )
        pygame.draw.lines(
            overlay, (*fill, round(90 * life)), False, outer_arc, 13
        )
        pygame.draw.lines(
            overlay, (*edge, round(255 * life)), False, outer_arc, 5
        )
        pygame.draw.lines(
            overlay, (*trail, round(210 * life)), False, inner_arc, 2
        )
        self.surface.blit(
            overlay,
            (
                round(effect.position.x) - half_size,
                round(effect.position.y) - half_size,
            ),
        )

    def _draw_effect(self, effect: EffectSnapshot) -> None:
        """Draw one short-lived combat flourish."""
        if effect.remaining_ticks <= 0 or effect.max_ticks <= 0:
            return
        life = effect.remaining_ticks / effect.max_ticks
        age = 1.0 - life
        radius = max(4.0, effect.radius)
        pad = 12
        half_size = int(math.ceil(radius)) + pad
        overlay = pygame.Surface((half_size * 2, half_size * 2), pygame.SRCALPHA)
        origin = (half_size, half_size)
        alpha = max(0, round(255 * life))

        def point(angle: float, distance: float) -> tuple[int, int]:
            return (
                round(origin[0] + math.cos(angle) * distance),
                round(origin[1] + math.sin(angle) * distance),
            )

        if effect.kind is EffectKind.HIT:
            reach = radius * (0.45 + 0.55 * age)
            for index in range(8):
                angle = index * math.tau / 8 + 0.35
                pygame.draw.line(
                    overlay,
                    (255, 246, 206, alpha),
                    point(angle, reach * 0.42),
                    point(angle, reach),
                    3,
                )
            pygame.draw.circle(
                overlay,
                (255, 250, 226, alpha),
                origin,
                max(1, round(reach * 0.22)),
            )
        elif effect.kind is EffectKind.DEATH:
            ring = radius * (0.30 + 0.80 * age)
            pygame.draw.circle(
                overlay, (255, 214, 160, alpha), origin, round(ring), width=3
            )
            for index in range(12):
                angle = index * math.tau / 12 + age * 0.8
                pygame.draw.line(
                    overlay,
                    (255, 240, 210, alpha),
                    point(angle, ring * 0.45),
                    point(angle, ring),
                    2,
                )
            core = max(1, round(radius * 0.18 * (1.0 - age)))
            pygame.draw.circle(overlay, (255, 250, 236, alpha), origin, core)
        elif effect.kind in (EffectKind.BLAST, EffectKind.BOSS_SLAM):
            if effect.kind is EffectKind.BLAST:
                colour = (255, 120, 60)
                edge = (255, 220, 140)
            else:
                colour = (230, 74, 96)
                edge = (255, 190, 170)
            ring = radius * (0.35 + 0.68 * age)
            pygame.draw.circle(
                overlay, (*colour, round(80 * life)), origin, round(ring)
            )
            pygame.draw.circle(
                overlay, (*edge, alpha), origin, round(ring), width=4
            )
            pygame.draw.circle(
                overlay,
                (*edge, round(alpha * 0.7)),
                origin,
                round(ring * 0.55),
                width=2,
            )
        elif effect.kind is EffectKind.BLOCK:
            arc = radius * (0.55 + 0.45 * age)
            rect = pygame.Rect(
                origin[0] - round(arc),
                origin[1] - round(arc),
                round(arc) * 2,
                round(arc) * 2,
            )
            pygame.draw.arc(
                overlay, (168, 232, 255, alpha), rect, -0.9, 0.9, 5
            )
            pygame.draw.circle(
                overlay,
                (208, 246, 255, round(alpha * 0.8)),
                origin,
                round(arc * 0.75),
                width=2,
            )
        elif effect.kind is EffectKind.REVIVE:
            ring = radius * (0.30 + 0.70 * age)
            pygame.draw.circle(
                overlay, (126, 240, 170, alpha), origin, round(ring), width=3
            )
            pygame.draw.line(
                overlay,
                (206, 255, 220, alpha),
                point(0, ring * 0.35),
                point(math.pi, ring * 0.35),
                4,
            )
            pygame.draw.line(
                overlay,
                (206, 255, 220, alpha),
                point(math.pi / 2, ring * 0.35),
                point(-math.pi / 2, ring * 0.35),
                4,
            )
        elif effect.kind is EffectKind.ULTIMATE_GUARD:
            for index in range(3):
                ring = radius * (0.30 + 0.70 * age) * (1.0 - index * 0.16)
                pygame.draw.circle(
                    overlay,
                    (*ULTIMATE_GUARD_FILL, round((180 - index * 40) * life)),
                    origin,
                    max(2, round(ring)),
                    width=max(2, 5 - index),
                )
            for index in range(6):
                angle = index * math.tau / 6 + age * 2.6
                pygame.draw.line(
                    overlay,
                    (*ULTIMATE_GUARD_EDGE, alpha),
                    point(angle, radius * 0.24),
                    point(angle + 0.35, radius * (0.5 + 0.5 * age)),
                    4,
                )
        elif effect.kind is EffectKind.ULTIMATE_ENGINEER:
            for index in range(3):
                ring = radius * (0.15 + 0.85 * age) * (1.0 - index * 0.20)
                pygame.draw.circle(
                    overlay,
                    (*ULTIMATE_ENGINEER_FILL, round((170 - index * 35) * life)),
                    origin,
                    max(2, round(ring)),
                    width=max(2, 5 - index),
                )
            for index in range(10):
                angle = index * math.tau / 10 + age * 1.4
                pygame.draw.lines(
                    overlay,
                    (*ULTIMATE_ENGINEER_EDGE, alpha),
                    False,
                    [
                        point(angle, radius * 0.25),
                        point(angle + 0.06, radius * 0.55),
                        point(angle - 0.04, radius * 0.8),
                    ],
                    3,
                )
        elif effect.kind is EffectKind.CRIT:
            reach = radius * (0.55 + 0.45 * age)
            for index in range(10):
                angle = index * math.tau / 10 + age * 0.9
                outer = reach * (1.0 if index % 2 == 0 else 0.72)
                pygame.draw.line(
                    overlay,
                    (255, 220, 120, alpha),
                    point(angle, reach * 0.32),
                    point(angle, outer),
                    3,
                )
            pygame.draw.circle(
                overlay,
                (255, 246, 204, alpha),
                origin,
                max(1, round(radius * 0.20)),
                width=2,
            )
        elif effect.kind is EffectKind.LIGHTNING:
            for index in range(5):
                angle = index * math.tau / 5 + age * 2.0
                points = [origin]
                for step in range(1, 4):
                    offset_angle = angle + (0.26 if step % 2 else -0.26)
                    points.append(
                        point(offset_angle, radius * step / 3.0)
                    )
                pygame.draw.lines(
                    overlay, (170, 230, 255, alpha), False, points, 2
                )
            pygame.draw.circle(
                overlay, (240, 252, 255, alpha), origin, 3
            )
        else:
            pygame.draw.circle(
                overlay, (255, 240, 200, alpha), origin, round(radius * age), width=2
            )

        self.surface.blit(
            overlay,
            (
                round(effect.position.x) - half_size,
                round(effect.position.y) - half_size,
            ),
        )

    def _draw_enemy(self, enemy: EnemySnapshot) -> None:
        if enemy.kind is EnemyKind.CRAWLER:
            self._draw_crawler(enemy)
        elif enemy.kind is EnemyKind.CHARGER:
            self._draw_charger(enemy)
        elif enemy.kind is EnemyKind.BLOATER:
            self._draw_bloater(enemy)
        elif enemy.kind is EnemyKind.BOSS:
            self._draw_boss(enemy)
        self._draw_enemy_status(enemy)

    def _draw_enemy_status(self, enemy: EnemySnapshot) -> None:
        """Draw burn and poison markers around a debuffed enemy."""
        cx = enemy.position.x
        cy = enemy.position.y
        r = enemy.radius
        if enemy.burn_remaining_ticks > 0:
            pygame.draw.circle(
                self.surface,
                HEX_BURN_COLOUR,
                (round(cx), round(cy)),
                max(2, round(r) + 5),
                width=1,
            )
            for index in range(3):
                angle = -math.pi / 2 + (index - 1) * 0.5
                x = cx + math.cos(angle) * (r + 8.0)
                y = cy + math.sin(angle) * (r + 8.0)
                pygame.draw.circle(
                    self.surface,
                    HEX_BURN_COLOUR,
                    (round(x), round(y)),
                    3,
                )
        if enemy.poison_remaining_ticks > 0:
            pygame.draw.circle(
                self.surface,
                HEX_POISON_COLOUR,
                (round(cx), round(cy)),
                max(2, round(r) + 8),
                width=1,
            )
            for index in range(3):
                angle = math.pi / 2 + (index - 1) * 0.5
                x = cx + math.cos(angle) * (r + 10.0)
                y = cy + math.sin(angle) * (r + 10.0)
                pygame.draw.circle(
                    self.surface,
                    HEX_POISON_COLOUR,
                    (round(x), round(y)),
                    2,
                )

    def _draw_boss(self, enemy: EnemySnapshot) -> None:
        cx = round(enemy.position.x)
        cy = round(enemy.position.y)
        r = round(enemy.radius)
        phase = enemy.enemy_id * 0.9 + enemy.boss_wave * 0.5

        aura_size = (r + 28) * 2
        aura = pygame.Surface((aura_size, aura_size), pygame.SRCALPHA)
        centre = (r + 28, r + 28)
        pygame.draw.circle(aura, (196, 76, 150, 42), centre, r + 24)
        pygame.draw.circle(aura, (255, 170, 220, 110), centre, r + 18, width=2)
        self.surface.blit(aura, (cx - r - 28, cy - r - 28))

        for index in range(12):
            angle = index * math.tau / 12 + phase
            side_angle = 0.17
            left = (
                round(cx + math.cos(angle - side_angle) * r * 0.86),
                round(cy + math.sin(angle - side_angle) * r * 0.86),
            )
            right = (
                round(cx + math.cos(angle + side_angle) * r * 0.86),
                round(cy + math.sin(angle + side_angle) * r * 0.86),
            )
            tip = (
                round(cx + math.cos(angle) * (r + 9)),
                round(cy + math.sin(angle) * (r + 9)),
            )
            pygame.draw.polygon(self.surface, BOSS_BODY, [left, tip, right])
            pygame.draw.polygon(self.surface, BOSS_OUTLINE, [left, tip, right], width=1)

        body = []
        for index in range(16):
            angle = index * math.tau / 16 + phase * 0.25
            body_radius = r * (1.0 if index % 2 == 0 else 0.82)
            body.append(
                (
                    round(cx + math.cos(angle) * body_radius),
                    round(cy + math.sin(angle) * body_radius),
                )
            )
        pygame.draw.polygon(self.surface, BOSS_BODY, body)
        pygame.draw.polygon(self.surface, BOSS_OUTLINE, body, width=3)
        pygame.draw.circle(
            self.surface, BOSS_INNER, (cx, cy), max(4, round(r * 0.55))
        )
        pygame.draw.circle(
            self.surface,
            BOSS_OUTLINE,
            (cx, cy),
            max(4, round(r * 0.55)),
            width=2,
        )

        for side in (-1, 1):
            eye_x = cx + round(side * r * 0.42)
            eye_y = cy - round(r * 0.22)
            pygame.draw.circle(
                self.surface, BOSS_EYE, (eye_x, eye_y), max(3, r // 5)
            )
            pygame.draw.circle(
                self.surface,
                BOSS_INNER,
                (eye_x, eye_y),
                max(1, r // 10),
            )
            horn_base = (cx + round(side * r * 0.42), cy - round(r * 0.62))
            horn_tip = (cx + round(side * r * 0.78), cy - round(r * 1.18))
            horn_back = (cx + round(side * r * 0.82), cy - round(r * 0.4))
            pygame.draw.polygon(
                self.surface,
                BOSS_OUTLINE,
                [horn_base, horn_tip, horn_back],
            )

        _health_bar(
            self.surface,
            cx - r - 20,
            cy - r - 22,
            2 * r + 40,
            7,
            enemy.health,
            enemy.max_health,
            BOSS_BAR_FILL,
        )
        self._text(
            f"{BOSS_NAME} · {enemy.boss_wave} 阶",
            15,
            BOSS_OUTLINE,
            (cx, cy - r - 28),
            anchor="midbottom",
            bold=True,
        )

    def _draw_boss_bar(self, snapshot: GameSnapshot) -> None:
        boss = snapshot.boss
        if boss is None:
            return
        rect = pygame.Rect(360, 72, 520, 40)
        overlay = pygame.Surface(rect.size, pygame.SRCALPHA)
        overlay.fill((24, 8, 24, 212))
        self.surface.blit(overlay, rect.topleft)
        pygame.draw.rect(
            self.surface, BOSS_OUTLINE, rect, width=2, border_radius=12
        )
        self._text(
            f"{BOSS_NAME} · 第 {boss.boss_wave} 阶",
            17,
            BOSS_OUTLINE,
            (rect.x + 12.0, rect.centery),
            anchor="midleft",
            bold=True,
        )
        _health_bar(
            self.surface,
            rect.x + 190,
            rect.centery - 5,
            240,
            10,
            boss.health,
            boss.max_health,
            BOSS_BAR_FILL,
        )
        self._text(
            f"{round(boss.health)} / {boss.max_health}",
            14,
            BODY_TEXT,
            (rect.right - 10.0, rect.centery),
            anchor="midright",
        )

    def _draw_crawler(self, enemy: EnemySnapshot) -> None:
        cx = round(enemy.position.x)
        cy = round(enemy.position.y)
        r = round(enemy.radius)

        shadow = pygame.Rect(cx - r - 2, cy + round(r * 0.5), 2 * r + 4, round(r * 0.65))
        pygame.draw.ellipse(self.surface, (5, 10, 21), shadow)

        for angle in (30, 90, 150, 210, 270, 330):
            radians = math.radians(angle)
            start = (
                cx + math.cos(radians) * r * 0.72,
                cy + math.sin(radians) * r * 0.72,
            )
            end = (
                cx + math.cos(radians) * (r + 6),
                cy + math.sin(radians) * (r + 6),
            )
            pygame.draw.line(self.surface, CRAWLER_OUTLINE, start, end, width=2)

        pygame.draw.circle(self.surface, CRAWLER_BODY, (cx, cy), r)
        pygame.draw.circle(self.surface, CRAWLER_OUTLINE, (cx, cy), r, width=2)
        pygame.draw.circle(self.surface, CRAWLER_INNER, (cx, cy), max(2, r // 2))
        pygame.draw.circle(self.surface, CRAWLER_OUTLINE, (cx - 4, cy - 4), 2)
        pygame.draw.circle(self.surface, CRAWLER_OUTLINE, (cx + 4, cy - 4), 2)

        if enemy.health < enemy.max_health:
            _health_bar(
                self.surface,
                cx - r - 6,
                cy - r - 13,
                2 * r + 12,
                4,
                enemy.health,
                enemy.max_health,
                CRAWLER_BAR_FILL,
            )
        self._text(
            "爬行者",
            13,
            CRAWLER_OUTLINE,
            (cx, cy + r + 7),
            anchor="midtop",
            bold=True,
        )

    def _draw_charger(self, enemy: EnemySnapshot) -> None:
        cx = round(enemy.position.x)
        cy = round(enemy.position.y)
        r = round(enemy.radius)
        dx = enemy.dash_direction.x
        dy = enemy.dash_direction.y

        if enemy.mode is EnemyMode.CHARGING:
            length = 140
            end = (round(cx + dx * length), round(cy + dy * length))
            pygame.draw.line(
                self.surface,
                CHARGER_TELEGRAPH,
                (cx, cy),
                end,
                width=3,
            )
            if dx != 0.0 or dy != 0.0:
                angle = math.atan2(dy, dx)
                left = (
                    end[0] - math.cos(angle - 0.5) * 14,
                    end[1] - math.sin(angle - 0.5) * 14,
                )
                right = (
                    end[0] - math.cos(angle + 0.5) * 14,
                    end[1] - math.sin(angle + 0.5) * 14,
                )
                pygame.draw.polygon(
                    self.surface,
                    CHARGER_TELEGRAPH,
                    [end, left, right],
                )
            _health_bar(
                self.surface,
                cx - r - 10,
                cy - r - 20,
                2 * r + 20,
                5,
                CHARGER_CHARGE_TICKS - enemy.charge_ticks_remaining,
                CHARGER_CHARGE_TICKS,
                CHARGER_TELEGRAPH,
            )
        elif enemy.mode is EnemyMode.DASHING:
            tail = (
                round(cx - dx * 42),
                round(cy - dy * 42),
            )
            pygame.draw.line(
                self.surface,
                CHARGER_DASH,
                tail,
                (cx, cy),
                width=5,
            )
            pygame.draw.circle(
                self.surface,
                CHARGER_DASH,
                (cx, cy),
                r + 5,
                width=2,
            )

        shadow = pygame.Rect(cx - r - 2, cy + round(r * 0.5), 2 * r + 4, round(r * 0.65))
        pygame.draw.ellipse(self.surface, (5, 10, 21), shadow)

        horn_left = [
            (cx - r * 0.65, cy - r * 0.55),
            (cx - r * 0.95, cy - r * 1.15),
            (cx - r * 0.18, cy - r * 0.90),
        ]
        horn_right = [
            (cx + r * 0.65, cy - r * 0.55),
            (cx + r * 0.95, cy - r * 1.15),
            (cx + r * 0.18, cy - r * 0.90),
        ]
        pygame.draw.polygon(self.surface, CHARGER_OUTLINE, horn_left)
        pygame.draw.polygon(self.surface, CHARGER_OUTLINE, horn_right)

        body = _diamond_points(cx, cy, r + 4)
        pygame.draw.polygon(self.surface, CHARGER_BODY, body)
        pygame.draw.polygon(self.surface, CHARGER_OUTLINE, body, width=2)
        pygame.draw.polygon(
            self.surface,
            CHARGER_INNER,
            _diamond_points(cx, cy, r * 0.50),
        )
        pygame.draw.circle(self.surface, CHARGER_OUTLINE, (cx - 4, cy - 4), 2)
        pygame.draw.circle(self.surface, CHARGER_OUTLINE, (cx + 4, cy - 4), 2)

        if enemy.health < enemy.max_health:
            _health_bar(
                self.surface,
                cx - r - 8,
                cy + r + 24,
                2 * r + 16,
                4,
                enemy.health,
                enemy.max_health,
                CHARGER_BAR_FILL,
            )
        if enemy.mode is EnemyMode.STUNNED:
            self._text(
                "硬直",
                14,
                CHARGER_TELEGRAPH,
                (cx, cy - r - 24),
                bold=True,
            )
        self._text(
            "冲锋者",
            13,
            CHARGER_OUTLINE,
            (cx, cy + r + 7),
            anchor="midtop",
            bold=True,
        )

    def _draw_bloater(self, enemy: EnemySnapshot) -> None:
        cx = round(enemy.position.x)
        cy = round(enemy.position.y)
        r = round(enemy.radius)
        fusing = enemy.mode is EnemyMode.FUSING

        if fusing:
            self._draw_bloater_blast_warning(enemy)

        shadow = pygame.Rect(cx - r - 2, cy + round(r * 0.5), 2 * r + 4, round(r * 0.65))
        pygame.draw.ellipse(self.surface, (5, 10, 21), shadow)

        body = [
            (
                cx + math.cos(index * math.tau / 8 + math.pi / 8) * r,
                cy + math.sin(index * math.tau / 8 + math.pi / 8) * r,
            )
            for index in range(8)
        ]
        pygame.draw.polygon(self.surface, BLOATER_BODY, body)
        pygame.draw.polygon(self.surface, BLOATER_OUTLINE, body, width=2)
        pygame.draw.circle(
            self.surface, BLOATER_INNER, (cx, cy), max(3, round(r * 0.50))
        )
        for angle, scale in ((20, 0.55), (140, 0.70), (260, 0.60)):
            radians = math.radians(angle)
            pygame.draw.circle(
                self.surface,
                BLOATER_OUTLINE,
                (
                    round(cx + math.cos(radians) * r * scale),
                    round(cy + math.sin(radians) * r * scale),
                ),
                max(2, round(r * 0.14)),
            )

        health_y = cy - r - 13
        if enemy.health < enemy.max_health:
            _health_bar(
                self.surface,
                cx - r - 6,
                health_y,
                2 * r + 12,
                4,
                enemy.health,
                enemy.max_health,
                BLOATER_BAR_FILL,
            )
        if fusing:
            _health_bar(
                self.surface,
                cx - r - 10,
                health_y - 10,
                2 * r + 20,
                5,
                enemy.fuse_ticks_remaining,
                BLOATER_FUSE_TICKS,
                BLOATER_FUSE_BAR_FILL,
            )
            self._text(
                f"引信 {enemy.fuse_ticks_remaining / FIXED_FPS:.1f} 秒",
                15,
                BLOATER_FUSE,
                (cx, health_y - 20),
                anchor="midbottom",
                bold=True,
            )
        self._text(
            "爆破者",
            14,
            BLOATER_OUTLINE,
            (cx, cy + r + 9),
            anchor="midtop",
            bold=True,
        )

    def _draw_bloater_blast_warning(self, enemy: EnemySnapshot) -> None:
        cx = round(enemy.position.x)
        cy = round(enemy.position.y)
        radius = round(BLOATER_EXPLOSION_RADIUS)
        overlay = pygame.Surface((2 * radius + 4, 2 * radius + 4), pygame.SRCALPHA)
        pygame.draw.circle(
            overlay,
            (*BLOATER_BLAST, 28),
            (radius + 2, radius + 2),
            radius,
        )
        self.surface.blit(overlay, (cx - radius - 2, cy - radius - 2))
        pygame.draw.circle(
            self.surface, BLOATER_BLAST, (cx, cy), radius, width=3
        )
        pulse = 8 + round(6 * ((enemy.fuse_ticks_remaining % 30) / 30))
        pygame.draw.circle(
            self.surface,
            BLOATER_FUSE,
            (cx, cy),
            radius - pulse,
            width=1,
        )

    def _draw_spawn_warning(self, warning: SpawnWarning) -> None:
        x = min(max(warning.position.x, 24.0), FIELD_WIDTH - 24.0)
        y = min(max(warning.position.y, 84.0), FIELD_HEIGHT - 28.0)
        pulse = warning.remaining_ticks % 30
        radius = 12 + round(6 * pulse / 30)
        centre = (round(x), round(y))
        if warning.kind is EnemyKind.CHARGER:
            colour = CHARGER_OUTLINE
            label = "冲锋者"
        elif warning.kind is EnemyKind.BLOATER:
            colour = BLOATER_OUTLINE
            label = "爆破者"
        elif warning.kind is EnemyKind.BOSS:
            colour = BOSS_OUTLINE
            label = BOSS_NAME
        else:
            colour = WARNING_COLOUR
            label = "爬行者"
        pygame.draw.circle(self.surface, colour, centre, radius, width=2)
        pygame.draw.circle(self.surface, colour, centre, 3)
        pygame.draw.line(
            self.surface,
            colour,
            (centre[0] - radius - 5, centre[1]),
            (centre[0] + radius + 5, centre[1]),
            width=1,
        )
        pygame.draw.line(
            self.surface,
            colour,
            (centre[0], centre[1] - radius - 5),
            (centre[0], centre[1] + radius + 5),
            width=1,
        )
        self._text("!", 20, colour, (x, y), bold=True)
        self._text(label, 14, colour, (x, y + 24), bold=True)

    def _draw_projectile(
        self,
        projectile: ProjectileSnapshot,
        element_palette: tuple[
            tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]
        ]
        | None = None,
    ) -> None:
        cx = round(projectile.position.x)
        cy = round(projectile.position.y)
        tail = (
            round(projectile.position.x - projectile.direction.x * 16),
            round(projectile.position.y - projectile.direction.y * 16),
        )
        if element_palette is not None:
            glow, core, _ = element_palette
        else:
            glow, core = PROJECTILE_GLOW, PROJECTILE_CORE
        radius = 7.0 + projectile.radius
        pygame.draw.line(self.surface, glow, tail, (cx, cy), width=3)
        pygame.draw.circle(self.surface, glow, (cx, cy), round(radius))
        pygame.draw.circle(self.surface, core, (cx, cy), round(4.0 + projectile.radius * 0.6))

    # -- HUD ---------------------------------------------------------------

    def _draw_hud(self, snapshot: GameSnapshot) -> None:
        width, _ = WINDOW_SIZE
        hud = pygame.Surface((width, 64), pygame.SRCALPHA)
        hud.fill(HUD_FILL)
        self.surface.blit(hud, (0, 0))
        pygame.draw.line(self.surface, HUD_EDGE, (0, 64), (width, 64))

        centre_y = 32

        pygame.draw.circle(self.surface, GUARD_BODY, (30, centre_y), 9)
        pygame.draw.circle(self.surface, GUARD_OUTLINE, (30, centre_y), 9, width=2)
        guard_text = (
            "守卫  倒地"
            if snapshot.guard.downed
            else f"守卫  {snapshot.guard.health} / {snapshot.guard.max_health}"
        )
        self._text(
            guard_text,
            20,
            DEFEAT_COLOUR if snapshot.guard.downed else BODY_TEXT,
            (50.0, centre_y),
            anchor="midleft",
        )

        pygame.draw.polygon(self.surface, GENERATOR_BODY, _gear_points(276, centre_y, 12, 10))
        pygame.draw.circle(self.surface, GENERATOR_INNER, (276, centre_y), 5)
        self._text(
            f"发电机  {round(snapshot.generator.health)} / {snapshot.generator.max_health}",
            20,
            GENERATOR_LABEL,
            (296.0, centre_y),
            anchor="midleft",
        )

        self._text(
            f"波次  {snapshot.wave} / {snapshot.wave_count}",
            21,
            ACCENT_BLUE,
            (590.0, centre_y),
            bold=True,
        )
        self._text(
            f"齿轮  {snapshot.scrap}",
            22,
            ACCENT_GOLD,
            (760.0, centre_y),
            bold=True,
        )
        wrecks = sum(1 for turret in snapshot.turrets if turret.wreck)
        turret_text = f"炮塔  {len(snapshot.turrets)} / {snapshot.turret_cap}"
        if wrecks:
            turret_text += f" · 残骸 {wrecks}"
        self._text(
            turret_text,
            20,
            TURRET_LABEL,
            (850.0, centre_y),
            anchor="midleft",
            bold=True,
        )

        engineer_text = (
            "工程师  倒地"
            if snapshot.engineer.downed
            else f"工程师  {snapshot.engineer.health} / {snapshot.engineer.max_health}"
        )
        engineer_width = self._text_width(engineer_text, 20)
        icon_x = width - 24 - engineer_width - 18
        pygame.draw.polygon(
            self.surface, ENGINEER_BODY, _diamond_points(icon_x, centre_y, 9)
        )
        pygame.draw.polygon(
            self.surface,
            ENGINEER_OUTLINE,
            _diamond_points(icon_x, centre_y, 9),
            width=2,
        )
        self._text(
            engineer_text,
            20,
            DEFEAT_COLOUR if snapshot.engineer.downed else BODY_TEXT,
            (width - 24.0, centre_y),
            anchor="midright",
        )

    def _draw_hex_status(self, snapshot: GameSnapshot) -> None:
        """Bottom-left summary of owned Hexes and the next-kill progress."""
        owned = [
            f"{HEX_SHORT_NAMES[kind]}{snapshot.hex_level(kind)}"
            for kind in HEX_KINDS
            if snapshot.hex_level(kind) > 0
        ]
        owned_text = (
            "海克斯  " + " · ".join(owned) if owned else "海克斯  暂无"
        )
        self._text(
            owned_text,
            15,
            BODY_TEXT,
            (20.0, 670.0),
            anchor="midleft",
        )
        all_maxed = all(
            snapshot.hex_level(kind) >= HEX_MAX_LEVEL for kind in HEX_KINDS
        )
        if all_maxed:
            progress_text = f"海克斯已全部满级 · 击杀 {snapshot.kills}"
        else:
            next_kill = (snapshot.hex_offers_given + 1) * HEX_KILL_THRESHOLD
            remaining = max(0, next_kill - snapshot.kills)
            progress_text = (
                f"幸运 Lv.{snapshot.hex_level(HexKind.LUCK)} · "
                f"击杀 {snapshot.kills} · 下次海克斯还差 {remaining} 只"
            )
        self._text(
            progress_text,
            15,
            MUTED_TEXT,
            (20.0, 696.0),
            anchor="midleft",
        )

    def _draw_status_chip(
        self,
        text: str,
        x: float,
        y: float,
        colour: tuple[int, int, int],
    ) -> float:
        image = self._font(15, True).render(text, True, colour)
        rect = image.get_rect()
        panel = rect.inflate(22, 10)
        panel.midleft = (round(x), round(y))
        background = pygame.Surface(panel.size, pygame.SRCALPHA)
        pygame.draw.rect(
            background,
            STATUS_CHIP_FILL,
            background.get_rect(),
            border_radius=9,
        )
        self.surface.blit(background, panel.topleft)
        pygame.draw.rect(
            self.surface,
            STATUS_CHIP_EDGE,
            panel,
            width=1,
            border_radius=9,
        )
        self.surface.blit(image, image.get_rect(center=panel.center))
        return float(panel.right + 8)

    def _draw_status_chips(self, snapshot: GameSnapshot) -> None:
        # Below the top-edge spawn warnings (their kind label ends near y=125).
        y = 142.0
        x = 10.0

        guard = snapshot.guard
        if guard.downed:
            shield_text = "举盾：倒地"
            shield_colour = DEFEAT_COLOUR
        elif guard.shield_active:
            shield_text = (
                f"举盾：使用中 {guard.shield_remaining_ticks / FIXED_FPS:.1f} 秒"
            )
            shield_colour = SHIELD_BAR_FILL
        elif guard.shield_cooldown_ticks > 0:
            shield_text = (
                f"举盾：冷却 {guard.shield_cooldown_ticks / FIXED_FPS:.1f} 秒"
            )
            shield_colour = NOT_READY_COLOUR
        else:
            shield_text = "举盾：可用"
            shield_colour = READY_COLOUR
        x = self._draw_status_chip(shield_text, x, y, shield_colour)

        channel = snapshot.engineer.repair_channel
        if channel is not None:
            target = _repair_target_info(snapshot, channel)
            if target is not None:
                _, target_health, target_max, target_label = target
                percent = (
                    0
                    if target_max <= 0
                    else round(100 * target_health / target_max)
                )
                x = self._draw_status_chip(
                    f"修理 {target_label} {percent}%",
                    x,
                    y,
                    REPAIR_LABEL,
                )

        for player in snapshot.players:
            if not player.downed:
                continue
            role_label = "守卫" if player.role is Role.GUARD else "工程师"
            if player.revive_progress_ticks > 0:
                percent = round(
                    100 * player.revive_progress_ticks / REVIVE_TICKS
                )
                text = f"救援 {role_label} {percent}%"
                colour = REVIVE_BAR_FILL
            else:
                text = (
                    f"倒地 {role_label} "
                    f"{player.downed_remaining_ticks / FIXED_FPS:.1f} 秒"
                )
                colour = DEFEAT_COLOUR
            x = self._draw_status_chip(text, x, y, colour)

        for role_label, player in (
            ("守卫", snapshot.guard),
            ("工程师", snapshot.engineer),
        ):
            if player.downed:
                ultimate_text = f"{role_label}大招：倒地"
                ultimate_colour = DEFEAT_COLOUR
            elif player.ultimate_cooldown_ticks == 0:
                ultimate_text = f"{role_label}大招：就绪"
                ultimate_colour = ACCENT_GOLD
            else:
                ultimate_text = (
                    f"{role_label}大招："
                    f"{player.ultimate_cooldown_ticks / FIXED_FPS:.1f} 秒"
                )
                ultimate_colour = NOT_READY_COLOUR
            x = self._draw_status_chip(
                ultimate_text, x, y, ultimate_colour
            )

    # -- pause -------------------------------------------------------------

    def _draw_intermission_overlay(self, snapshot: GameSnapshot) -> None:
        if snapshot.catalogue_open:
            self._draw_catalogue_overlay(snapshot)
            return
        panel = pygame.Rect(340, 500, 600, 150)
        self._draw_panel(panel)
        self._text("整备期", 34, ACCENT_GOLD, (640.0, 524.0), bold=True)
        self._text(
            f"第 {snapshot.wave} 波已清空 · 无倒计时",
            18,
            MUTED_TEXT,
            (640.0, 556.0),
        )
        guard_ready = snapshot.guard.ready
        engineer_ready = snapshot.engineer.ready
        self._text(
            "守卫：已就绪" if guard_ready else "守卫：未就绪",
            20,
            READY_COLOUR if guard_ready else NOT_READY_COLOUR,
            (390.0, 588.0),
            anchor="midleft",
            bold=True,
        )
        self._text(
            "工程师：已就绪" if engineer_ready else "工程师：未就绪",
            20,
            READY_COLOUR if engineer_ready else NOT_READY_COLOUR,
            (890.0, 588.0),
            anchor="midright",
            bold=True,
        )
        self._text(
            "短按 E 打开升级目录 · 空格 / Enter 切换就绪，两人就绪开下一波",
            16,
            MUTED_TEXT,
            (640.0, 626.0),
        )

    def _draw_catalogue_overlay(self, snapshot: GameSnapshot) -> None:
        width, height = WINDOW_SIZE
        veil = pygame.Surface((width, height), pygame.SRCALPHA)
        veil.fill((3, 7, 17, 196))
        self.surface.blit(veil, (0, 0))

        panel = pygame.Rect(64, 80, 1152, 588)
        self._draw_panel(panel)
        self._text(
            "升级目录",
            32,
            ACCENT_GOLD,
            (96.0, 110.0),
            anchor="midleft",
            bold=True,
        )
        self._text(
            f"共享齿轮  {snapshot.scrap}",
            24,
            ACCENT_GOLD,
            (1184.0, 110.0),
            anchor="midright",
            bold=True,
        )
        self._text("适用", 15, MUTED_TEXT, (124.0, 146.0), anchor="midleft")
        self._text("升级", 15, MUTED_TEXT, (216.0, 146.0), anchor="midleft")
        self._text("等级", 15, MUTED_TEXT, (420.0, 146.0), anchor="midleft")
        self._text("效果", 15, MUTED_TEXT, (600.0, 146.0), anchor="midleft")
        self._text(
            "下一级价格",
            15,
            MUTED_TEXT,
            (1184.0, 146.0),
            anchor="midright",
        )

        for index, definition in enumerate(UPGRADES):
            top = 156 + index * 41
            selected = snapshot.catalogue_highlight is definition.kind
            row = pygame.Rect(88, top, 1104, 36)
            if selected:
                fill = CATALOGUE_ROW_HIGHLIGHT_FILL
            elif index % 2:
                fill = CATALOGUE_ROW_ALT_FILL
            else:
                fill = CATALOGUE_ROW_FILL
            pygame.draw.rect(self.surface, fill, row, border_radius=8)
            if selected:
                pygame.draw.rect(
                    self.surface,
                    CATALOGUE_ROW_HIGHLIGHT_EDGE,
                    row,
                    width=2,
                    border_radius=8,
                )
                pygame.draw.polygon(
                    self.surface,
                    CATALOGUE_ROW_HIGHLIGHT_EDGE,
                    [
                        (102, top + 11),
                        (102, top + 25),
                        (114, top + 18),
                    ],
                )

            level = snapshot.upgrade_level(definition.kind)
            self._text(
                CATALOGUE_OWNER_LABELS[definition.owner],
                16,
                CATALOGUE_OWNER_COLOURS[definition.owner],
                (124.0, top + 18.0),
                anchor="midleft",
                bold=True,
            )
            self._text(
                definition.name,
                19,
                BODY_TEXT if selected else (218, 226, 242),
                (216.0, top + 18.0),
                anchor="midleft",
                bold=selected,
            )
            self._text(
                f"等级 {level} / {UPGRADE_MAX_LEVEL}",
                16,
                BODY_TEXT,
                (420.0, top + 18.0),
                anchor="midleft",
            )
            for pip_index in range(UPGRADE_MAX_LEVEL):
                pip_x = 512 + pip_index * 16
                if pip_index < level:
                    pygame.draw.circle(
                        self.surface,
                        ACCENT_GOLD,
                        (pip_x, top + 18),
                        5,
                    )
                else:
                    pygame.draw.circle(
                        self.surface,
                        PANEL_EDGE,
                        (pip_x, top + 18),
                        5,
                        width=1,
                    )
            self._text(
                definition.effect,
                15,
                MUTED_TEXT,
                (600.0, top + 18.0),
                anchor="midleft",
            )
            if level >= UPGRADE_MAX_LEVEL:
                price_text = "已满级"
                price_colour = MUTED_TEXT
            else:
                price = definition.prices[level]
                price_text = f"{price} 齿轮"
                price_colour = (
                    ACCENT_GOLD if price <= snapshot.scrap else (134, 148, 172)
                )
            self._text(
                price_text,
                17,
                price_colour,
                (1184.0, top + 18.0),
                anchor="midright",
                bold=level < UPGRADE_MAX_LEVEL,
            )

        pygame.draw.line(self.surface, PANEL_EDGE, (96, 528), (1184, 528))
        feedback = snapshot.catalogue_feedback
        if feedback is None:
            if snapshot.phase is Phase.PLAYING:
                prompt = "战斗中只能查看升级；清空这一波后，到整备期才能购买"
            else:
                prompt = "选择一项升级，按自己的购买键确认"
            self._text(
                prompt,
                18,
                MUTED_TEXT,
                (640.0, 550.0),
            )
        else:
            definition = UPGRADES_BY_KIND[snapshot.catalogue_highlight]
            message = _catalogue_failure_text(feedback.failure, definition.owner)
            self._text(
                f"{definition.name}：{message}",
                20,
                CATALOGUE_FEEDBACK_TEXT,
                (640.0, 550.0),
                bold=True,
            )

        if snapshot.phase is Phase.INTERMISSION:
            guard_ready = snapshot.guard.ready
            engineer_ready = snapshot.engineer.ready
            self._text(
                "守卫：已就绪" if guard_ready else "守卫：未就绪",
                19,
                READY_COLOUR if guard_ready else NOT_READY_COLOUR,
                (100.0, 582.0),
                anchor="midleft",
                bold=True,
            )
            self._text(
                "工程师：已就绪" if engineer_ready else "工程师：未就绪",
                19,
                READY_COLOUR if engineer_ready else NOT_READY_COLOUR,
                (1180.0, 582.0),
                anchor="midright",
                bold=True,
            )
        self._text(
            "W/S 或 ↑/↓ 移动高亮 · 空格 / Enter：两人都可购买 · E / Esc：关闭",
            17,
            BODY_TEXT,
            (640.0, 614.0),
        )
        self._text(
            "每次只能购买当前可买的一级；购买立刻生效，不退款、不出售",
            15,
            MUTED_TEXT,
            (640.0, 642.0),
        )

    def _draw_result_overlay(self, snapshot: GameSnapshot, *, victory: bool) -> None:
        width, height = WINDOW_SIZE
        veil = pygame.Surface((width, height), pygame.SRCALPHA)
        veil.fill((3, 7, 17, 188))
        self.surface.blit(veil, (0, 0))

        panel = pygame.Rect(360, 150, 560, 420)
        self._draw_panel(panel)
        if victory:
            self._text("黎明", 64, TITLE_GOLD, (640.0, 214.0), bold=True)
            self._text("守夜成功", 24, BODY_TEXT, (640.0, 276.0))
            summary = f"第 {snapshot.wave_count} 波已清空 · 齿轮 {snapshot.scrap}"
        else:
            self._text("守夜失败", 56, DEFEAT_COLOUR, (640.0, 214.0), bold=True)
            if snapshot.generator.health <= 0:
                reason = "发电机已被摧毁"
            elif snapshot.guard.downed and snapshot.engineer.downed:
                reason = "两名玩家同时倒地"
            elif snapshot.guard.downed:
                reason = "守卫倒地出局"
            elif snapshot.engineer.downed:
                reason = "工程师倒地出局"
            else:
                reason = "守夜失败"
            self._text(reason, 24, BODY_TEXT, (640.0, 276.0))
            summary = f"止步第 {snapshot.wave} 波 · 齿轮 {snapshot.scrap}"
        self._text(summary, 20, MUTED_TEXT, (640.0, 316.0))
        buttons = result_buttons()
        self._draw_button(
            button_rect(buttons, ButtonAction.RESULT_RETRY),
            "再来一局  Enter",
            action=ButtonAction.RESULT_RETRY,
            primary=True,
            font_size=22,
        )
        self._draw_button(
            button_rect(buttons, ButtonAction.RESULT_TITLE),
            "返回标题  Esc",
            action=ButtonAction.RESULT_TITLE,
            font_size=18,
        )
        self._text(
            "也可以直接点击画面按钮",
            15,
            MUTED_TEXT,
            (640.0, 524.0),
        )

    def _draw_pause_overlay(self) -> None:
        width, height = WINDOW_SIZE
        veil = pygame.Surface((width, height), pygame.SRCALPHA)
        veil.fill((3, 7, 17, 176))
        self.surface.blit(veil, (0, 0))

        panel = pygame.Rect(100, 68, 1080, 574)
        self._draw_panel(panel)
        self._text("已暂停", 46, TITLE_GOLD, (640.0, 104.0), bold=True)
        self._text(
            "规则模拟已冻结 · 点击按钮或使用键位继续",
            19,
            MUTED_TEXT,
            (640.0, 142.0),
        )
        buttons = pause_menu_buttons()
        labels = {
            ButtonAction.RESUME: ("继续游戏  P", True),
            ButtonAction.OPEN_SETTINGS: ("设置  O", False),
            ButtonAction.TOGGLE_MUTE: (
                "静音：开  M" if self._muted else "静音：关  M",
                False,
            ),
            ButtonAction.RETURN_TO_TITLE: ("返回标题", False),
            ButtonAction.EXIT_APP: ("退出游戏", False),
        }
        for button in buttons:
            label, primary = labels[button.action]
            self._draw_button(
                button.rect,
                label,
                action=button.action,
                primary=primary,
                font_size=18,
            )
        pygame.draw.line(self.surface, PANEL_EDGE, (142, 232), (1138, 232))
        self._draw_control_rows(
            PAUSE_CONTROLS[:8],
            start_y=260.0,
            row_height=31.0,
            key_right=250.0,
            text_left=274.0,
            key_size=15,
            action_size=16,
        )
        self._draw_control_rows(
            PAUSE_CONTROLS[8:],
            start_y=260.0,
            row_height=31.0,
            key_right=764.0,
            text_left=788.0,
            key_size=15,
            action_size=16,
        )
        pygame.draw.line(self.surface, PANEL_EDGE, (676, 238), (676, 492))
        self._text(
            "海克斯确认只接受 F 或「确认选择」按钮；空格与 Enter 不会确认。",
            16,
            BODY_TEXT,
            (640.0, 534.0),
        )
        self._text(
            "「返回标题」会先询问确认；「退出游戏」会关闭应用并再次询问。",
            15,
            MUTED_TEXT,
            (640.0, 564.0),
        )
        self._text(
            "静音只在本次运行内保持，不写入设置文件。",
            15,
            MUTED_TEXT,
            (640.0, 596.0),
        )

        hint = pygame.Surface((width, height), pygame.SRCALPHA)
        pygame.draw.rect(hint, PANEL_GLOW, panel, width=1, border_radius=18)
        self.surface.blit(hint, (0, 0))

    def _draw_choice_buttons(
        self,
        buttons: ButtonList,
        labels: tuple[str, ...],
        highlight: int,
    ) -> None:
        for index, (button, label) in enumerate(zip(buttons, labels)):
            self._draw_button(
                button.rect,
                label,
                action=button.action,
                selected=index == highlight,
                font_size=20,
            )

    def _draw_exit_confirm_overlay(self, snapshot: GameSnapshot) -> None:
        width, height = WINDOW_SIZE
        veil = pygame.Surface((width, height), pygame.SRCALPHA)
        veil.fill((3, 7, 17, 150))
        self.surface.blit(veil, (0, 0))
        panel = pygame.Rect(400, 230, 480, 260)
        self._draw_panel(panel)
        self._text("退出游戏", 34, ACCENT_GOLD, (640.0, 272.0), bold=True)
        self._text("确定要退出当前这一局吗？", 20, BODY_TEXT, (640.0, 318.0))
        self._text(
            "当前进度不会自动保存，将返回标题。",
            17,
            MUTED_TEXT,
            (640.0, 350.0),
        )
        self._draw_choice_buttons(
            exit_confirm_buttons(),
            ("取消", "确认退出"),
            snapshot.exit_confirm_highlight,
        )
        self._text(
            "W/S 或 ↑/↓ 选择 · Enter 确认 · Esc 取消 · 也可点击",
            14,
            MUTED_TEXT,
            (640.0, 470.0),
        )

    def _draw_quit_confirm_overlay(self, view: QuitConfirmView) -> None:
        width, height = WINDOW_SIZE
        veil = pygame.Surface((width, height), pygame.SRCALPHA)
        veil.fill((3, 7, 17, 170))
        self.surface.blit(veil, (0, 0))
        panel = pygame.Rect(400, 230, 480, 260)
        self._draw_panel(panel)
        self._text("退出游戏", 34, ACCENT_GOLD, (640.0, 272.0), bold=True)
        self._text("确定要退出游戏吗？", 20, BODY_TEXT, (640.0, 318.0))
        self._text(
            "当前这一局尚未结束，未存档的进度不会保留。",
            17,
            MUTED_TEXT,
            (640.0, 350.0),
        )
        self._draw_choice_buttons(
            quit_app_buttons(),
            ("取消", "确认退出"),
            view.highlight,
        )
        self._text(
            "W/S 或 ↑/↓ 选择 · Enter 确认 · Esc 取消 · 也可点击",
            14,
            MUTED_TEXT,
            (640.0, 470.0),
        )

    def _draw_hex_choice_overlay(self, snapshot: GameSnapshot) -> None:
        choice = snapshot.hex_choice
        if choice is None:
            return
        width, height = WINDOW_SIZE
        veil = pygame.Surface((width, height), pygame.SRCALPHA)
        veil.fill((3, 7, 17, 205))
        self.surface.blit(veil, (0, 0))

        panel = pygame.Rect(80, 64, 1120, 592)
        self._draw_panel(panel)
        self._text(
            "海克斯强化",
            40,
            ACCENT_GOLD,
            (640.0, 102.0),
            bold=True,
        )
        luck = snapshot.hex_level(HexKind.LUCK)
        self._text(
            f"已击杀 {snapshot.kills} 只怪物 · 幸运 Lv.{luck} · "
            "幸运越高，刷出的海克斯等级越高",
            17,
            MUTED_TEXT,
            (640.0, 140.0),
        )

        offers = choice.offers
        count = len(offers)
        buttons = hex_choice_buttons(choice)
        card_buttons = buttons[:-2]
        highlight = choice.highlight % count if count else 0
        for index, (offer, card_rect) in enumerate(
            zip(offers, hex_card_rects(count))
        ):
            definition = HEXES_BY_KIND[offer.kind]
            rect = pygame.Rect(card_rect)
            selected = index == highlight
            hovered = card_buttons[index].action is self._hovered
            colour = HEX_COLOURS.get(offer.kind, ACCENT_BLUE)
            fill = (
                HEX_CARD_HIGHLIGHT_FILL if selected else HEX_CARD_FILL
            )
            if hovered and not selected:
                fill = (25, 43, 73)
            pygame.draw.rect(self.surface, fill, rect, border_radius=16)
            pygame.draw.rect(
                self.surface,
                colour if (selected or hovered) else PANEL_EDGE,
                rect,
                width=4 if selected else (3 if hovered else 2),
                border_radius=16,
            )
            if selected:
                glow = pygame.Surface(rect.size, pygame.SRCALPHA)
                pygame.draw.rect(
                    glow,
                    (*colour, 28),
                    glow.get_rect(),
                    border_radius=16,
                )
                self.surface.blit(glow, rect.topleft)
                pygame.draw.rect(
                    self.surface,
                    colour,
                    rect,
                    width=4,
                    border_radius=16,
                )
            self._text(
                definition.name,
                30,
                colour if selected else BODY_TEXT,
                (rect.centerx, rect.top + 48),
                bold=True,
            )
            self._text(
                f"等级 {offer.level} / {HEX_MAX_LEVEL}",
                21,
                ACCENT_GOLD,
                (rect.centerx, rect.top + 96),
                bold=True,
            )
            current = snapshot.hex_level(offer.kind)
            current_text = (
                f"当前等级 {current}" if current > 0 else "尚未拥有"
            )
            self._text(
                current_text,
                16,
                MUTED_TEXT,
                (rect.centerx, rect.top + 126),
            )
            lines = definition.tiers[offer.level - 1].split("\n")
            y = rect.top + 172
            for line in lines:
                self._text(line, 19, BODY_TEXT, (rect.centerx, y))
                y += 30
            self._text(
                "已选中 · 请确认" if selected else "点击选择",
                14,
                colour if selected else MUTED_TEXT,
                (rect.centerx, rect.bottom - 20),
                bold=selected,
            )

        self._draw_button(
            button_rect(buttons, ButtonAction.HEX_SKIP),
            "跳过  Esc",
            action=ButtonAction.HEX_SKIP,
            font_size=18,
        )
        self._draw_button(
            button_rect(buttons, ButtonAction.HEX_CONFIRM),
            "确认选择  F",
            action=ButtonAction.HEX_CONFIRM,
            primary=True,
            font_size=23,
        )
        self._text(
            "W/S 或 ↑/↓ 切换 · 点击卡片选择 · 点击「确认选择」或按 F 生效",
            17,
            BODY_TEXT,
            (640.0, 574.0),
        )
        self._text(
            "空格和 Enter 不会确认海克斯，避免战斗中误触直接选择",
            16,
            WARNING_COLOUR,
            (640.0, 600.0),
            bold=True,
        )
        self._text(
            "模拟已暂停 · 全队共享 · 等级上限 3 · 幸运越高越容易刷出高等级",
            14,
            MUTED_TEXT,
            (640.0, 628.0),
        )

    def _draw_settings_overlay(self, view: SettingsView) -> None:
        width, height = WINDOW_SIZE
        veil = pygame.Surface((width, height), pygame.SRCALPHA)
        veil.fill((3, 7, 17, 180))
        self.surface.blit(veil, (0, 0))

        panel = pygame.Rect(400, 210, 480, 300)
        self._draw_panel(panel)
        self._text("设置", 34, ACCENT_GOLD, (640.0, 250.0), bold=True)

        rows = (
            ("全屏显示", "开" if view.fullscreen else "关"),
            ("Esc 暂停", "开" if view.esc_pauses else "关"),
            ("返回", ""),
        )
        buttons = settings_buttons()
        for index, ((label, value), button) in enumerate(zip(rows, buttons)):
            y = SETTINGS_ROW_TOP + index * SETTINGS_ROW_SPACING
            row = pygame.Rect(button.rect)
            selected = index == view.index
            hovered = button.action is self._hovered
            if selected or hovered:
                row_fill = (
                    CATALOGUE_ROW_HIGHLIGHT_FILL
                    if selected
                    else BUTTON_HOVER_FILL
                )
                pygame.draw.rect(
                    self.surface,
                    row_fill,
                    row,
                    border_radius=8,
                )
                pygame.draw.rect(
                    self.surface,
                    CATALOGUE_ROW_HIGHLIGHT_EDGE if selected else ACCENT_BLUE,
                    row,
                    width=2 if selected else 1,
                    border_radius=8,
                )
            self._text(
                label,
                20,
                BODY_TEXT,
                (SETTINGS_ROW_LEFT + 24.0, y),
                anchor="midleft",
                bold=selected or hovered,
            )
            if value:
                self._text(
                    value,
                    20,
                    ACCENT_GOLD,
                    (SETTINGS_ROW_LEFT + 392.0, y),
                    anchor="midright",
                    bold=True,
                )

        self._text(
            "W/S 或 ↑/↓ 选择 · 空格 / Enter 或点击切换 · Esc / O 返回",
            14,
            MUTED_TEXT,
            (640.0, 478.0),
        )

    def _draw_notice(self, text: str) -> None:
        image = self._font(18, True).render(text, True, BODY_TEXT)
        rect = image.get_rect(center=(WINDOW_SIZE[0] // 2, 684))
        panel = rect.inflate(32, 16)
        banner = pygame.Surface(panel.size, pygame.SRCALPHA)
        pygame.draw.rect(
            banner, (8, 15, 30, 232), banner.get_rect(), border_radius=10
        )
        self.surface.blit(banner, panel.topleft)
        pygame.draw.rect(self.surface, PANEL_EDGE, panel, width=1, border_radius=10)
        self.surface.blit(image, rect)
