"""Shared clickable-button layout for the Pygame presentation layer.

The rules core never imports this module.  Both the renderer and the pointer
adapter use these rectangles, so what is drawn is exactly what can be clicked.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from .core import GameSnapshot, HexChoiceSnapshot, Phase


class ButtonAction(str, Enum):
    """One semantic action a visible button can perform."""

    START_GAME = "start_game"
    OPEN_SETTINGS = "open_settings"
    TOGGLE_MUTE = "toggle_mute"
    EXIT_APP = "exit_app"
    PAUSE = "pause"
    RESUME = "resume"
    RETURN_TO_TITLE = "return_to_title"
    EXIT_CONFIRM_CANCEL = "exit_confirm_cancel"
    EXIT_CONFIRM_ACCEPT = "exit_confirm_accept"
    QUIT_APP_CANCEL = "quit_app_cancel"
    QUIT_APP_ACCEPT = "quit_app_accept"
    HEX_CARD_0 = "hex_card_0"
    HEX_CARD_1 = "hex_card_1"
    HEX_CARD_2 = "hex_card_2"
    HEX_CONFIRM = "hex_confirm"
    HEX_SKIP = "hex_skip"
    RESULT_RETRY = "result_retry"
    RESULT_TITLE = "result_title"
    SETTINGS_FULLSCREEN = "settings_fullscreen"
    SETTINGS_ESC_PAUSE = "settings_esc_pause"
    SETTINGS_BACK = "settings_back"


# An axis-aligned rectangle in the logical 1280x720 presentation surface.
ButtonRect = tuple[int, int, int, int]


@dataclass(frozen=True, slots=True)
class Button:
    """A semantic action and the logical rectangle that triggers it."""

    action: ButtonAction
    rect: ButtonRect

    def contains(self, position: tuple[float, float]) -> bool:
        x, y, width, height = self.rect
        px, py = position
        return x <= px < x + width and y <= py < y + height


ButtonList = tuple[Button, ...]

# Title / start screen.
TITLE_START_RECT: ButtonRect = (420, 196, 440, 78)
TITLE_SETTINGS_RECT: ButtonRect = (289, 314, 210, 48)
TITLE_MUTE_RECT: ButtonRect = (519, 314, 242, 48)
TITLE_EXIT_RECT: ButtonRect = (781, 314, 210, 48)

# In-run pause button, outside every gameplay overlay panel.
PAUSE_HUD_RECT: ButtonRect = (1128, 674, 132, 34)

# Pause menu.
PAUSE_MENU_TOP = 164
PAUSE_MENU_BUTTON_WIDTH = 184
PAUSE_MENU_BUTTON_HEIGHT = 48
PAUSE_MENU_GAP = 14
PAUSE_MENU_LEFT = 152
PAUSE_MENU_ACTIONS = (
    ButtonAction.RESUME,
    ButtonAction.OPEN_SETTINGS,
    ButtonAction.TOGGLE_MUTE,
    ButtonAction.RETURN_TO_TITLE,
    ButtonAction.EXIT_APP,
)

# In-game "return to title" and window-close confirmations.
CHOICE_BUTTON_TOP = 394
CHOICE_BUTTON_WIDTH = 170
CHOICE_BUTTON_HEIGHT = 50
CHOICE_BUTTON_GAP = 30
CHOICE_BUTTON_LEFT = 455
EXIT_CONFIRM_CANCEL_RECT: ButtonRect = (
    CHOICE_BUTTON_LEFT,
    CHOICE_BUTTON_TOP,
    CHOICE_BUTTON_WIDTH,
    CHOICE_BUTTON_HEIGHT,
)
EXIT_CONFIRM_ACCEPT_RECT: ButtonRect = (
    CHOICE_BUTTON_LEFT + CHOICE_BUTTON_WIDTH + CHOICE_BUTTON_GAP,
    CHOICE_BUTTON_TOP,
    CHOICE_BUTTON_WIDTH,
    CHOICE_BUTTON_HEIGHT,
)
QUIT_APP_CANCEL_RECT = EXIT_CONFIRM_CANCEL_RECT
QUIT_APP_ACCEPT_RECT = EXIT_CONFIRM_ACCEPT_RECT

# Hex choice overlay.
HEX_CARD_TOP = 164
HEX_CARD_HEIGHT = 304
HEX_CARD_WIDTH = 320
HEX_CARD_GAP = 30
HEX_CONFIRM_RECT: ButtonRect = (579, 496, 300, 50)
HEX_SKIP_RECT: ButtonRect = (401, 496, 160, 50)

# Victory / defeat result overlay.
RESULT_RETRY_RECT: ButtonRect = (490, 374, 300, 56)
RESULT_TITLE_RECT: ButtonRect = (520, 446, 240, 46)

# Settings rows.
SETTINGS_ROW_LEFT = 432
SETTINGS_ROW_WIDTH = 416
SETTINGS_ROW_HEIGHT = 36
SETTINGS_ROW_TOP = 316
SETTINGS_ROW_SPACING = 44

HEX_CARD_ACTIONS = (
    ButtonAction.HEX_CARD_0,
    ButtonAction.HEX_CARD_1,
    ButtonAction.HEX_CARD_2,
)
SETTINGS_ROW_ACTIONS = (
    ButtonAction.SETTINGS_FULLSCREEN,
    ButtonAction.SETTINGS_ESC_PAUSE,
    ButtonAction.SETTINGS_BACK,
)


def _button(action: ButtonAction, rect: ButtonRect) -> Button:
    return Button(action=action, rect=rect)


def title_buttons() -> ButtonList:
    return (
        _button(ButtonAction.START_GAME, TITLE_START_RECT),
        _button(ButtonAction.OPEN_SETTINGS, TITLE_SETTINGS_RECT),
        _button(ButtonAction.TOGGLE_MUTE, TITLE_MUTE_RECT),
        _button(ButtonAction.EXIT_APP, TITLE_EXIT_RECT),
    )


def pause_menu_buttons() -> ButtonList:
    return tuple(
        _button(
            action,
            (
                PAUSE_MENU_LEFT
                + index * (PAUSE_MENU_BUTTON_WIDTH + PAUSE_MENU_GAP),
                PAUSE_MENU_TOP,
                PAUSE_MENU_BUTTON_WIDTH,
                PAUSE_MENU_BUTTON_HEIGHT,
            ),
        )
        for index, action in enumerate(PAUSE_MENU_ACTIONS)
    )


def pause_button() -> Button:
    return _button(ButtonAction.PAUSE, PAUSE_HUD_RECT)


def exit_confirm_buttons() -> ButtonList:
    return (
        _button(ButtonAction.EXIT_CONFIRM_CANCEL, EXIT_CONFIRM_CANCEL_RECT),
        _button(ButtonAction.EXIT_CONFIRM_ACCEPT, EXIT_CONFIRM_ACCEPT_RECT),
    )


def quit_app_buttons() -> ButtonList:
    return (
        _button(ButtonAction.QUIT_APP_CANCEL, QUIT_APP_CANCEL_RECT),
        _button(ButtonAction.QUIT_APP_ACCEPT, QUIT_APP_ACCEPT_RECT),
    )


def hex_card_rects(count: int) -> tuple[ButtonRect, ...]:
    if count <= 0:
        return ()
    total = count * HEX_CARD_WIDTH + (count - 1) * HEX_CARD_GAP
    left = (1280 - total) / 2.0
    return tuple(
        (
            round(left + index * (HEX_CARD_WIDTH + HEX_CARD_GAP)),
            HEX_CARD_TOP,
            HEX_CARD_WIDTH,
            HEX_CARD_HEIGHT,
        )
        for index in range(count)
    )


def hex_choice_buttons(choice: HexChoiceSnapshot) -> ButtonList:
    cards = tuple(
        _button(HEX_CARD_ACTIONS[index], rect)
        for index, rect in enumerate(hex_card_rects(len(choice.offers)))
        if index < len(HEX_CARD_ACTIONS)
    )
    return (
        *cards,
        _button(ButtonAction.HEX_SKIP, HEX_SKIP_RECT),
        _button(ButtonAction.HEX_CONFIRM, HEX_CONFIRM_RECT),
    )


def result_buttons() -> ButtonList:
    return (
        _button(ButtonAction.RESULT_RETRY, RESULT_RETRY_RECT),
        _button(ButtonAction.RESULT_TITLE, RESULT_TITLE_RECT),
    )


def settings_buttons() -> ButtonList:
    return tuple(
        _button(
            action,
            (
                SETTINGS_ROW_LEFT,
                SETTINGS_ROW_TOP + index * SETTINGS_ROW_SPACING - 18,
                SETTINGS_ROW_WIDTH,
                SETTINGS_ROW_HEIGHT,
            ),
        )
        for index, action in enumerate(SETTINGS_ROW_ACTIONS)
    )


def active_buttons(
    snapshot: GameSnapshot,
    *,
    settings_open: bool = False,
    quit_confirm_open: bool = False,
) -> ButtonList:
    """Return only the buttons reachable on the topmost visible screen."""
    if quit_confirm_open:
        return quit_app_buttons()
    if settings_open:
        return settings_buttons()

    phase = snapshot.phase
    if phase is Phase.TITLE:
        return title_buttons()
    if (
        snapshot.hex_choice is not None
        and phase in (Phase.PLAYING, Phase.INTERMISSION)
    ):
        return hex_choice_buttons(snapshot.hex_choice)
    if phase is Phase.PAUSED:
        if snapshot.exit_confirm_open:
            return exit_confirm_buttons()
        return pause_menu_buttons()
    if phase in (Phase.PLAYING, Phase.INTERMISSION):
        return (pause_button(),)
    if phase in (Phase.VICTORY, Phase.DEFEAT):
        return result_buttons()
    return ()


def button_at(
    buttons: tuple[Button, ...], position: tuple[float, float]
) -> Button | None:
    """Return the first button containing a logical-screen position."""
    for button in buttons:
        if button.contains(position):
            return button
    return None


def button_rect(
    buttons: tuple[Button, ...], action: ButtonAction
) -> ButtonRect:
    """Return one action's rectangle from an already-computed screen layout."""
    for button in buttons:
        if button.action is action:
            return button.rect
    raise KeyError(action)


def hex_card_index(action: ButtonAction) -> int | None:
    try:
        return HEX_CARD_ACTIONS.index(action)
    except ValueError:
        return None
