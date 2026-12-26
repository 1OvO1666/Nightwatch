from collections import defaultdict

import pygame

from nightwatch.core import Vec2
from nightwatch.keyboard import KeyboardInput


def held(*keys: int) -> dict[int, bool]:
    state: dict[int, bool] = defaultdict(bool)
    for key in keys:
        state[key] = True
    return state


def press(keyboard: KeyboardInput, *keys: int) -> None:
    for key in keys:
        keyboard.handle_event(pygame.event.Event(pygame.KEYDOWN, key=key))


def release(keyboard: KeyboardInput, *keys: int) -> None:
    for key in keys:
        keyboard.handle_event(pygame.event.Event(pygame.KEYUP, key=key))


def test_wasd_moves_the_guard_and_arrow_keys_move_the_engineer() -> None:
    keyboard = KeyboardInput()
    frame = keyboard.consume_frame(held(pygame.K_w, pygame.K_a, pygame.K_RIGHT, pygame.K_DOWN))

    assert frame.guard.move == Vec2(-1.0, -1.0)
    assert frame.engineer.move == Vec2(1.0, 1.0)

    keyboard = KeyboardInput()
    frame = keyboard.consume_frame(held(pygame.K_d, pygame.K_s))
    assert frame.guard.move == Vec2(1.0, 1.0)
    assert frame.engineer.move == Vec2(0.0, 0.0)

    keyboard = KeyboardInput()
    frame = keyboard.consume_frame(held(pygame.K_LEFT, pygame.K_UP))
    assert frame.guard.move == Vec2(0.0, 0.0)
    assert frame.engineer.move == Vec2(-1.0, -1.0)


def test_keys_map_to_semantic_commands_held_state_and_single_step_edges() -> None:
    keyboard = KeyboardInput()
    press(keyboard, pygame.K_RETURN, pygame.K_SPACE, pygame.K_e, pygame.K_r)

    frame = keyboard.consume_frame(
        held(pygame.K_RETURN, pygame.K_SPACE, pygame.K_e, pygame.K_LSHIFT)
    )

    assert frame.confirm_pressed is True
    assert frame.guard.attack_held is True
    assert frame.guard.attack_pressed is True
    assert frame.guard.shield_held is True
    assert frame.guard.interact_held is True
    assert frame.guard.interact_pressed is True
    assert frame.engineer.attack_held is True
    assert frame.engineer.attack_pressed is True
    assert frame.engineer.interact_held is True
    assert frame.engineer.interact_pressed is True
    assert frame.engineer.place_turret_pressed is True

    following = keyboard.consume_frame(held(pygame.K_RETURN, pygame.K_SPACE, pygame.K_e))
    assert following.confirm_pressed is False
    assert following.guard.attack_pressed is False
    assert following.engineer.attack_pressed is False
    assert following.engineer.place_turret_pressed is False
    assert following.guard.interact_pressed is False
    assert following.engineer.interact_pressed is False
    assert following.guard.attack_held is True
    assert following.engineer.attack_held is True

    release(keyboard, pygame.K_e)
    released = keyboard.consume_frame(held())
    assert released.guard.interact_released is True
    assert released.engineer.interact_released is True
    assert released.guard.interact_held is False
    assert released.engineer.interact_held is False

    next_frame = keyboard.consume_frame(held())
    assert next_frame.guard.interact_released is False
    assert next_frame.engineer.interact_released is False


def test_global_and_menu_edges_and_extra_steps_do_not_repeat_edges() -> None:
    keyboard = KeyboardInput()
    press(keyboard, pygame.K_ESCAPE, pygame.K_p, pygame.K_w, pygame.K_s, pygame.K_UP)

    frame = keyboard.consume_frame(held())
    assert frame.cancel_pressed is True
    assert frame.pause_pressed is True
    assert frame.menu_previous_pressed is True
    assert frame.menu_next_pressed is True

    press(keyboard, pygame.K_RETURN)
    extra_step = keyboard.held_frame(held(pygame.K_RETURN))
    assert extra_step.confirm_pressed is False
    assert extra_step.engineer.attack_pressed is False
    assert extra_step.engineer.attack_held is True

    consumed = keyboard.consume_frame(held(pygame.K_RETURN))
    assert consumed.confirm_pressed is True
    assert consumed.engineer.attack_pressed is True

    cleared = keyboard.consume_frame(held(pygame.K_RETURN))
    assert cleared.confirm_pressed is False
    assert cleared.engineer.attack_pressed is False


def test_w_s_and_both_arrow_keys_drive_the_shared_catalogue_highlight() -> None:
    for key, expected_field in (
        (pygame.K_w, "menu_previous_pressed"),
        (pygame.K_UP, "menu_previous_pressed"),
        (pygame.K_s, "menu_next_pressed"),
        (pygame.K_DOWN, "menu_next_pressed"),
    ):
        keyboard = KeyboardInput()
        press(keyboard, key)
        frame = keyboard.consume_frame(held())
        assert getattr(frame, expected_field) is True
        other_field = (
            "menu_next_pressed"
            if expected_field == "menu_previous_pressed"
            else "menu_previous_pressed"
        )
        assert getattr(frame, other_field) is False


def test_m_maps_to_a_single_step_mute_edge() -> None:
    keyboard = KeyboardInput()
    press(keyboard, pygame.K_m)

    frame = keyboard.consume_frame(held())
    assert frame.mute_pressed is True

    following = keyboard.consume_frame(held())
    assert following.mute_pressed is False


def test_f_is_the_only_dedicated_hex_confirm_key() -> None:
    keyboard = KeyboardInput()
    press(
        keyboard,
        pygame.K_SPACE,
        pygame.K_RETURN,
        pygame.K_KP_ENTER,
        pygame.K_f,
    )
    frame = keyboard.consume_frame(held(pygame.K_SPACE, pygame.K_RETURN))

    assert frame.hex_confirm_pressed is True
    assert frame.confirm_pressed is True
    assert frame.engineer.attack_pressed is True
    assert frame.guard.attack_pressed is True

    following = keyboard.consume_frame(held())
    assert following.hex_confirm_pressed is False

    for key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER):
        combat_only = KeyboardInput()
        press(combat_only, key)
        assert combat_only.consume_frame(held()).hex_confirm_pressed is False


def test_escape_is_also_a_pause_edge_only_when_the_setting_is_on() -> None:
    keyboard = KeyboardInput()
    press(keyboard, pygame.K_ESCAPE)
    frame = keyboard.consume_frame(held())
    assert frame.cancel_pressed is True
    assert frame.pause_pressed is True

    keyboard = KeyboardInput(esc_pauses=False)
    press(keyboard, pygame.K_ESCAPE)
    frame = keyboard.consume_frame(held())
    assert frame.cancel_pressed is True
    assert frame.pause_pressed is False


def test_number_keys_select_weapons_and_q_u_map_to_ultimate_edges() -> None:
    for key, expected in (
        (pygame.K_1, 0),
        (pygame.K_2, 1),
        (pygame.K_3, 2),
    ):
        keyboard = KeyboardInput()
        press(keyboard, key)
        frame = keyboard.consume_frame(held())
        assert frame.guard.weapon_select == expected
        assert frame.engineer.weapon_select is None

    for key, expected in (
        (pygame.K_7, 0),
        (pygame.K_8, 1),
        (pygame.K_9, 2),
    ):
        keyboard = KeyboardInput()
        press(keyboard, key)
        frame = keyboard.consume_frame(held())
        assert frame.engineer.weapon_select == expected
        assert frame.guard.weapon_select is None

    keyboard = KeyboardInput()
    press(keyboard, pygame.K_q, pygame.K_u)
    frame = keyboard.consume_frame(held())
    assert frame.guard.ultimate_pressed is True
    assert frame.engineer.ultimate_pressed is True

    following = keyboard.consume_frame(held())
    assert following.guard.ultimate_pressed is False
    assert following.engineer.ultimate_pressed is False
