"""Session-level tests for the kill-triggered Hex augmentations."""

from __future__ import annotations

from dataclasses import replace

import pytest

from nightwatch.core import (
    EnemyKind,
    EnemySnapshot,
    GameSession,
    HexChoiceOpened,
    HexChoiceSkipped,
    HexChoiceSnapshot,
    HexChosen,
    HexKind,
    HexOfferSnapshot,
    InputFrame,
    Phase,
    PlayerInput,
    ProjectileSnapshot,
    SlashEffectSnapshot,
    Vec2,
)
from nightwatch.core.data import (
    HEXES,
    HEX_COUNT,
    HEX_INDEX,
    HEX_KILL_THRESHOLD,
    HEX_MAX_LEVEL,
    hex_crit_chance,
    hex_crit_multiplier,
    hex_fire_dps,
    hex_haste_factor,
    hex_lightning_chance,
    hex_lightning_damage,
    hex_poison_slow,
    hex_power_multiplier,
    hex_tier_weights,
    hex_vitality_bonus,
)
from nightwatch.savegame import load_snapshot, save_snapshot

from helpers import start_session


HEX_KIND_VALUES = tuple(definition.kind for definition in HEXES)


def crawler(
    enemy_id: int,
    position: Vec2,
    *,
    health: int = 1000,
    **extra,
) -> EnemySnapshot:
    return EnemySnapshot(
        enemy_id=enemy_id,
        kind=EnemyKind.CRAWLER,
        position=position,
        radius=14.0,
        health=health,
        max_health=health,
        **extra,
    )


def prepared_session(
    *,
    levels: dict[HexKind, int] | None = None,
    enemies: tuple[EnemySnapshot, ...] = (),
    kills: int = 0,
    rng_state: int = 1,
    hex_choice: HexChoiceSnapshot | None = None,
    **extra,
):
    session = start_session()
    hex_levels = [0] * HEX_COUNT
    for kind, level in (levels or {}).items():
        hex_levels[HEX_INDEX[kind]] = level
    prepared = replace(
        session.snapshot,
        hex_levels=tuple(hex_levels),
        enemies=enemies,
        spawn_warnings=(),
        spawn_queue=(EnemyKind.CRAWLER,),
        spawn_timer_ticks=100_000,
        boss_pending=False,
        boss=None,
        kills=kills,
        rng_state=rng_state,
        hex_choice=hex_choice,
        **extra,
    )
    return GameSession.restore(prepared)


def trigger_choice(
    *,
    levels: dict[HexKind, int] | None = None,
    rng_state: int = 1,
    kills: int = HEX_KILL_THRESHOLD - 1,
):
    session = prepared_session(
        levels=levels,
        enemies=(crawler(1, Vec2(480.0, 560.0), health=1),),
        kills=kills,
        rng_state=rng_state,
    )
    result = session.step(InputFrame(guard=PlayerInput(attack_pressed=True)))
    return session, result


def test_hexes_are_ten_three_level_shared_augmentations_with_caps() -> None:
    assert len(HEXES) == HEX_COUNT == 10
    assert HEX_MAX_LEVEL == 3
    assert len({definition.kind for definition in HEXES}) == HEX_COUNT
    assert all(definition.name for definition in HEXES)
    assert all(len(definition.tiers) == HEX_MAX_LEVEL for definition in HEXES)
    assert all(tier for definition in HEXES for tier in definition.tiers)

    assert hex_crit_chance(3) == pytest.approx(0.24)
    assert hex_crit_chance(99) == pytest.approx(0.24)
    assert hex_crit_multiplier(0) == pytest.approx(1.5)
    assert hex_crit_multiplier(3) == pytest.approx(2.25)
    assert hex_power_multiplier(3) == pytest.approx(1.30)
    assert hex_haste_factor(3) == pytest.approx(0.92**3)
    assert hex_vitality_bonus(3) == 60
    assert hex_fire_dps(3) == pytest.approx(8.0)
    assert hex_lightning_chance(3) == pytest.approx(0.45)
    assert hex_lightning_damage(3) == pytest.approx(20.0)
    assert hex_poison_slow(3) == pytest.approx(0.24)

    low = hex_tier_weights(0)
    high = hex_tier_weights(3)
    assert sum(low) == sum(high) == 100
    assert high[0] < low[0]
    assert high[2] > low[2]


def test_kills_open_a_shared_choice_that_freezes_the_simulation() -> None:
    session, result = trigger_choice()
    snapshot = result.snapshot

    assert snapshot.phase is Phase.PLAYING
    assert snapshot.kills == HEX_KILL_THRESHOLD
    assert snapshot.hex_offers_given == 1
    assert snapshot.hex_choice is not None
    assert 1 <= len(snapshot.hex_choice.offers) <= 3
    kinds = [offer.kind for offer in snapshot.hex_choice.offers]
    assert len(kinds) == len(set(kinds))
    assert all(1 <= offer.level <= HEX_MAX_LEVEL for offer in snapshot.hex_choice.offers)
    assert any(isinstance(event, HexChoiceOpened) for event in result.events)

    tick = snapshot.tick
    guard_position = snapshot.guard.position
    engineer_position = snapshot.engineer.position
    frozen = session.step(
        InputFrame(
            guard=PlayerInput(move=Vec2(1.0, 0.0)),
            engineer=PlayerInput(move=Vec2(0.0, 1.0)),
        )
    )
    assert frozen.snapshot.tick == tick
    assert frozen.snapshot.guard.position == guard_position
    assert frozen.snapshot.engineer.position == engineer_position
    assert frozen.snapshot.hex_choice is not None

    moved = session.step(InputFrame(menu_next_pressed=True))
    assert moved.snapshot.hex_choice is not None
    assert moved.snapshot.hex_choice.highlight == 1

    offer = moved.snapshot.hex_choice.offers[1]
    chosen = session.step(InputFrame(hex_confirm_pressed=True))
    assert chosen.snapshot.hex_choice is None
    assert chosen.snapshot.hex_level(offer.kind) == offer.level
    assert HexChosen(offer.kind, offer.level) in chosen.events

    resumed = session.step()
    assert resumed.snapshot.tick == tick + 1


def test_attack_keys_and_generic_confirm_do_not_choose_a_hex() -> None:
    frames = (
        InputFrame(confirm_pressed=True),
        InputFrame(guard=PlayerInput(attack_pressed=True)),
        InputFrame(engineer=PlayerInput(attack_pressed=True)),
        InputFrame(
            guard=PlayerInput(attack_held=True),
            engineer=PlayerInput(attack_held=True),
        ),
    )
    for ignored in frames:
        session = prepared_session(
            hex_choice=HexChoiceSnapshot(
                offers=(
                    HexOfferSnapshot(HexKind.POWER, 2),
                    HexOfferSnapshot(HexKind.LUCK, 1),
                ),
                highlight=0,
            )
        )
        result = session.step(ignored)
        assert result.snapshot.hex_choice is not None
        assert result.snapshot.hex_level(HexKind.POWER) == 0
        assert result.snapshot.hex_level(HexKind.LUCK) == 0

    # The dedicated F-key / confirm-button edge is the only confirmation path.
    chosen = session.step(InputFrame(hex_confirm_pressed=True))
    assert chosen.snapshot.hex_choice is None
    assert chosen.snapshot.hex_level(HexKind.POWER) == 2


def test_an_explicit_card_selection_only_moves_the_highlight() -> None:
    session = prepared_session(
        hex_choice=HexChoiceSnapshot(
            offers=(
                HexOfferSnapshot(HexKind.POWER, 1),
                HexOfferSnapshot(HexKind.HASTE, 2),
                HexOfferSnapshot(HexKind.LUCK, 3),
            ),
            highlight=0,
        )
    )

    selected = session.step(InputFrame(hex_select=2))
    assert selected.snapshot.hex_choice is not None
    assert selected.snapshot.hex_choice.highlight == 2
    assert selected.snapshot.hex_level(HexKind.LUCK) == 0

    chosen = session.step(InputFrame(hex_confirm_pressed=True))
    assert chosen.snapshot.hex_choice is None
    assert chosen.snapshot.hex_level(HexKind.LUCK) == 3


def test_skipping_a_choice_keeps_levels_and_does_not_retrigger_immediately() -> None:
    session, result = trigger_choice()
    assert result.snapshot.hex_choice is not None
    before_levels = result.snapshot.hex_levels
    tick = result.snapshot.tick

    skipped = session.step(InputFrame(cancel_pressed=True))
    assert skipped.snapshot.hex_choice is None
    assert skipped.snapshot.hex_levels == before_levels
    assert skipped.snapshot.tick == tick
    assert HexChoiceSkipped() in skipped.events
    assert skipped.snapshot.hex_offers_given == 1

    continued = session.step()
    assert continued.snapshot.hex_choice is None
    assert continued.snapshot.tick == tick + 1

    next_kill = prepared_session(
        enemies=(crawler(1, Vec2(480.0, 560.0), health=1),),
        kills=HEX_KILL_THRESHOLD * 2 - 1,
        hex_offers_given=1,
    )
    opened = next_kill.step(InputFrame(guard=PlayerInput(attack_pressed=True)))
    assert opened.snapshot.hex_choice is not None
    assert opened.snapshot.hex_offers_given == 2


def test_hex_offers_never_repeat_maxed_hexes_or_exceed_level_three() -> None:
    maxed = {kind: HEX_MAX_LEVEL for kind in HEX_KIND_VALUES}
    maxed[HexKind.FIRE] = 2
    maxed[HexKind.CRIT_CHANCE] = 0
    maxed[HexKind.CRIT_DAMAGE] = 0
    _, result = trigger_choice(levels=maxed)
    offers = result.snapshot.hex_choice.offers
    assert {offer.kind for offer in offers} == {HexKind.FIRE, HexKind.CRIT_CHANCE}
    fire = next(offer for offer in offers if offer.kind is HexKind.FIRE)
    assert fire.level == HEX_MAX_LEVEL

    all_maxed = {kind: HEX_MAX_LEVEL for kind in HEX_KIND_VALUES}
    session, result = trigger_choice(levels=all_maxed)
    assert result.snapshot.hex_choice is None
    assert result.snapshot.hex_offers_given == 1
    assert not any(isinstance(event, HexChoiceOpened) for event in result.events)
    assert result.snapshot.phase is Phase.PLAYING

    crit_only = {kind: HEX_MAX_LEVEL for kind in HEX_KIND_VALUES}
    crit_only[HexKind.CRIT_CHANCE] = HEX_MAX_LEVEL
    crit_only[HexKind.CRIT_DAMAGE] = 0
    _, result = trigger_choice(levels=crit_only)
    assert [offer.kind for offer in result.snapshot.hex_choice.offers] == [
        HexKind.CRIT_DAMAGE
    ]


def test_luck_raises_the_chance_of_higher_level_hex_offers() -> None:
    low_tier_threes = 0
    high_tier_threes = 0
    for rng_state in range(1, 121):
        low_levels = {kind: HEX_MAX_LEVEL for kind in HEX_KIND_VALUES}
        low_levels[HexKind.LUCK] = 0
        low_levels[HexKind.FIRE] = 0
        _, low_result = trigger_choice(levels=low_levels, rng_state=rng_state)
        low_offers = low_result.snapshot.hex_choice.offers
        low_fire = next(offer for offer in low_offers if offer.kind is HexKind.FIRE)
        if low_fire.level == 3:
            low_tier_threes += 1

        high_levels = {kind: HEX_MAX_LEVEL for kind in HEX_KIND_VALUES}
        high_levels[HexKind.FIRE] = 0
        _, high_result = trigger_choice(levels=high_levels, rng_state=rng_state)
        high_offers = high_result.snapshot.hex_choice.offers
        high_fire = next(offer for offer in high_offers if offer.kind is HexKind.FIRE)
        if high_fire.level == 3:
            high_tier_threes += 1

    assert high_tier_threes > low_tier_threes


def _guard_hit_damage(
    levels: dict[HexKind, int], rng_state: int
) -> float:
    session = prepared_session(
        levels=levels,
        enemies=(crawler(1, Vec2(480.0, 560.0)),),
        rng_state=rng_state,
    )
    result = session.step(InputFrame(guard=PlayerInput(attack_pressed=True)))
    return 1000 - result.snapshot.enemies[0].health


def test_crit_chance_and_crit_damage_scale_weapon_hits() -> None:
    damages = {
        seed: _guard_hit_damage({HexKind.CRIT_CHANCE: 3}, seed)
        for seed in range(1, 101)
    }
    crit_seed = next(seed for seed, damage in damages.items() if damage > 34.0)
    assert damages[crit_seed] == pytest.approx(34.0 * 1.5)
    assert 34.0 in damages.values()

    stronger = {
        seed: _guard_hit_damage(
            {HexKind.CRIT_CHANCE: 3, HexKind.CRIT_DAMAGE: 3}, seed
        )
        for seed in range(1, 101)
    }
    assert max(stronger.values()) == pytest.approx(34.0 * 2.25)


def test_power_and_haste_hexes_scale_weapon_damage_and_cooldown() -> None:
    session = prepared_session(
        levels={HexKind.POWER: 3},
        enemies=(crawler(1, Vec2(480.0, 560.0)),),
    )
    result = session.step(InputFrame(guard=PlayerInput(attack_pressed=True)))
    assert 1000 - result.snapshot.enemies[0].health == pytest.approx(
        34.0 * 1.30
    )

    session = prepared_session(
        levels={HexKind.HASTE: 3},
        enemies=(crawler(1, Vec2(480.0, 560.0)),),
    )
    result = session.step(InputFrame(guard=PlayerInput(attack_pressed=True)))
    assert result.snapshot.guard.attack_cooldown_ticks == 22

    session = prepared_session(levels={HexKind.POWER: 3})
    result = session.step(InputFrame(engineer=PlayerInput(attack_pressed=True)))
    assert result.snapshot.projectiles[0].damage == pytest.approx(14.0 * 1.30)

    session = prepared_session(levels={HexKind.HASTE: 3})
    result = session.step(InputFrame(engineer=PlayerInput(attack_pressed=True)))
    assert result.snapshot.engineer.attack_cooldown_ticks == 18


def test_giant_hex_extends_melee_reach_and_projectile_hit_radius() -> None:
    far = crawler(1, Vec2(480.0, 630.0))
    session = prepared_session(enemies=(far,))
    result = session.step(InputFrame(guard=PlayerInput(attack_pressed=True)))
    assert result.snapshot.enemies[0].health == 1000

    session = prepared_session(levels={HexKind.GIANT: 3}, enemies=(far,))
    result = session.step(InputFrame(guard=PlayerInput(attack_pressed=True)))
    assert result.snapshot.enemies[0].health == pytest.approx(1000 - 34.0)
    assert result.snapshot.slash_effect is not None
    assert result.snapshot.slash_effect.reach == pytest.approx(92.0 * 1.30)

    offset = crawler(1, Vec2(818.0, 530.0))
    session = prepared_session(enemies=(offset,))
    result = session.step(InputFrame(engineer=PlayerInput(attack_pressed=True)))
    assert result.snapshot.enemies[0].health == 1000

    session = prepared_session(levels={HexKind.GIANT: 3}, enemies=(offset,))
    result = session.step(InputFrame(engineer=PlayerInput(attack_pressed=True)))
    assert result.snapshot.enemies[0].health == pytest.approx(1000 - 14.0)


def test_fire_hex_burns_targets_refreshes_without_stacking_and_counts_kills() -> None:
    session = prepared_session(
        levels={HexKind.FIRE: 3},
        enemies=(crawler(1, Vec2(480.0, 560.0)),),
    )
    result = session.step(InputFrame(guard=PlayerInput(attack_pressed=True)))
    enemy = result.snapshot.enemies[0]
    assert enemy.burn_remaining_ticks == 180
    assert enemy.burn_dps == pytest.approx(8.0)

    ticked = session.step()
    after = ticked.snapshot.enemies[0]
    assert after.burn_remaining_ticks == 179
    assert enemy.health - after.health == pytest.approx(8.0 / 60.0)

    burning = prepared_session(
        levels={HexKind.FIRE: 3},
        enemies=(
            crawler(
                1,
                Vec2(480.0, 560.0),
                burn_remaining_ticks=10,
                burn_dps=8.0,
            ),
        ),
    )
    refreshed = burning.step(
        InputFrame(guard=PlayerInput(attack_pressed=True))
    )
    assert refreshed.snapshot.enemies[0].burn_remaining_ticks == 180
    assert refreshed.snapshot.enemies[0].burn_dps == pytest.approx(8.0)

    dying = prepared_session(
        enemies=(
            crawler(
                1,
                Vec2(300.0, 300.0),
                health=1,
                burn_remaining_ticks=180,
                burn_dps=8.0,
            ),
        ),
    )
    killed = dying.step()
    for _ in range(10):
        if not killed.snapshot.enemies:
            break
        killed = dying.step()
    assert killed.snapshot.enemies == ()
    assert killed.snapshot.scrap == 3
    assert killed.snapshot.kills == 1


def test_poison_hex_slows_and_damages_until_it_expires() -> None:
    start = Vec2(200.0, 100.0)
    clean = prepared_session(
        levels={HexKind.POISON: 3},
        enemies=(crawler(1, start),),
    )
    poisoned = prepared_session(
        levels={HexKind.POISON: 3},
        enemies=(
            crawler(
                1,
                start,
                poison_remaining_ticks=300,
                poison_dps=4.0,
            ),
        ),
    )
    clean_step = clean.step().snapshot.enemies[0]
    poisoned_step = poisoned.step().snapshot.enemies[0]
    clean_distance = (clean_step.position - start).length()
    poisoned_distance = (poisoned_step.position - start).length()
    assert poisoned_distance == pytest.approx(clean_distance * (1.0 - 0.24))
    assert poisoned_step.poison_remaining_ticks == 299
    assert poisoned_step.health == pytest.approx(1000 - 4.0 / 60.0)

    for _ in range(299):
        poisoned_step = poisoned.step().snapshot.enemies[0]
    assert poisoned_step.poison_remaining_ticks == 0
    assert poisoned_step.health == pytest.approx(1000 - 4.0 * 300 / 60.0)


def test_lightning_hex_chains_to_at_most_two_other_enemies() -> None:
    enemies = (
        crawler(1, Vec2(480.0, 560.0)),
        crawler(2, Vec2(560.0, 560.0)),
        crawler(3, Vec2(400.0, 560.0)),
        crawler(4, Vec2(480.0, 700.0)),
    )
    session = prepared_session(
        levels={HexKind.LIGHTNING: 3},
        enemies=enemies,
        rng_state=1,
    )
    result = session.step(InputFrame(guard=PlayerInput(attack_pressed=True)))
    health = {enemy.enemy_id: enemy.health for enemy in result.snapshot.enemies}
    assert health[1] == pytest.approx(1000 - 34.0)
    chained = [enemy_id for enemy_id in (2, 3, 4) if health[enemy_id] < 1000]
    assert len(chained) == 2
    assert all(health[enemy_id] == pytest.approx(1000 - 20.0) for enemy_id in chained)


def test_choosing_vitality_raises_both_players_health_and_keeps_downed_zero() -> None:
    choice = HexChoiceSnapshot(
        offers=(HexOfferSnapshot(HexKind.VITALITY, 2),),
        highlight=0,
    )
    session = prepared_session(hex_choice=choice)
    result = session.step(InputFrame(hex_confirm_pressed=True))
    assert result.snapshot.guard.max_health == 220
    assert result.snapshot.guard.health == 220
    assert result.snapshot.engineer.max_health == 150
    assert result.snapshot.engineer.health == 150

    downed = prepared_session(
        hex_choice=HexChoiceSnapshot(
            offers=(HexOfferSnapshot(HexKind.VITALITY, 2),),
            highlight=0,
        )
    )
    snapshot = downed.snapshot
    downed = GameSession.restore(
        replace(
            snapshot,
            guard=replace(
                snapshot.guard,
                health=0,
                downed=True,
                downed_remaining_ticks=300,
            ),
        )
    )
    result = downed.step(InputFrame(hex_confirm_pressed=True))
    assert result.snapshot.guard.max_health == 220
    assert result.snapshot.guard.health == 0
    assert result.snapshot.guard.downed is True


def test_hex_state_round_trips_through_the_save_file(tmp_path) -> None:
    choice = HexChoiceSnapshot(
        offers=(
            HexOfferSnapshot(HexKind.FIRE, 2),
            HexOfferSnapshot(HexKind.LUCK, 1),
        ),
        highlight=1,
    )
    projectile = ProjectileSnapshot(
        projectile_id=7,
        position=Vec2(600.0, 400.0),
        direction=Vec2(1.0, 0.0),
        remaining_distance=300.0,
        damage=18.2,
        speed=760.0,
        radius=12.0,
        crit=True,
    )
    slash = SlashEffectSnapshot(
        position=Vec2(480.0, 520.0),
        facing=Vec2(0.0, 1.0),
        remaining_ticks=5,
        reach=119.6,
    )
    session = prepared_session(
        levels={HexKind.FIRE: 1, HexKind.POWER: 2},
        kills=49,
        rng_state=123456789,
        hex_choice=choice,
        hex_offers_given=1,
        projectiles=(projectile,),
        slash_effect=slash,
        enemies=(
            crawler(
                1,
                Vec2(300.0, 300.0),
                burn_remaining_ticks=20,
                burn_dps=6.0,
                poison_remaining_ticks=40,
                poison_dps=3.0,
            ),
        ),
    )
    snapshot = session.snapshot
    path = save_snapshot(snapshot, tmp_path / "hex-save.json")
    restored = load_snapshot(path)
    assert restored == snapshot
    assert restored.hex_levels == snapshot.hex_levels
    assert restored.hex_choice == choice
    assert restored.kills == 49
    assert restored.rng_state == 123456789
    assert restored.enemies[0].burn_remaining_ticks == 20
    assert restored.enemies[0].poison_dps == pytest.approx(3.0)
    assert restored.projectiles == (projectile,)
    assert restored.projectiles[0].radius == pytest.approx(12.0)
    assert restored.projectiles[0].crit is True
    assert restored.slash_effect == slash
