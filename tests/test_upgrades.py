"""Session-level tests for the intermission catalogue and upgrades."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import math

import pytest

from nightwatch.core import (
    CatalogueClosed,
    CatalogueFailure,
    CatalogueOpened,
    GameSession,
    GuardSlashed,
    InputFrame,
    Phase,
    PlacementFailure,
    PlayerInput,
    PlayerReadyToggled,
    RepairStarted,
    RepairStopped,
    RepairTargetKind,
    Role,
    UPGRADES,
    UpgradeKind,
    UpgradeOwner,
    UpgradePurchaseRejected,
    UpgradePurchased,
    Vec2,
)
from nightwatch.core.data import (
    GENERATOR_POSITION,
    UPGRADE_KINDS,
    UPGRADE_MAX_LEVEL,
    WAVE_BLOATER_COUNTS,
    WAVE_CHARGER_COUNTS,
    WAVE_CRAWLER_COUNTS,
    SCRAP_PER_BLOATER,
    SCRAP_PER_CHARGER,
    SCRAP_PER_CRAWLER,
)
from helpers import (
    fight_at_generator_until,
    guard_fight_input,
    move_engineer_to,
    move_guard_to,
    play_wave_with_chargers_until,
    position_guard_at_generator,
    start_session,
)


GENERATOR_APPROACH = Vec2(640.0, 440.0)


def clear_wave_one(session) -> None:
    position_guard_at_generator(session)
    fight_at_generator_until(
        session, lambda snapshot: snapshot.phase is Phase.INTERMISSION
    )


def damage_generator_and_clear_wave_one(session, target_health: int) -> None:
    for _ in range(4000):
        result = session.step()
        if result.snapshot.generator.health <= target_health:
            break
    else:
        raise AssertionError("the generator was not damaged enough")
    for _ in range(20000):
        snapshot = session.snapshot
        result = session.step(
            InputFrame(guard=guard_fight_input(snapshot))
        )
        if result.snapshot.phase is Phase.INTERMISSION:
            return
    raise AssertionError("wave one was not cleared")


def move_engineer_to_catalogue_range(session) -> None:
    move_engineer_to(session, GENERATOR_APPROACH)
    snapshot = session.snapshot
    assert (
        snapshot.engineer.position - snapshot.generator.position
    ).length() <= 96.0


def tap_e(session):
    """A one-tick engineer E tap: press, then release on the next fixed step."""

    session.step(
        InputFrame(
            engineer=PlayerInput(interact_pressed=True, interact_held=True)
        )
    )
    return session.step(
        InputFrame(engineer=PlayerInput(interact_released=True))
    )


def open_catalogue(session) -> None:
    move_engineer_to_catalogue_range(session)
    result = tap_e(session)
    assert result.snapshot.catalogue_open, "the catalogue did not open"


def highlight(session, kind: UpgradeKind) -> None:
    current = UPGRADE_KINDS.index(session.snapshot.catalogue_highlight)
    target = UPGRADE_KINDS.index(kind)
    forward = (target - current) % len(UPGRADE_KINDS)
    backward = (current - target) % len(UPGRADE_KINDS)
    if forward <= backward:
        for _ in range(forward):
            session.step(InputFrame(menu_next_pressed=True))
    else:
        for _ in range(backward):
            session.step(InputFrame(menu_previous_pressed=True))
    assert session.snapshot.catalogue_highlight is kind


def buy(session, buyer: Role):
    field = {Role.GUARD: "guard", Role.ENGINEER: "engineer"}[buyer]
    return session.step(
        InputFrame(**{field: PlayerInput(attack_pressed=True)})
    )


def close_catalogue(session):
    result = session.step(InputFrame(cancel_pressed=True))
    assert result.snapshot.catalogue_open is False
    return result


def start_next_wave(session):
    result = session.step(
        InputFrame(
            guard=PlayerInput(attack_pressed=True),
            engineer=PlayerInput(attack_pressed=True),
        )
    )
    assert result.snapshot.phase is Phase.PLAYING
    assert result.snapshot.guard.ready is False
    assert result.snapshot.engineer.ready is False
    return result


def hold_e_for(session, ticks: int, *, press: bool = False):
    """Hold E for ``ticks`` fixed steps; ``press`` adds the press edge first."""

    result = None
    for index in range(ticks):
        result = session.step(
            InputFrame(
                engineer=PlayerInput(
                    interact_held=True,
                    interact_pressed=press and index == 0,
                )
            )
        )
    assert result is not None
    return result


def first_surviving_slash_damage(session) -> float:
    """Play the next wave until one slash leaves a damaged enemy alive."""
    for _ in range(4000):
        before = session.snapshot
        result = session.step(
            InputFrame(guard=guard_fight_input(before))
        )
        if any(isinstance(event, GuardSlashed) for event in result.events):
            old_health = {enemy.enemy_id: enemy.health for enemy in before.enemies}
            for enemy in result.snapshot.enemies:
                old = old_health.get(enemy.enemy_id)
                if old is not None and 0 < enemy.health < old:
                    return old - enemy.health
        if result.snapshot.phase is not Phase.PLAYING:
            raise AssertionError(
                "the wave ended before a surviving slash could be measured"
            )
    raise AssertionError("no surviving slash was measured")


@pytest.fixture(scope="module")
def intermission_after_wave_five():
    """A real session parked at the intermission after clearing wave five."""
    session = start_session()
    position_guard_at_generator(session)
    fight_at_generator_until(
        session, lambda snapshot: snapshot.phase is Phase.INTERMISSION
    )
    for wave in range(2, 6):
        move_guard_to(session, GENERATOR_POSITION)
        move_engineer_to(session, Vec2(700.0, 360.0))
        result = session.step(
            InputFrame(
                guard=PlayerInput(attack_pressed=True),
                engineer=PlayerInput(attack_pressed=True),
            )
        )
        assert result.snapshot.phase is Phase.PLAYING
        assert result.snapshot.wave == wave
        play_wave_with_chargers_until(
            session, lambda snapshot: snapshot.phase is not Phase.PLAYING
        )
        assert session.snapshot.phase is Phase.INTERMISSION
    assert session.snapshot.scrap == 328
    return session


@pytest.fixture
def catalogue_session(intermission_after_wave_five):
    session = deepcopy(intermission_after_wave_five)
    open_catalogue(session)
    return session


# ---------------------------------------------------------------------------
# Opening and closing the catalogue
# ---------------------------------------------------------------------------


def test_engineer_taps_e_near_the_generator_to_open_the_catalogue() -> None:
    session = start_session()
    clear_wave_one(session)
    move_engineer_to_catalogue_range(session)
    before = session.snapshot
    assert before.phase is Phase.INTERMISSION

    result = tap_e(session)
    snapshot = result.snapshot

    assert snapshot.phase is Phase.INTERMISSION
    assert snapshot.catalogue_open is True
    assert snapshot.catalogue_highlight is UpgradeKind.GUARD_DAMAGE
    assert snapshot.upgrade_levels == (0,) * 9
    assert snapshot.scrap == before.scrap == 24
    assert snapshot.engineer.repair_channel is None
    assert any(isinstance(event, CatalogueOpened) for event in result.events)


def test_tapping_e_far_from_the_generator_opens_the_catalogue() -> None:
    session = start_session()
    clear_wave_one(session)
    assert session.snapshot.phase is Phase.INTERMISSION
    distance = (
        session.snapshot.engineer.position
        - session.snapshot.generator.position
    ).length()
    assert distance > 96.0

    result = tap_e(session)

    assert result.snapshot.catalogue_open is True
    assert any(isinstance(event, CatalogueOpened) for event in result.events)


def test_guard_taps_e_to_open_the_catalogue() -> None:
    session = start_session()
    clear_wave_one(session)

    session.step(
        InputFrame(
            guard=PlayerInput(interact_pressed=True, interact_held=True)
        )
    )
    result = session.step(InputFrame(guard=PlayerInput(interact_released=True)))

    assert result.snapshot.catalogue_open is True
    assert any(isinstance(event, CatalogueOpened) for event in result.events)


def test_engineer_taps_e_in_combat_to_open_a_view_only_catalogue() -> None:
    session = start_session()
    assert session.snapshot.phase is Phase.PLAYING
    assert (
        session.snapshot.engineer.position - session.snapshot.generator.position
    ).length() > 96.0

    result = tap_e(session)

    assert result.snapshot.phase is Phase.PLAYING
    assert result.snapshot.catalogue_open is True
    assert any(isinstance(event, CatalogueOpened) for event in result.events)


def test_holding_e_for_a_quarter_second_in_combat_does_not_open_the_catalogue() -> None:
    session = start_session()
    assert session.snapshot.phase is Phase.PLAYING

    hold_e_for(session, 15, press=True)
    result = session.step(
        InputFrame(engineer=PlayerInput(interact_released=True))
    )

    assert result.snapshot.catalogue_open is False
    assert not any(isinstance(event, CatalogueOpened) for event in result.events)


def test_buying_in_a_combat_catalogue_is_rejected_with_a_friendly_reminder(
    intermission_after_wave_five,
) -> None:
    session = deepcopy(intermission_after_wave_five)
    start_next_wave(session)
    assert session.snapshot.phase is Phase.PLAYING
    opened = tap_e(session)
    assert opened.snapshot.catalogue_open is True
    before = session.snapshot

    result = buy(session, Role.GUARD)
    snapshot = result.snapshot

    assert snapshot.phase is Phase.PLAYING
    assert snapshot.catalogue_open is True
    assert snapshot.upgrade_levels == before.upgrade_levels
    assert snapshot.scrap == before.scrap
    assert snapshot.catalogue_feedback is not None
    assert (
        snapshot.catalogue_feedback.failure is CatalogueFailure.NOT_INTERMISSION
    )
    rejected = [
        event
        for event in result.events
        if isinstance(event, UpgradePurchaseRejected)
    ]
    assert [event.reason for event in rejected] == [
        CatalogueFailure.NOT_INTERMISSION
    ]
    assert not any(
        isinstance(event, UpgradePurchased) for event in result.events
    )

    later = session.step().snapshot
    assert later.catalogue_feedback is not None
    assert (
        later.catalogue_feedback.remaining_ticks
        == snapshot.catalogue_feedback.remaining_ticks - 1
    )


def test_a_combat_catalogue_locks_players_but_the_wave_keeps_running(
    intermission_after_wave_five,
) -> None:
    session = deepcopy(intermission_after_wave_five)
    start_next_wave(session)
    before = tap_e(session).snapshot
    assert before.catalogue_open is True
    assert before.phase is Phase.PLAYING

    result = session.step(
        InputFrame(
            guard=PlayerInput(move=Vec2(1.0, 0.0), attack_held=True),
            engineer=PlayerInput(move=Vec2(-1.0, 0.0), attack_held=True),
        )
    )
    snapshot = result.snapshot
    assert snapshot.catalogue_open is True
    assert snapshot.guard.position == before.guard.position
    assert snapshot.engineer.position == before.engineer.position
    assert snapshot.tick == before.tick + 1
    assert snapshot.spawn_warnings != before.spawn_warnings

    navigated = session.step(InputFrame(menu_next_pressed=True)).snapshot
    assert navigated.catalogue_open is True
    assert navigated.catalogue_highlight is not snapshot.catalogue_highlight


def test_releasing_e_after_fourteen_held_ticks_is_a_tap_and_opens_the_catalogue() -> None:
    session = start_session()
    clear_wave_one(session)
    move_engineer_to_catalogue_range(session)

    result = hold_e_for(session, 14, press=True)
    assert result.snapshot.catalogue_open is False

    result = session.step(
        InputFrame(engineer=PlayerInput(interact_released=True))
    )
    assert result.snapshot.catalogue_open is True


def test_holding_e_to_a_quarter_second_repairs_and_never_opens_on_release() -> None:
    session = start_session()
    damage_generator_and_clear_wave_one(session, 700)
    move_engineer_to_catalogue_range(session)
    start_health = session.snapshot.generator.health

    result = hold_e_for(session, 14, press=True)
    assert result.snapshot.catalogue_open is False
    assert result.snapshot.generator.health == pytest.approx(start_health)
    assert result.snapshot.engineer.repair_channel is None

    result = hold_e_for(session, 1)
    snapshot = result.snapshot
    assert snapshot.catalogue_open is False
    assert snapshot.generator.health == pytest.approx(start_health + 45.0 / 60.0)
    assert snapshot.engineer.repair_channel is not None
    assert (
        snapshot.engineer.repair_channel.kind is RepairTargetKind.GENERATOR
    )
    assert any(isinstance(event, RepairStarted) for event in result.events)

    result = session.step(
        InputFrame(engineer=PlayerInput(interact_released=True))
    )
    snapshot = result.snapshot
    assert snapshot.catalogue_open is False
    assert snapshot.engineer.repair_channel is None
    assert any(isinstance(event, RepairStopped) for event in result.events)


def test_a_long_e_press_with_no_damaged_facility_does_nothing_and_does_not_open() -> None:
    session = start_session()
    clear_wave_one(session)
    move_engineer_to_catalogue_range(session)
    start_health = session.snapshot.generator.health

    hold_e_for(session, 15, press=True)
    result = session.step(
        InputFrame(engineer=PlayerInput(interact_released=True))
    )

    assert result.snapshot.catalogue_open is False
    assert result.snapshot.engineer.repair_channel is None
    assert result.snapshot.generator.health == pytest.approx(start_health)


def test_open_catalogue_locks_players_out_of_movement_attacks_and_ready() -> None:
    session = start_session()
    clear_wave_one(session)
    open_catalogue(session)
    before = session.snapshot

    result = session.step(
        InputFrame(
            guard=PlayerInput(move=Vec2(1.0, 0.0), attack_held=True),
            engineer=PlayerInput(move=Vec2(-1.0, 0.0), attack_held=True),
        )
    )
    snapshot = result.snapshot

    assert snapshot.catalogue_open is True
    assert snapshot.guard.position == before.guard.position
    assert snapshot.engineer.position == before.engineer.position
    assert snapshot.guard.ready is False
    assert snapshot.engineer.ready is False
    assert snapshot.projectiles == ()


def test_attack_presses_buy_instead_of_toggling_ready_while_the_catalogue_is_open() -> None:
    session = start_session()
    clear_wave_one(session)
    open_catalogue(session)

    result = session.step(
        InputFrame(guard=PlayerInput(attack_pressed=True))
    )

    assert result.snapshot.catalogue_open is True
    assert result.snapshot.guard.ready is False
    assert result.snapshot.guard.attack_cooldown_ticks == 0
    assert not any(
        isinstance(event, PlayerReadyToggled) for event in result.events
    )

    result = session.step(
        InputFrame(engineer=PlayerInput(attack_pressed=True))
    )
    assert result.snapshot.engineer.ready is False
    assert result.snapshot.catalogue_open is True
    assert not any(
        isinstance(event, PlayerReadyToggled) for event in result.events
    )


def test_e_press_only_closes_the_catalogue_and_a_continued_hold_is_consumed() -> None:
    session = start_session()
    clear_wave_one(session)
    open_catalogue(session)
    tick = session.snapshot.tick

    result = session.step(
        InputFrame(
            engineer=PlayerInput(interact_pressed=True, interact_held=True)
        )
    )
    snapshot = result.snapshot
    assert snapshot.catalogue_open is False
    assert snapshot.phase is Phase.INTERMISSION
    assert any(isinstance(event, CatalogueClosed) for event in result.events)
    assert snapshot.tick == tick + 1

    for _ in range(20):
        result = session.step(
            InputFrame(engineer=PlayerInput(interact_held=True))
        )
    assert result.snapshot.catalogue_open is False
    assert result.snapshot.engineer.repair_channel is None

    result = session.step(
        InputFrame(engineer=PlayerInput(interact_released=True))
    )
    assert result.snapshot.catalogue_open is False
    assert result.snapshot.engineer.repair_channel is None


def test_holding_e_that_closed_the_catalogue_never_starts_or_repairs(
    catalogue_session,
) -> None:
    session = catalogue_session
    assert (
        session.snapshot.generator.health
        < session.snapshot.generator.max_health
    )
    start_health = session.snapshot.generator.health

    result = session.step(
        InputFrame(
            engineer=PlayerInput(interact_pressed=True, interact_held=True)
        )
    )
    assert result.snapshot.catalogue_open is False
    assert result.snapshot.engineer.repair_channel is None

    for _ in range(20):
        result = session.step(
            InputFrame(engineer=PlayerInput(interact_held=True))
        )
        assert result.snapshot.catalogue_open is False
        assert result.snapshot.engineer.repair_channel is None
        assert result.snapshot.generator.health == pytest.approx(start_health)


def test_opening_the_catalogue_keeps_a_held_shield_running(
    intermission_after_wave_five,
) -> None:
    session = deepcopy(intermission_after_wave_five)
    move_engineer_to(session, GENERATOR_APPROACH)
    session.step(InputFrame(guard=PlayerInput(shield_held=True)))
    before = session.snapshot
    assert before.guard.shield_active is True
    assert before.guard.shield_remaining_ticks == 120

    session.step(
        InputFrame(
            guard=PlayerInput(shield_held=True),
            engineer=PlayerInput(interact_pressed=True, interact_held=True),
        )
    )
    result = session.step(
        InputFrame(
            guard=PlayerInput(shield_held=True),
            engineer=PlayerInput(interact_released=True),
        )
    )
    assert result.snapshot.catalogue_open is True
    assert result.snapshot.guard.shield_active is True
    assert result.snapshot.guard.shield_cooldown_ticks == 0
    assert (
        result.snapshot.guard.shield_remaining_ticks
        == before.guard.shield_remaining_ticks - 2
    )

    result = session.step(InputFrame())
    assert result.snapshot.catalogue_open is True
    assert result.snapshot.guard.shield_active is False
    assert result.snapshot.guard.shield_cooldown_ticks == 150


def test_escape_only_closes_the_open_catalogue() -> None:
    session = start_session()
    clear_wave_one(session)
    open_catalogue(session)

    result = session.step(InputFrame(cancel_pressed=True))

    assert result.snapshot.phase is Phase.INTERMISSION
    assert result.snapshot.catalogue_open is False
    assert any(isinstance(event, CatalogueClosed) for event in result.events)

    result = session.step(InputFrame(cancel_pressed=True))
    assert result.snapshot.phase is Phase.INTERMISSION
    assert result.snapshot.catalogue_open is False


def test_escape_with_a_queued_pause_only_closes_the_open_catalogue() -> None:
    session = start_session()
    clear_wave_one(session)
    open_catalogue(session)

    result = session.step(
        InputFrame(pause_pressed=True, cancel_pressed=True)
    )

    assert result.snapshot.phase is Phase.INTERMISSION
    assert result.snapshot.catalogue_open is False
    assert any(isinstance(event, CatalogueClosed) for event in result.events)


# ---------------------------------------------------------------------------
# The fixed catalogue: entries, prices and budgets
# ---------------------------------------------------------------------------


def test_catalogue_lists_nine_three_level_upgrades_with_the_specified_prices() -> None:
    expected = {
        UpgradeKind.GUARD_DAMAGE: (UpgradeOwner.GUARD, (20, 55, 120)),
        UpgradeKind.GUARD_ATTACK_SPEED: (UpgradeOwner.GUARD, (25, 65, 130)),
        UpgradeKind.GUARD_SHIELD_DURATION: (
            UpgradeOwner.GUARD,
            (15, 45, 100),
        ),
        UpgradeKind.TURRET_CAP: (UpgradeOwner.ENGINEER, (30, 80, 170)),
        UpgradeKind.TURRET_POWER: (UpgradeOwner.ENGINEER, (30, 85, 160)),
        UpgradeKind.REPAIR_SPEED: (UpgradeOwner.ENGINEER, (20, 55, 120)),
        UpgradeKind.PULSE_RANGE: (UpgradeOwner.ENGINEER, (15, 40, 90)),
        UpgradeKind.GENERATOR_MAX_HEALTH: (
            UpgradeOwner.SHARED,
            (25, 65, 130),
        ),
        UpgradeKind.GENERATOR_REGEN: (
            UpgradeOwner.SHARED,
            (20, 60, 120),
        ),
    }

    assert len(UPGRADES) == len(UPGRADE_KINDS) == 9
    assert UPGRADE_MAX_LEVEL == 3
    assert {definition.kind for definition in UPGRADES} == set(expected)
    assert all(definition.name for definition in UPGRADES)
    assert all(definition.effect for definition in UPGRADES)
    for definition in UPGRADES:
        owner, prices = expected[definition.kind]
        assert definition.owner is owner
        assert definition.prices == prices
        assert len(prices) == UPGRADE_MAX_LEVEL

    total_price = sum(
        price for definition in UPGRADES for price in definition.prices
    )
    total_earned = (
        sum(WAVE_CRAWLER_COUNTS) * SCRAP_PER_CRAWLER
        + sum(WAVE_CHARGER_COUNTS) * SCRAP_PER_CHARGER
        + sum(WAVE_BLOATER_COUNTS) * SCRAP_PER_BLOATER
    )

    assert total_price == 1890
    assert total_earned == 1190
    assert total_earned < total_price


def test_both_players_move_the_same_highlight_with_menu_edges(catalogue_session) -> None:
    session = catalogue_session
    before = session.snapshot
    assert before.catalogue_highlight is UpgradeKind.GUARD_DAMAGE

    result = session.step(InputFrame(menu_next_pressed=True))
    assert result.snapshot.catalogue_highlight is UpgradeKind.GUARD_ATTACK_SPEED
    assert result.snapshot.guard.position == before.guard.position
    assert result.snapshot.engineer.position == before.engineer.position

    result = session.step(InputFrame(menu_previous_pressed=True))
    assert result.snapshot.catalogue_highlight is UpgradeKind.GUARD_DAMAGE

    result = session.step(InputFrame(menu_previous_pressed=True))
    assert result.snapshot.catalogue_highlight is UpgradeKind.GENERATOR_REGEN

    result = session.step(InputFrame(menu_next_pressed=True))
    assert result.snapshot.catalogue_highlight is UpgradeKind.GUARD_DAMAGE
    assert result.snapshot.catalogue_open is True


# ---------------------------------------------------------------------------
# Buying: ownership, shared scrap and rejections
# ---------------------------------------------------------------------------


def test_either_role_can_buy_exclusive_upgrades_and_both_buy_shared_ones(
    catalogue_session,
) -> None:
    session = catalogue_session
    assert session.snapshot.scrap == 328

    # The engineer buys a guard-exclusive upgrade.
    result = buy(session, Role.ENGINEER)
    assert result.snapshot.catalogue_open is True
    assert result.snapshot.upgrade_level(UpgradeKind.GUARD_DAMAGE) == 1
    assert result.snapshot.scrap == 328 - 20 == 308
    assert result.snapshot.catalogue_feedback is None
    assert any(
        isinstance(event, UpgradePurchased)
        and event.kind is UpgradeKind.GUARD_DAMAGE
        and event.level == 1
        and event.cost == 20
        and event.buyer is Role.ENGINEER
        for event in result.events
    )

    # The guard buys an engineer-exclusive upgrade.
    highlight(session, UpgradeKind.TURRET_CAP)
    result = buy(session, Role.GUARD)
    assert result.snapshot.catalogue_open is True
    assert result.snapshot.upgrade_level(UpgradeKind.TURRET_CAP) == 1
    assert result.snapshot.scrap == 308 - 30 == 278
    assert result.snapshot.catalogue_feedback is None
    assert any(
        isinstance(event, UpgradePurchased)
        and event.kind is UpgradeKind.TURRET_CAP
        and event.buyer is Role.GUARD
        for event in result.events
    )

    highlight(session, UpgradeKind.GENERATOR_REGEN)
    result = buy(session, Role.ENGINEER)
    assert result.snapshot.upgrade_level(UpgradeKind.GENERATOR_REGEN) == 1
    assert result.snapshot.scrap == 278 - 20 == 258

    result = buy(session, Role.GUARD)
    assert result.snapshot.upgrade_level(UpgradeKind.GENERATOR_REGEN) == 2
    assert result.snapshot.scrap == 258 - 60 == 198
    assert result.snapshot.catalogue_open is True


def test_prices_rise_per_level_and_buying_beyond_max_level_is_rejected(
    catalogue_session,
) -> None:
    session = catalogue_session
    highlight(session, UpgradeKind.GUARD_SHIELD_DURATION)

    for expected_level, expected_cost in ((1, 15), (2, 45), (3, 100)):
        result = buy(session, Role.GUARD)
        assert result.snapshot.upgrade_level(
            UpgradeKind.GUARD_SHIELD_DURATION
        ) == expected_level
        assert result.snapshot.scrap == 328 - sum((15, 45, 100)[:expected_level])
        assert any(
            isinstance(event, UpgradePurchased)
            and event.kind is UpgradeKind.GUARD_SHIELD_DURATION
            and event.level == expected_level
            and event.cost == expected_cost
            for event in result.events
        )

    assert session.snapshot.scrap == 168
    result = buy(session, Role.GUARD)
    snapshot = result.snapshot
    assert snapshot.upgrade_level(UpgradeKind.GUARD_SHIELD_DURATION) == 3
    assert snapshot.scrap == 168
    assert snapshot.catalogue_open is True
    assert snapshot.catalogue_feedback.failure is CatalogueFailure.MAX_LEVEL
    assert snapshot.catalogue_feedback.remaining_ticks > 0
    assert any(
        isinstance(event, UpgradePurchaseRejected)
        and event.kind is UpgradeKind.GUARD_SHIELD_DURATION
        and event.reason is CatalogueFailure.MAX_LEVEL
        for event in result.events
    )

    highlight(session, UpgradeKind.PULSE_RANGE)
    for expected_level, expected_cost in ((1, 15), (2, 40), (3, 90)):
        result = buy(session, Role.ENGINEER)
        assert result.snapshot.upgrade_level(
            UpgradeKind.PULSE_RANGE
        ) == expected_level
    assert session.snapshot.scrap == 23
    result = buy(session, Role.ENGINEER)
    assert result.snapshot.catalogue_feedback.failure is CatalogueFailure.MAX_LEVEL
    assert result.snapshot.scrap == 23


def test_insufficient_scrap_rejects_the_purchase_without_deducting(
    catalogue_session,
) -> None:
    session = catalogue_session
    highlight(session, UpgradeKind.TURRET_CAP)
    for _ in range(3):
        result = buy(session, Role.ENGINEER)
        assert result.snapshot.catalogue_feedback is None
    assert session.snapshot.scrap == 328 - 30 - 80 - 170 == 48
    assert session.snapshot.catalogue_open is True

    highlight(session, UpgradeKind.GUARD_DAMAGE)
    result = buy(session, Role.GUARD)
    assert result.snapshot.upgrade_level(UpgradeKind.GUARD_DAMAGE) == 1
    assert result.snapshot.scrap == 28

    result = buy(session, Role.GUARD)
    snapshot = result.snapshot
    assert snapshot.upgrade_level(UpgradeKind.GUARD_DAMAGE) == 1
    assert snapshot.scrap == 28
    assert snapshot.catalogue_open is True
    assert (
        snapshot.catalogue_feedback.failure
        is CatalogueFailure.INSUFFICIENT_SCRAP
    )
    assert snapshot.catalogue_feedback.remaining_ticks > 0
    assert any(
        isinstance(event, UpgradePurchaseRejected)
        and event.kind is UpgradeKind.GUARD_DAMAGE
        and event.reason is CatalogueFailure.INSUFFICIENT_SCRAP
        for event in result.events
    )


def test_max_level_rejection_applies_to_both_buyers(catalogue_session) -> None:
    session = catalogue_session
    highlight(session, UpgradeKind.TURRET_CAP)
    for _ in range(3):
        buy(session, Role.ENGINEER)
    # Now the expensive engineer-focused item is maxed and scrap is low.
    result = buy(session, Role.GUARD)
    assert result.snapshot.catalogue_feedback.failure is CatalogueFailure.MAX_LEVEL
    assert result.snapshot.upgrade_level(UpgradeKind.TURRET_CAP) == 3
    assert result.snapshot.scrap == 48


def test_catalogue_feedback_expires_while_the_catalogue_stays_open(
    catalogue_session,
) -> None:
    session = catalogue_session
    highlight(session, UpgradeKind.GUARD_DAMAGE)
    for _ in range(3):
        result = buy(session, Role.GUARD)
        assert result.snapshot.catalogue_feedback is None
    result = buy(session, Role.GUARD)
    assert result.snapshot.catalogue_feedback is not None
    remaining = result.snapshot.catalogue_feedback.remaining_ticks

    session.step()
    assert session.snapshot.catalogue_feedback.remaining_ticks == remaining - 1
    assert session.snapshot.catalogue_open is True

    for _ in range(remaining - 1):
        session.step()
    assert session.snapshot.catalogue_feedback is None
    assert session.snapshot.catalogue_open is True


# ---------------------------------------------------------------------------
# Every upgrade level changes the rules immediately
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("level", "expected_damage"),
    ((1, 40.8), (2, 47.6), (3, 54.4)),
)
def test_guard_damage_upgrade_adds_twenty_percent_of_base_per_level(
    catalogue_session, level: int, expected_damage: float
) -> None:
    session = catalogue_session
    for _ in range(level):
        result = buy(session, Role.GUARD)
        assert result.snapshot.catalogue_feedback is None
    assert (
        session.snapshot.upgrade_level(UpgradeKind.GUARD_DAMAGE) == level
    )

    close_catalogue(session)
    start_next_wave(session)

    assert first_surviving_slash_damage(session) == pytest.approx(
        expected_damage
    )


@pytest.mark.parametrize(
    ("level", "expected_interval"),
    ((1, 25), (2, 22), (3, 19)),
)
def test_guard_attack_speed_upgrade_multiplies_slash_cooldown_by_0_88(
    catalogue_session, level: int, expected_interval: int
) -> None:
    session = catalogue_session
    highlight(session, UpgradeKind.GUARD_ATTACK_SPEED)
    for _ in range(level):
        result = buy(session, Role.GUARD)
        assert result.snapshot.catalogue_feedback is None
    assert (
        session.snapshot.upgrade_level(UpgradeKind.GUARD_ATTACK_SPEED) == level
    )

    close_catalogue(session)
    start_next_wave(session)

    slash_ticks: list[int] = []
    for _ in range(100):
        result = session.step(
            InputFrame(guard=PlayerInput(attack_held=True))
        )
        if any(isinstance(event, GuardSlashed) for event in result.events):
            slash_ticks.append(result.snapshot.tick)

    assert len(slash_ticks) >= 3
    intervals = [
        later - earlier
        for earlier, later in zip(slash_ticks, slash_ticks[1:])
    ]
    assert intervals == [expected_interval] * len(intervals)


@pytest.mark.parametrize(
    ("level", "expected_ticks"),
    ((1, 150), (2, 180), (3, 210)),
)
def test_shield_duration_upgrade_extends_the_max_shield_by_half_a_second(
    catalogue_session, level: int, expected_ticks: int
) -> None:
    session = catalogue_session
    highlight(session, UpgradeKind.GUARD_SHIELD_DURATION)
    for _ in range(level):
        result = buy(session, Role.GUARD)
        assert result.snapshot.catalogue_feedback is None
    assert (
        session.snapshot.upgrade_level(UpgradeKind.GUARD_SHIELD_DURATION)
        == level
    )
    close_catalogue(session)

    result = session.step(
        InputFrame(guard=PlayerInput(shield_held=True))
    )
    assert result.snapshot.guard.shield_active is True
    assert (
        result.snapshot.guard.shield_remaining_ticks == expected_ticks
    )

    active_steps = 1
    for _ in range(expected_ticks + 5):
        result = session.step(
            InputFrame(guard=PlayerInput(shield_held=True))
        )
        if not result.snapshot.guard.shield_active:
            break
        active_steps += 1
    assert active_steps == expected_ticks
    assert result.snapshot.guard.shield_cooldown_ticks == 150


def test_turret_cap_upgrade_raises_the_cap_without_free_turrets(
    catalogue_session,
) -> None:
    session = catalogue_session
    highlight(session, UpgradeKind.TURRET_CAP)
    for _ in range(3):
        result = buy(session, Role.ENGINEER)
        assert result.snapshot.catalogue_feedback is None
    snapshot = result.snapshot
    assert snapshot.upgrade_level(UpgradeKind.TURRET_CAP) == 3
    assert snapshot.turret_cap == 4
    assert snapshot.turrets == ()
    close_catalogue(session)

    session.step(
        InputFrame(engineer=PlayerInput(place_turret_pressed=True))
    )
    assert len(session.snapshot.turrets) == 1
    for target in (
        Vec2(500.0, 200.0),
        Vec2(780.0, 200.0),
        Vec2(300.0, 500.0),
    ):
        move_engineer_to(session, target)
        result = session.step(
            InputFrame(engineer=PlayerInput(place_turret_pressed=True))
        )
        assert result.snapshot.placement_feedback is None
    assert len(session.snapshot.turrets) == 4
    assert session.snapshot.turret_cap == 4

    move_engineer_to(session, Vec2(1000.0, 600.0))
    result = session.step(
        InputFrame(engineer=PlayerInput(place_turret_pressed=True))
    )
    assert len(result.snapshot.turrets) == 4
    assert result.snapshot.placement_feedback is not None
    assert (
        result.snapshot.placement_feedback.failure
        is PlacementFailure.AT_CAP
    )


@pytest.mark.parametrize(
    ("level", "expected_rate"),
    ((1, 56.25), (2, 67.5), (3, 78.75)),
)
def test_repair_speed_upgrade_adds_twenty_five_percent_of_base_per_level(
    catalogue_session, level: int, expected_rate: float
) -> None:
    session = catalogue_session
    highlight(session, UpgradeKind.REPAIR_SPEED)
    for _ in range(level):
        result = buy(session, Role.ENGINEER)
        assert result.snapshot.catalogue_feedback is None
    assert (
        session.snapshot.upgrade_level(UpgradeKind.REPAIR_SPEED) == level
    )
    close_catalogue(session)

    start_health = session.snapshot.generator.health
    assert (
        start_health + expected_rate < session.snapshot.generator.max_health
    )
    result = hold_e_for(session, 15, press=True)
    assert result.snapshot.engineer.repair_channel is not None
    assert result.snapshot.generator.health == pytest.approx(
        start_health + expected_rate / 60.0
    )
    after_threshold = result.snapshot.generator.health

    for _ in range(60):
        result = session.step(
            InputFrame(engineer=PlayerInput(interact_held=True))
        )
    assert result.snapshot.generator.health - after_threshold == pytest.approx(
        expected_rate
    )


@pytest.mark.parametrize(
    ("level", "expected_range"),
    ((1, 600.0), (2, 680.0), (3, 760.0)),
)
def test_pulse_range_upgrade_adds_eighty_pixels_per_level(
    catalogue_session, level: int, expected_range: float
) -> None:
    session = catalogue_session
    highlight(session, UpgradeKind.PULSE_RANGE)
    for _ in range(level):
        result = buy(session, Role.ENGINEER)
        assert result.snapshot.catalogue_feedback is None
    assert (
        session.snapshot.upgrade_level(UpgradeKind.PULSE_RANGE) == level
    )
    close_catalogue(session)
    start_next_wave(session)

    result = session.step(
        InputFrame(engineer=PlayerInput(attack_pressed=True))
    )
    assert len(result.snapshot.projectiles) == 1
    assert result.snapshot.projectiles[0].remaining_distance == pytest.approx(
        expected_range - 760.0 / 60.0
    )
    travel_step = 760.0 / 60.0
    expected_steps = math.ceil(expected_range / travel_step)
    steps = 1
    while result.snapshot.projectiles:
        result = session.step()
        steps += 1
    assert steps == expected_steps
    assert result.snapshot.projectiles == ()


def test_repair_speed_upgrade_also_speeds_up_turret_repair() -> None:
    session = start_session()
    clear_wave_one(session)
    move_engineer_to(session, Vec2(200.0, 360.0))
    result = session.step(
        InputFrame(engineer=PlayerInput(place_turret_pressed=True))
    )
    assert len(result.snapshot.turrets) == 1
    move_engineer_to(session, Vec2(900.0, 500.0))
    result = session.step(
        InputFrame(
            guard=PlayerInput(attack_pressed=True),
            engineer=PlayerInput(attack_pressed=True),
        )
    )
    assert result.snapshot.phase is Phase.PLAYING
    assert result.snapshot.wave == 2
    for _ in range(12000):
        result = session.step(
            InputFrame(guard=guard_fight_input(session.snapshot))
        )
        if result.snapshot.phase is not Phase.PLAYING:
            break

    assert result.snapshot.phase is Phase.INTERMISSION
    turret = result.snapshot.turrets[0]
    assert turret.wreck is True
    assert turret.health == 0
    assert result.snapshot.scrap == 70

    open_catalogue(session)
    highlight(session, UpgradeKind.REPAIR_SPEED)
    result = buy(session, Role.ENGINEER)
    assert result.snapshot.catalogue_feedback is None
    assert result.snapshot.scrap == 50
    close_catalogue(session)

    move_engineer_to(
        session, Vec2(turret.position.x + 60.0, turret.position.y)
    )
    result = hold_e_for(session, 34, press=True)
    snapshot = result.snapshot
    assert snapshot.engineer.repair_channel is not None
    assert snapshot.engineer.repair_channel.kind is RepairTargetKind.TURRET
    assert snapshot.turrets[0].health == pytest.approx(20 * 56.25 / 60.0)
    assert snapshot.turrets[0].wreck is True


def test_generator_max_health_upgrade_raises_max_and_current_by_200_per_level(
    catalogue_session,
) -> None:
    session = catalogue_session
    highlight(session, UpgradeKind.GENERATOR_MAX_HEALTH)
    generator = session.snapshot.generator

    for expected_level, expected_cost in ((1, 25), (2, 65), (3, 130)):
        result = buy(session, Role.GUARD)
        assert result.snapshot.catalogue_feedback is None
        assert (
            result.snapshot.upgrade_level(UpgradeKind.GENERATOR_MAX_HEALTH)
            == expected_level
        )
        updated = result.snapshot.generator
        assert updated.max_health == generator.max_health + 200
        assert updated.health == pytest.approx(generator.health + 200)
        generator = updated

    assert generator.max_health == 1600
    assert generator.health == pytest.approx(generator.max_health - 126)
    assert session.snapshot.scrap == 328 - 25 - 65 - 130


def test_generator_regen_upgrade_heals_in_both_intermission_and_wave(
    catalogue_session,
) -> None:
    session = catalogue_session
    highlight(session, UpgradeKind.GENERATOR_REGEN)

    for level in (1, 2, 3):
        result = buy(session, Role.GUARD)
        assert result.snapshot.catalogue_feedback is None
        assert (
            result.snapshot.upgrade_level(UpgradeKind.GENERATOR_REGEN)
            == level
        )
        start_health = result.snapshot.generator.health
        for _ in range(60):
            result = session.step()
        assert (
            result.snapshot.generator.health - start_health
            == pytest.approx(2.0 * level)
        )
        assert result.snapshot.catalogue_open is True

    close_catalogue(session)
    result = start_next_wave(session)
    start_health = result.snapshot.generator.health
    for _ in range(30):
        result = session.step()
    assert result.snapshot.generator.health - start_health == pytest.approx(
        6.0 * 30.0 / 60.0
    )


def test_wave_start_clears_ready_without_resetting_attack_or_shield_cooldowns(
    intermission_after_wave_five,
) -> None:
    session = deepcopy(intermission_after_wave_five)
    snapshot = session.snapshot
    assert snapshot.phase is Phase.INTERMISSION
    session = GameSession.restore(
        replace(
            snapshot,
            guard=replace(snapshot.guard, attack_cooldown_ticks=20),
        )
    )

    session.step(InputFrame(guard=PlayerInput(shield_held=True)))
    result = session.step(InputFrame())
    assert result.snapshot.guard.shield_active is False
    assert result.snapshot.guard.shield_cooldown_ticks == 150

    before = result.snapshot
    attack_cooldown = before.guard.attack_cooldown_ticks
    shield_cooldown = before.guard.shield_cooldown_ticks
    result = session.step(
        InputFrame(
            guard=PlayerInput(attack_pressed=True),
            engineer=PlayerInput(attack_pressed=True),
        )
    )
    after = result.snapshot

    assert after.phase is Phase.PLAYING
    assert after.wave == 6
    assert after.guard.ready is False
    assert after.engineer.ready is False
    assert after.guard.attack_cooldown_ticks == attack_cooldown - 1
    assert after.guard.shield_cooldown_ticks == shield_cooldown - 1
