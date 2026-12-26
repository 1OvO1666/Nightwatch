from dataclasses import replace

import pygame

from nightwatch.core import (
    GameSession,
    HexChoiceSnapshot,
    HexKind,
    HexOfferSnapshot,
    InputFrame,
    Phase,
    PlayerInput,
    combine_input_frames,
)
from nightwatch.mouse import PointerInput
from nightwatch.ui import (
    HEX_CONFIRM_RECT,
    PAUSE_HUD_RECT,
    TITLE_START_RECT,
    ButtonAction,
    active_buttons,
    button_at,
    button_rect,
    hex_card_rects,
)


def centre(rect: tuple[int, int, int, int]) -> tuple[int, int]:
    x, y, width, height = rect
    return (x + width // 2, y + height // 2)


def move(
    pointer: PointerInput,
    buttons,
    position: tuple[int, int],
) -> ButtonAction | None:
    return pointer.handle_event(
        pygame.event.Event(pygame.MOUSEMOTION, pos=position),
        buttons,
    )


def click(
    pointer: PointerInput,
    buttons,
    position: tuple[int, int],
    *,
    button: int = 1,
) -> ButtonAction | None:
    return pointer.handle_event(
        pygame.event.Event(
            pygame.MOUSEBUTTONDOWN,
            pos=position,
            button=button,
        ),
        buttons,
    )


def test_title_buttons_hover_and_start_with_a_single_left_click() -> None:
    pointer = PointerInput()
    buttons = active_buttons(GameSession().snapshot)
    centre_point = centre(TITLE_START_RECT)

    assert move(pointer, buttons, centre_point) is None
    assert pointer.hovered_action is ButtonAction.START_GAME

    assert click(pointer, buttons, centre_point) is ButtonAction.START_GAME
    frame = pointer.consume_frame()
    assert frame.confirm_pressed is True
    assert frame.pause_pressed is False
    assert pointer.consume_frame() == InputFrame()

    # Right clicks and empty space do not trigger anything.
    assert click(pointer, buttons, centre_point, button=3) is None
    assert click(pointer, buttons, (4, 4)) is None
    pointer.consume_frame()
    assert move(pointer, buttons, (4, 4)) is None
    assert pointer.hovered_action is None


def test_pause_menu_buttons_round_trip_through_resume_and_exit_confirmation() -> None:
    session = GameSession()
    session.step(InputFrame(confirm_pressed=True))

    pointer = PointerInput()
    buttons = active_buttons(session.snapshot)
    assert [button.action for button in buttons] == [ButtonAction.PAUSE]
    assert button_at(buttons, centre(PAUSE_HUD_RECT)) is buttons[0]

    assert click(pointer, buttons, centre(PAUSE_HUD_RECT)) is ButtonAction.PAUSE
    paused = session.step(pointer.consume_frame()).snapshot
    assert paused.phase is Phase.PAUSED

    buttons = active_buttons(paused)
    assert {button.action for button in buttons} == {
        ButtonAction.RESUME,
        ButtonAction.OPEN_SETTINGS,
        ButtonAction.TOGGLE_MUTE,
        ButtonAction.RETURN_TO_TITLE,
        ButtonAction.EXIT_APP,
    }
    resume = button_rect(buttons, ButtonAction.RESUME)
    assert pointer.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=centre(resume), button=1),
        buttons,
    ) is ButtonAction.RESUME
    frame = pointer.consume_frame()
    assert frame.pause_pressed is True
    assert frame.cancel_pressed is False
    resumed = session.step(frame).snapshot
    assert resumed.phase is Phase.PLAYING

    paused = session.step(InputFrame(pause_pressed=True)).snapshot
    buttons = active_buttons(paused)
    return_to_title = button_rect(buttons, ButtonAction.RETURN_TO_TITLE)
    click(pointer, buttons, centre(return_to_title))
    opened = session.step(pointer.consume_frame()).snapshot
    assert opened.phase is Phase.PAUSED
    assert opened.exit_confirm_open is True

    buttons = active_buttons(opened)
    assert {button.action for button in buttons} == {
        ButtonAction.EXIT_CONFIRM_CANCEL,
        ButtonAction.EXIT_CONFIRM_ACCEPT,
    }
    accepted = button_rect(buttons, ButtonAction.EXIT_CONFIRM_ACCEPT)
    click(pointer, buttons, centre(accepted))
    frame = pointer.consume_frame()
    assert frame.exit_confirm_choice == 1
    assert session.step(frame).snapshot.phase is Phase.TITLE


def test_cancel_and_confirm_exit_buttons_choose_directly_regardless_of_highlight() -> None:
    session = GameSession()
    session.step(InputFrame(confirm_pressed=True))
    session.step(InputFrame(pause_pressed=True))
    session.step(InputFrame(cancel_pressed=True))
    snapshot = session.snapshot
    assert snapshot.exit_confirm_highlight == 0

    pointer = PointerInput()
    buttons = active_buttons(snapshot)
    accept = button_rect(buttons, ButtonAction.EXIT_CONFIRM_ACCEPT)
    click(pointer, buttons, centre(accept))
    frame = pointer.consume_frame()
    assert frame.exit_confirm_choice == 1
    assert session.step(frame).snapshot.phase is Phase.TITLE

    session.step(InputFrame(confirm_pressed=True))
    session.step(InputFrame(pause_pressed=True))
    session.step(InputFrame(cancel_pressed=True))
    buttons = active_buttons(session.snapshot)
    cancel = button_rect(buttons, ButtonAction.EXIT_CONFIRM_CANCEL)
    click(pointer, buttons, centre(cancel))
    frame = pointer.consume_frame()
    assert frame.exit_confirm_choice == 0
    cancelled = session.step(frame).snapshot
    assert cancelled.phase is Phase.PAUSED
    assert cancelled.exit_confirm_open is False


def test_hex_cards_only_select_and_the_confirm_button_commits_the_choice() -> None:
    session = GameSession()
    session.step(InputFrame(confirm_pressed=True))
    snapshot = replace(
        session.snapshot,
        hex_choice=HexChoiceSnapshot(
            offers=(
                HexOfferSnapshot(HexKind.POWER, 1),
                HexOfferSnapshot(HexKind.HASTE, 2),
                HexOfferSnapshot(HexKind.LUCK, 3),
            ),
            highlight=0,
        ),
    )
    session = GameSession.restore(snapshot)
    buttons = active_buttons(snapshot)
    actions = {button.action for button in buttons}
    assert ButtonAction.PAUSE not in actions
    assert actions == {
        ButtonAction.HEX_CARD_0,
        ButtonAction.HEX_CARD_1,
        ButtonAction.HEX_CARD_2,
        ButtonAction.HEX_SKIP,
        ButtonAction.HEX_CONFIRM,
    }

    pointer = PointerInput()
    cards = hex_card_rects(3)
    click(pointer, buttons, centre(cards[2]))
    frame = pointer.consume_frame()
    assert frame.hex_select == 2
    assert frame.hex_confirm_pressed is False
    selected = session.step(frame).snapshot
    assert selected.hex_choice is not None
    assert selected.hex_choice.highlight == 2
    assert selected.hex_level(HexKind.LUCK) == 0

    click(pointer, buttons, centre(HEX_CONFIRM_RECT))
    frame = pointer.consume_frame()
    assert frame.hex_confirm_pressed is True
    assert frame.confirm_pressed is False
    assert frame.cancel_pressed is False
    chosen = session.step(frame).snapshot
    assert chosen.hex_choice is None
    assert chosen.hex_level(HexKind.LUCK) == 3


def test_pointer_edges_merge_with_keyboard_edges_without_touching_player_input() -> None:
    base = InputFrame(
        confirm_pressed=True,
        guard=PlayerInput(attack_pressed=True),
        hex_select=0,
    )
    overlay = InputFrame(
        pause_pressed=True,
        hex_confirm_pressed=True,
        hex_select=2,
        exit_confirm_choice=1,
    )
    merged = combine_input_frames(base, overlay)
    assert merged.confirm_pressed is True
    assert merged.pause_pressed is True
    assert merged.hex_confirm_pressed is True
    assert merged.hex_select == 2
    assert merged.exit_confirm_choice == 1
    assert merged.guard == base.guard


def test_pause_button_stays_available_while_the_upgrade_catalogue_is_open() -> None:
    session = GameSession()
    session.step(InputFrame(confirm_pressed=True))
    catalogue = replace(session.snapshot, catalogue_open=True)

    assert [button.action for button in active_buttons(catalogue)] == [
        ButtonAction.PAUSE
    ]

    # The pause modal replaces the catalogue button until play resumes.
    paused = replace(catalogue, phase=Phase.PAUSED, paused_from=Phase.PLAYING)
    assert ButtonAction.PAUSE not in {
        button.action for button in active_buttons(paused)
    }
    assert ButtonAction.RESUME in {
        button.action for button in active_buttons(paused)
    }
