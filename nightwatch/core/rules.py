from __future__ import annotations

from dataclasses import replace
import math
from typing import NamedTuple

from .data import (
    BLOATER_EXPLOSION_FACILITY_DAMAGE,
    BLOATER_EXPLOSION_PLAYER_DAMAGE,
    BLOATER_EXPLOSION_RADIUS,
    BLOATER_FUSE_TICKS,
    BLOATER_MAX_HEALTH,
    BLOATER_RADIUS,
    BLOATER_SPEED,
    BLOATER_STOP_DISTANCE,
    BOSS_ATTACK_REACH,
    CATALOGUE_FEEDBACK_TICKS,
    CATALOGUE_HOLD_TICKS,
    CHARGER_CHARGE_TICKS,
    CHARGER_DASH_DAMAGE,
    CHARGER_DASH_RANGE,
    CHARGER_DASH_SPEED,
    CHARGER_MAX_HEALTH,
    CHARGER_RADIUS,
    CHARGER_REST_TICKS,
    CHARGER_SPEED,
    CHARGER_STUN_TICKS,
    CRAWLER_ATTACK_DAMAGE,
    CRAWLER_ATTACK_INTERVAL_TICKS,
    CRAWLER_MAX_HEALTH,
    CRAWLER_RADIUS,
    CRAWLER_SPAWN_INTERVAL_TICKS,
    CRAWLER_SPEED,
    CRAWLER_WARNING_TICKS,
    DEFAULT_ENGINEER_WEAPON,
    DEFAULT_GUARD_WEAPON,
    ENGINEER_ATTACK_COOLDOWN_TICKS,
    ENGINEER_ULTIMATE_COOLDOWN_TICKS,
    ENGINEER_ULTIMATE_DAMAGE,
    ENGINEER_ULTIMATE_RADIUS,
    ENGINEER_WEAPON_KINDS,
    ENGINEER_MAX_HEALTH,
    ENGINEER_PROJECTILE_DAMAGE,
    ENGINEER_PROJECTILE_SPEED,
    ENGINEER_RADIUS,
    ENGINEER_SPAWN,
    ENGINEER_SPEED,
    FIELD_HEIGHT,
    FIELD_WIDTH,
    FIXED_DT,
    FIXED_FPS,
    GUARD_ATTACK_HALF_ANGLE_DEGREES,
    GUARD_ATTACK_RANGE,
    GUARD_MAX_HEALTH,
    GUARD_RADIUS,
    GUARD_SPAWN,
    GUARD_SPEED,
    GENERATOR_MAX_HEALTH,
    GENERATOR_POSITION,
    GENERATOR_RADIUS,
    GENERATOR_REPAIR_RANGE,
    DOWNED_DURATION_TICKS,
    HEX_FIRE_DURATION_TICKS,
    HEX_INDEX,
    HEX_KILL_THRESHOLD,
    HEX_KINDS,
    HEX_LIGHTNING_RADIUS,
    HEX_LIGHTNING_TARGETS,
    HEX_MAX_LEVEL,
    HEX_OFFER_COUNT,
    HEX_POISON_DURATION_TICKS,
    GUARD_SHIELD_COOLDOWN_TICKS,
    GUARD_SHIELD_DURATION_TICKS,
    GUARD_SHIELD_SPEED_MULTIPLIER,
    GUARD_SLASH_EFFECT_TICKS,
    GUARD_ULTIMATE_COOLDOWN_TICKS,
    GUARD_ULTIMATE_DAMAGE,
    GUARD_ULTIMATE_RADIUS,
    GUARD_WEAPON_KINDS,
    INITIAL_FACING,
    REVIVE_INVULNERABLE_TICKS,
    REVIVE_HEALTH_FRACTION,
    REVIVE_RANGE,
    REVIVE_TICKS,
    TURRET_ATTACK_DAMAGE,
    TURRET_ATTACK_INTERVAL_TICKS,
    TURRET_MAX_HEALTH,
    TURRET_PLACEMENT_FEEDBACK_TICKS,
    TURRET_RANGE,
    TURRET_RADIUS,
    TURRET_REPAIR_RANGE,
    TURRET_SHOT_EFFECT_TICKS,
    UPGRADE_INDEX,
    UPGRADE_KINDS,
    UPGRADE_MAX_LEVEL,
    UPGRADES_BY_KIND,
    UpgradeKind,
    UpgradeOwner,
    WAVE_COUNT,
    WEAPONS_BY_KIND,
    HexKind,
    boss_attack_interval_ticks,
    boss_damage,
    boss_max_health,
    boss_radius,
    boss_spawn_point,
    boss_speed,
    bloater_spawn_point,
    charger_spawn_point,
    crawler_spawn_point,
    engineer_projectile_range,
    engineer_weapon_cooldown_ticks,
    engineer_weapon_damage,
    engineer_weapon_range,
    generator_max_health,
    generator_regen_per_tick,
    guard_attack_cooldown_ticks,
    guard_shield_duration_ticks,
    guard_slash_damage,
    guard_weapon_cooldown_ticks,
    guard_weapon_damage,
    guard_weapon_reach,
    hex_crit_chance,
    hex_crit_multiplier,
    hex_fire_dps,
    hex_giant_projectile_radius,
    hex_lightning_chance,
    hex_lightning_damage,
    hex_poison_dps,
    hex_poison_slow,
    hex_power_multiplier,
    hex_tier_weights,
    hex_vitality_bonus,
    repair_hp_per_tick,
    scrap_reward,
    turret_cap,
    turret_attack_damage,
    turret_attack_interval_ticks,
    turret_range,
    wave_spawn_plan,
)
from .events import (
    BloaterExploded,
    BossAppeared,
    BossSlam,
    CatalogueClosed,
    CatalogueOpened,
    EnemyDefeated,
    EngineerUltimateUsed,
    GameEvent,
    GameLost,
    GameWon,
    GeneratorDamaged,
    GuardUltimateUsed,
    GuardSlashed,
    HexChoiceOpened,
    HexChoiceSkipped,
    HexChosen,
    IntermissionStarted,
    PlayerDamaged,
    PlayerDowned,
    PlayerReadyToggled,
    PlayerRevived,
    PulseFired,
    PulseHit,
    RepairStarted,
    RepairStopped,
    ShieldBlocked,
    TurretDamaged,
    TurretDestroyed,
    TurretFired,
    TurretPlaced,
    TurretPlacementRejected,
    TurretRestored,
    UpgradePurchased,
    UpgradePurchaseRejected,
    WaveStarted,
)
from .geometry import Vec2, clip_segment_to_field, segment_circle_entry
from .input import InputFrame, PlayerInput
from .snapshot import (
    CatalogueFailure,
    CatalogueFeedback,
    EffectKind,
    EffectSnapshot,
    EnemyKind,
    EnemyMode,
    EnemySnapshot,
    EnemyTargetKind,
    GameSnapshot,
    GeneratorSnapshot,
    HexChoiceSnapshot,
    HexOfferSnapshot,
    Phase,
    PlacementFailure,
    PlacementFeedback,
    PlayerSnapshot,
    ProjectileSnapshot,
    RepairChannelSnapshot,
    RepairTargetKind,
    Role,
    SlashEffectSnapshot,
    SpawnWarning,
    TurretSnapshot,
    TurretShotSnapshot,
)


_RNG_MASK = (1 << 64) - 1
_RNG_MULTIPLIER = 6364136223846793005
_RNG_INCREMENT = 1442695040888963407


def _rng_next(state: int) -> tuple[int, int]:
    """Advance the deterministic 64-bit LCG and return a 32-bit value."""
    state = (state * _RNG_MULTIPLIER + _RNG_INCREMENT) & _RNG_MASK
    return state, state >> 32


def _rng_mix(state: int, *values: int) -> int:
    """Fold tick and kill counts into the state so runs diverge naturally."""
    mixed = state & _RNG_MASK
    for index, value in enumerate(values):
        mixed ^= (value * (0x9E3779B97F4A7C15 + index)) & _RNG_MASK
        mixed = (mixed * _RNG_MULTIPLIER + _RNG_INCREMENT) & _RNG_MASK
    return mixed


def _rng_roll(state: int, chance: float) -> tuple[int, bool]:
    if chance <= 0.0:
        return state, False
    state, value = _rng_next(state)
    return state, value < chance * float(1 << 32)


def _roll_chance(snapshot: GameSnapshot, chance: float) -> tuple[GameSnapshot, bool]:
    if chance <= 0.0:
        return snapshot, False
    state, hit = _rng_roll(snapshot.rng_state, chance)
    return replace(snapshot, rng_state=state), hit


def _roll_hex_offers(
    snapshot: GameSnapshot,
) -> tuple[GameSnapshot, tuple[HexOfferSnapshot, ...]]:
    """Roll up to three distinct Hex offers; Luck shifts the tier weights."""
    luck = snapshot.hex_level(HexKind.LUCK)
    state = _rng_mix(snapshot.rng_state, snapshot.tick + 1, snapshot.kills)
    pool = [
        kind
        for kind in HEX_KINDS
        if snapshot.hex_level(kind) < HEX_MAX_LEVEL
        and (
            kind is not HexKind.CRIT_DAMAGE
            or snapshot.hex_level(HexKind.CRIT_CHANCE) > 0
        )
    ]
    weights = hex_tier_weights(luck)
    offers: list[HexOfferSnapshot] = []
    while pool and len(offers) < HEX_OFFER_COUNT:
        state, value = _rng_next(state)
        kind = pool.pop(value % len(pool))
        state, roll = _rng_next(state)
        bucket = roll % 100
        if bucket < weights[0]:
            tier = 1
        elif bucket < weights[0] + weights[1]:
            tier = 2
        else:
            tier = 3
        current = snapshot.hex_level(kind)
        level = min(HEX_MAX_LEVEL, max(tier, current + 1))
        offers.append(HexOfferSnapshot(kind=kind, level=level))
    return replace(snapshot, rng_state=state), tuple(offers)


def _raise_player_max_health(player: PlayerSnapshot, bonus: int) -> PlayerSnapshot:
    new_max = player.max_health + bonus
    if player.downed:
        new_health = player.health
    else:
        new_health = min(new_max, player.health + bonus)
    return replace(player, max_health=new_max, health=new_health)


def _apply_hex_offer(
    snapshot: GameSnapshot, offer: HexOfferSnapshot
) -> tuple[GameSnapshot, int]:
    """Apply one picked Hex and return the snapshot plus its resulting level."""
    levels = list(snapshot.hex_levels)
    index = HEX_INDEX[offer.kind]
    old_level = levels[index]
    new_level = max(old_level, min(offer.level, HEX_MAX_LEVEL))
    levels[index] = new_level
    snapshot = replace(
        snapshot,
        hex_levels=tuple(levels),
        hex_choice=None,
    )
    if offer.kind is HexKind.VITALITY and new_level > old_level:
        bonus = hex_vitality_bonus(new_level) - hex_vitality_bonus(old_level)
        snapshot = replace(
            snapshot,
            guard=_raise_player_max_health(snapshot.guard, bonus),
            engineer=_raise_player_max_health(snapshot.engineer, bonus),
        )
    return snapshot, new_level


def _advance_hex_choice(
    snapshot: GameSnapshot,
    frame: InputFrame,
    events: list[GameEvent],
) -> GameSnapshot:
    """Move the highlight, confirm an offer, or skip the pending choice."""
    choice = snapshot.hex_choice
    if choice is None or not choice.offers:
        return replace(snapshot, hex_choice=None)
    count = len(choice.offers)
    highlight = choice.highlight % count
    if frame.hex_select is not None and 0 <= frame.hex_select < count:
        highlight = frame.hex_select
    if frame.menu_previous_pressed:
        highlight = (highlight - 1) % count
    if frame.menu_next_pressed:
        highlight = (highlight + 1) % count
    if highlight != choice.highlight:
        choice = replace(choice, highlight=highlight)
        snapshot = replace(snapshot, hex_choice=choice)
    if frame.cancel_pressed:
        events.append(HexChoiceSkipped())
        return replace(snapshot, hex_choice=None)
    # Space and Enter are the two players' combat / ready keys.  They must not
    # turn a mid-fight Hex prompt into an accidental choice, so confirmation
    # has its own F-key / on-screen-button edge.
    if frame.hex_confirm_pressed:
        offer = choice.offers[highlight]
        snapshot, level = _apply_hex_offer(snapshot, offer)
        events.append(HexChosen(offer.kind, level))
    return snapshot


def _maybe_open_hex_choice(
    snapshot: GameSnapshot, events: list[GameEvent]
) -> GameSnapshot:
    """Open one choice whenever the shared kill count reaches the next 25."""
    if snapshot.phase not in (Phase.PLAYING, Phase.INTERMISSION):
        return snapshot
    if snapshot.hex_choice is not None:
        return snapshot
    while snapshot.kills // HEX_KILL_THRESHOLD > snapshot.hex_offers_given:
        snapshot = replace(
            snapshot,
            hex_offers_given=snapshot.hex_offers_given + 1,
        )
        snapshot, offers = _roll_hex_offers(snapshot)
        if offers:
            snapshot = replace(
                snapshot,
                hex_choice=HexChoiceSnapshot(offers=offers, highlight=0),
            )
            events.append(HexChoiceOpened(offers))
            break
    return snapshot


def _clamp_to_field(position: Vec2, radius: float) -> Vec2:
    max_x = FIELD_WIDTH - radius
    max_y = FIELD_HEIGHT - radius
    return Vec2(
        x=min(max(position.x, radius), max_x),
        y=min(max(position.y, radius), max_y),
    )


def _move_player(player: PlayerSnapshot, move: Vec2, speed: float) -> PlayerSnapshot:
    """Move one player for one fixed step, keeping their facing when idle."""
    direction = move.normalized()
    if direction.x == 0.0 and direction.y == 0.0:
        return player
    position = player.position + direction * (speed * FIXED_DT)
    position = _clamp_to_field(position, player.radius)
    return replace(player, position=position, facing=direction)


def _tick_cooldown(player: PlayerSnapshot) -> PlayerSnapshot:
    return replace(
        player, attack_cooldown_ticks=max(0, player.attack_cooldown_ticks - 1)
    )


def _regenerate_generator(snapshot: GameSnapshot) -> GameSnapshot:
    """Apply the generator's passive regen at the start of a simulation step."""
    level = snapshot.upgrade_level(UpgradeKind.GENERATOR_REGEN)
    if level == 0:
        return snapshot
    generator = snapshot.generator
    if generator.health <= 0.0 or generator.health >= generator.max_health:
        return snapshot
    health = min(
        float(generator.max_health),
        generator.health + generator_regen_per_tick(level),
    )
    return replace(snapshot, generator=replace(generator, health=health))


def _revive_channelers(
    snapshot: GameSnapshot, frame: InputFrame
) -> set[Role]:
    channelers: set[Role] = set()
    guard = snapshot.guard
    engineer = snapshot.engineer
    if (
        not guard.downed
        and engineer.downed
        and engineer.downed_remaining_ticks > 0
        and frame.guard.interact_held
        and frame.guard.move.normalized().length() == 0.0
        and (guard.position - engineer.position).length() <= REVIVE_RANGE
    ):
        channelers.add(Role.GUARD)
    if (
        not engineer.downed
        and guard.downed
        and guard.downed_remaining_ticks > 0
        and frame.engineer.interact_held
        and frame.engineer.move.normalized().length() == 0.0
        and (engineer.position - guard.position).length() <= REVIVE_RANGE
    ):
        channelers.add(Role.ENGINEER)
    return channelers


def _advance_player(
    player: PlayerSnapshot,
    player_input,
    *,
    channeling: bool,
    shield_duration_ticks: int = GUARD_SHIELD_DURATION_TICKS,
) -> PlayerSnapshot:
    is_guard = player.role is Role.GUARD
    attack_cooldown = max(0, player.attack_cooldown_ticks - 1)
    shield_cooldown = max(0, player.shield_cooldown_ticks - 1)
    invulnerable = max(0, player.invulnerable_ticks - 1)
    ultimate_cooldown = max(0, player.ultimate_cooldown_ticks - 1)

    if player.downed:
        return replace(
            player,
            attack_cooldown_ticks=attack_cooldown,
            shield_cooldown_ticks=shield_cooldown,
            invulnerable_ticks=invulnerable,
            ultimate_cooldown_ticks=ultimate_cooldown,
            downed_remaining_ticks=max(0, player.downed_remaining_ticks - 1),
            shield_active=False,
            shield_remaining_ticks=0,
            repair_channel=None,
        )

    shield_active = False
    shield_remaining = 0
    if is_guard:
        shield_held = player_input.shield_held and not channeling
        if player.shield_active:
            if not shield_held:
                shield_cooldown = GUARD_SHIELD_COOLDOWN_TICKS
            else:
                shield_remaining = player.shield_remaining_ticks - 1
                if shield_remaining > 0:
                    shield_active = True
                else:
                    shield_remaining = 0
                    shield_cooldown = GUARD_SHIELD_COOLDOWN_TICKS
        elif shield_held and shield_cooldown == 0:
            shield_active = True
            shield_remaining = shield_duration_ticks

    speed = ENGINEER_SPEED
    if is_guard:
        speed = GUARD_SPEED
        if shield_active:
            speed *= GUARD_SHIELD_SPEED_MULTIPLIER

    moved = player
    if not channeling:
        moved = _move_player(player, player_input.move, speed)

    return replace(
        moved,
        attack_cooldown_ticks=attack_cooldown,
        shield_active=shield_active,
        shield_remaining_ticks=shield_remaining,
        shield_cooldown_ticks=shield_cooldown,
        invulnerable_ticks=invulnerable,
        ultimate_cooldown_ticks=ultimate_cooldown,
    )


def _advance_players(
    snapshot: GameSnapshot,
    frame: InputFrame,
    anchored_roles: set[Role],
) -> tuple[PlayerSnapshot, PlayerSnapshot]:
    shield_duration = guard_shield_duration_ticks(
        snapshot.upgrade_level(UpgradeKind.GUARD_SHIELD_DURATION)
    )
    return (
        _advance_player(
            snapshot.guard,
            frame.guard,
            channeling=Role.GUARD in anchored_roles,
            shield_duration_ticks=shield_duration,
        ),
        _advance_player(
            snapshot.engineer,
            frame.engineer,
            channeling=Role.ENGINEER in anchored_roles,
            shield_duration_ticks=shield_duration,
        ),
    )


def _idle_frame(frame: InputFrame) -> InputFrame:
    """Neutral player input used while the catalogue holds their attention."""
    return InputFrame(guard=PlayerInput(shield_held=frame.guard.shield_held))


def _advance_world(
    snapshot: GameSnapshot, frame: InputFrame
) -> tuple[GameSnapshot, list[GameEvent]]:
    """Advance active play by one fixed 1/60 second step."""
    events: list[GameEvent] = []
    if snapshot.hex_choice is not None:
        # A Hex choice freezes the whole simulation until it is resolved.
        return _advance_hex_choice(snapshot, frame, events), events
    snapshot = _tick_slash_effect(snapshot)
    snapshot = _tick_turret_shots(snapshot)
    snapshot = _tick_effects(snapshot)
    snapshot = _tick_catalogue_feedback(snapshot)

    if snapshot.catalogue_open:
        # The catalogue takes the players' input, not the night: the wave
        # keeps running while they browse.
        snapshot = _advance_open_catalogue(snapshot, frame, events)
        snapshot = _advance_world_tick(
            snapshot, _idle_frame(frame), events, allow_repair=False
        )
        return snapshot, events

    snapshot, hold_events, opened = _advance_catalogue_hold(snapshot, frame)
    events.extend(hold_events)
    if opened:
        snapshot = _advance_world_tick(
            snapshot, _idle_frame(frame), events, allow_repair=False
        )
        return snapshot, events

    snapshot = _advance_world_tick(
        snapshot,
        frame,
        events,
        allow_repair=snapshot.engineer_long_press,
    )
    return snapshot, events


def _advance_world_tick(
    snapshot: GameSnapshot,
    frame: InputFrame,
    events: list[GameEvent],
    *,
    allow_repair: bool,
) -> GameSnapshot:
    anchored_roles, repair_target = _resolve_channels(
        snapshot, frame, allow_repair=allow_repair
    )
    guard, engineer = _advance_players(snapshot, frame, anchored_roles)
    snapshot = replace(
        snapshot,
        tick=snapshot.tick + 1,
        guard=guard,
        engineer=engineer,
    )
    snapshot = _select_weapons(snapshot, frame)
    snapshot = _advance_ultimates(snapshot, frame, events)
    snapshot = _regenerate_generator(snapshot)
    snapshot = _advance_wave_spawns(snapshot)
    snapshot = _advance_dots(snapshot, events)
    snapshot = _advance_placement(snapshot, frame, anchored_roles, events)
    snapshot, attack_events = _guard_attack(
        snapshot,
        (frame.guard.attack_held or frame.guard.attack_pressed)
        and Role.GUARD not in anchored_roles,
    )
    events.extend(attack_events)
    snapshot, pulse_events = _engineer_attack(
        snapshot,
        (frame.engineer.attack_held or frame.engineer.attack_pressed)
        and Role.ENGINEER not in anchored_roles,
    )
    events.extend(pulse_events)
    snapshot, projectile_events = _advance_projectiles(snapshot)
    events.extend(projectile_events)
    snapshot = _advance_turrets(snapshot, events)
    hit_roles: set[Role] = set()
    snapshot = _advance_enemies(snapshot, events, hit_roles)
    snapshot = _maybe_spawn_boss(snapshot, events)
    snapshot = _advance_revive(snapshot, anchored_roles, hit_roles, events)
    snapshot = _advance_repair(snapshot, repair_target, events)
    snapshot = _append_event_effects(snapshot, events)
    snapshot, outcome_events = _resolve_outcome(snapshot)
    events.extend(outcome_events)
    new_kills = sum(
        1 for event in events if isinstance(event, EnemyDefeated)
    )
    if new_kills:
        snapshot = replace(snapshot, kills=snapshot.kills + new_kills)
    snapshot = _maybe_open_hex_choice(snapshot, events)
    return snapshot


def _begin_wave(snapshot: GameSnapshot, wave: int) -> GameSnapshot:
    plan = wave_spawn_plan(wave)
    first_kind = plan[0]
    warning = SpawnWarning(
        warning_id=snapshot.next_warning_id,
        position=_spawn_point(first_kind, wave, 0),
        remaining_ticks=CRAWLER_WARNING_TICKS,
        kind=first_kind,
    )
    return replace(
        snapshot,
        phase=Phase.PLAYING,
        wave=wave,
        enemies=(),
        boss=None,
        boss_pending=True,
        projectiles=(),
        spawn_warnings=(warning,),
        spawn_queue=plan[1:],
        spawn_timer_ticks=CRAWLER_SPAWN_INTERVAL_TICKS,
        next_spawn_index=1,
        next_warning_id=snapshot.next_warning_id + 1,
        guard=replace(snapshot.guard, ready=False),
        engineer=replace(snapshot.engineer, ready=False),
        paused_from=None,
        catalogue_open=False,
        catalogue_feedback=None,
        engineer_hold_ticks=0,
        engineer_long_press=False,
        engineer_hold_consumed=False,
        guard_hold_ticks=0,
        guard_long_press=False,
        guard_hold_consumed=False,
    )


def _spawn_point(kind: EnemyKind, wave: int, spawn_index: int) -> Vec2:
    if kind is EnemyKind.CHARGER:
        return charger_spawn_point(wave, spawn_index)
    if kind is EnemyKind.BLOATER:
        return bloater_spawn_point(wave, spawn_index)
    return crawler_spawn_point(wave, spawn_index)


def _enemy_from_warning(warning: SpawnWarning, enemy_id: int) -> EnemySnapshot:
    if warning.kind is EnemyKind.CHARGER:
        return EnemySnapshot(
            enemy_id=enemy_id,
            kind=EnemyKind.CHARGER,
            position=warning.position,
            radius=CHARGER_RADIUS,
            health=CHARGER_MAX_HEALTH,
            max_health=CHARGER_MAX_HEALTH,
        )
    if warning.kind is EnemyKind.BLOATER:
        return EnemySnapshot(
            enemy_id=enemy_id,
            kind=EnemyKind.BLOATER,
            position=warning.position,
            radius=BLOATER_RADIUS,
            health=BLOATER_MAX_HEALTH,
            max_health=BLOATER_MAX_HEALTH,
        )
    return EnemySnapshot(
        enemy_id=enemy_id,
        kind=EnemyKind.CRAWLER,
        position=warning.position,
        radius=CRAWLER_RADIUS,
        health=CRAWLER_MAX_HEALTH,
        max_health=CRAWLER_MAX_HEALTH,
    )


def _tick_placement_feedback(snapshot: GameSnapshot) -> GameSnapshot:
    feedback = snapshot.placement_feedback
    if feedback is None:
        return snapshot
    remaining = feedback.remaining_ticks - 1
    if remaining <= 0:
        return replace(snapshot, placement_feedback=None)
    return replace(
        snapshot,
        placement_feedback=replace(feedback, remaining_ticks=remaining),
    )


def _tick_slash_effect(snapshot: GameSnapshot) -> GameSnapshot:
    effect = snapshot.slash_effect
    if effect is None:
        return snapshot
    remaining = effect.remaining_ticks - 1
    if remaining <= 0:
        return replace(snapshot, slash_effect=None)
    return replace(
        snapshot, slash_effect=replace(effect, remaining_ticks=remaining)
    )


def _tick_turret_shots(snapshot: GameSnapshot) -> GameSnapshot:
    if not snapshot.turret_shots:
        return snapshot
    shots: list[TurretShotSnapshot] = []
    for shot in snapshot.turret_shots:
        remaining = shot.remaining_ticks - 1
        if remaining > 0:
            shots.append(replace(shot, remaining_ticks=remaining))
    return replace(snapshot, turret_shots=tuple(shots))


def _tick_effects(snapshot: GameSnapshot) -> GameSnapshot:
    if not snapshot.effects:
        return snapshot
    effects: list[EffectSnapshot] = []
    for effect in snapshot.effects:
        remaining = effect.remaining_ticks - 1
        if remaining > 0:
            effects.append(replace(effect, remaining_ticks=remaining))
    return replace(snapshot, effects=tuple(effects))


def _spawn_effect(
    snapshot: GameSnapshot,
    kind: EffectKind,
    position: Vec2,
    radius: float,
    ticks: int,
) -> GameSnapshot:
    effect = EffectSnapshot(
        kind=kind,
        position=position,
        radius=radius,
        remaining_ticks=ticks,
        max_ticks=ticks,
    )
    return replace(snapshot, effects=snapshot.effects + (effect,))


def _select_weapons(snapshot: GameSnapshot, frame: InputFrame) -> GameSnapshot:
    guard = snapshot.guard
    engineer = snapshot.engineer
    guard_choice = frame.guard.weapon_select
    if guard_choice is not None and 0 <= guard_choice < len(GUARD_WEAPON_KINDS):
        guard = replace(guard, weapon=GUARD_WEAPON_KINDS[guard_choice])
    engineer_choice = frame.engineer.weapon_select
    if engineer_choice is not None and 0 <= engineer_choice < len(
        ENGINEER_WEAPON_KINDS
    ):
        engineer = replace(
            engineer, weapon=ENGINEER_WEAPON_KINDS[engineer_choice]
        )
    return replace(snapshot, guard=guard, engineer=engineer)


def _damage_enemies_in_radius(
    snapshot: GameSnapshot,
    center: Vec2,
    radius: float,
    damage: float,
    events: list[GameEvent],
) -> GameSnapshot:
    enemies: list[EnemySnapshot] = []
    scrap = snapshot.scrap
    for enemy in snapshot.enemies:
        if (enemy.position - center).length() <= radius:
            damaged, reward = _hit_enemy(enemy, damage, events)
            scrap += reward
            if damaged is not None:
                enemies.append(damaged)
        else:
            enemies.append(enemy)
    boss = snapshot.boss
    if boss is not None and (boss.position - center).length() <= radius:
        damaged, reward = _hit_enemy(boss, damage, events)
        scrap += reward
        boss = damaged
    return replace(
        snapshot, enemies=tuple(enemies), boss=boss, scrap=scrap
    )


def _advance_ultimates(
    snapshot: GameSnapshot,
    frame: InputFrame,
    events: list[GameEvent],
) -> GameSnapshot:
    guard = snapshot.guard
    if (
        frame.guard.ultimate_pressed
        and guard.ultimate_cooldown_ticks == 0
        and not guard.downed
    ):
        center = guard.position
        snapshot = _damage_enemies_in_radius(
            snapshot,
            center,
            GUARD_ULTIMATE_RADIUS,
            GUARD_ULTIMATE_DAMAGE,
            events,
        )
        guard = replace(
            snapshot.guard,
            ultimate_cooldown_ticks=GUARD_ULTIMATE_COOLDOWN_TICKS,
        )
        snapshot = replace(snapshot, guard=guard)
        snapshot = _spawn_effect(
            snapshot,
            EffectKind.ULTIMATE_GUARD,
            center,
            GUARD_ULTIMATE_RADIUS,
            22,
        )
        events.append(GuardUltimateUsed(center))

    engineer = snapshot.engineer
    if (
        frame.engineer.ultimate_pressed
        and engineer.ultimate_cooldown_ticks == 0
        and not engineer.downed
    ):
        center = engineer.position
        snapshot = _damage_enemies_in_radius(
            snapshot,
            center,
            ENGINEER_ULTIMATE_RADIUS,
            ENGINEER_ULTIMATE_DAMAGE,
            events,
        )
        engineer = replace(
            snapshot.engineer,
            ultimate_cooldown_ticks=ENGINEER_ULTIMATE_COOLDOWN_TICKS,
        )
        snapshot = replace(snapshot, engineer=engineer)
        snapshot = _spawn_effect(
            snapshot,
            EffectKind.ULTIMATE_ENGINEER,
            center,
            ENGINEER_ULTIMATE_RADIUS,
            24,
        )
        events.append(EngineerUltimateUsed(center))
    return snapshot


def _maybe_spawn_boss(
    snapshot: GameSnapshot, events: list[GameEvent]
) -> GameSnapshot:
    if not snapshot.boss_pending or snapshot.boss is not None:
        return snapshot
    if snapshot.pending_spawns or snapshot.spawn_warnings or snapshot.enemies:
        return snapshot
    wave = snapshot.wave
    boss = EnemySnapshot(
        enemy_id=snapshot.next_enemy_id,
        kind=EnemyKind.BOSS,
        position=boss_spawn_point(wave),
        radius=boss_radius(wave),
        health=boss_max_health(wave),
        max_health=boss_max_health(wave),
        boss_wave=wave,
    )
    snapshot = replace(
        snapshot,
        boss=boss,
        boss_pending=False,
        next_enemy_id=snapshot.next_enemy_id + 1,
    )
    events.append(BossAppeared(wave, boss.position))
    return snapshot


def _append_event_effects(
    snapshot: GameSnapshot, events: list[GameEvent]
) -> GameSnapshot:
    extra: list[EffectSnapshot] = []
    for event in events:
        if isinstance(event, PulseHit):
            extra.append(
                EffectSnapshot(EffectKind.HIT, event.position, 26.0, 10, 10)
            )
        elif isinstance(event, EnemyDefeated):
            extra.append(
                EffectSnapshot(
                    EffectKind.DEATH, event.position, 34.0, 14, 14
                )
            )
        elif isinstance(event, BloaterExploded):
            extra.append(
                EffectSnapshot(
                    EffectKind.BLAST,
                    event.position,
                    BLOATER_EXPLOSION_RADIUS,
                    18,
                    18,
                )
            )
        elif isinstance(event, BossSlam):
            extra.append(
                EffectSnapshot(
                    EffectKind.BOSS_SLAM, event.position, 70.0, 16, 16
                )
            )
        elif isinstance(event, PlayerDamaged):
            extra.append(
                EffectSnapshot(
                    EffectKind.HIT,
                    snapshot.player(event.role).position,
                    28.0,
                    10,
                    10,
                )
            )
        elif isinstance(event, ShieldBlocked):
            extra.append(
                EffectSnapshot(
                    EffectKind.BLOCK,
                    snapshot.player(event.role).position,
                    44.0,
                    12,
                    12,
                )
            )
        elif isinstance(event, PlayerRevived):
            extra.append(
                EffectSnapshot(
                    EffectKind.REVIVE,
                    snapshot.player(event.role).position,
                    48.0,
                    18,
                    18,
                )
            )
        elif isinstance(event, PlayerDowned):
            extra.append(
                EffectSnapshot(
                    EffectKind.DEATH,
                    snapshot.player(event.role).position,
                    46.0,
                    16,
                    16,
                )
            )
        elif isinstance(event, GeneratorDamaged):
            extra.append(
                EffectSnapshot(
                    EffectKind.HIT,
                    snapshot.generator.position,
                    36.0,
                    10,
                    10,
                )
            )
        elif isinstance(event, TurretDamaged):
            turret = next(
                (
                    candidate
                    for candidate in snapshot.turrets
                    if candidate.turret_id == event.turret_id
                ),
                None,
            )
            if turret is not None:
                extra.append(
                    EffectSnapshot(
                        EffectKind.HIT, turret.position, 30.0, 10, 10
                    )
                )
        elif isinstance(event, TurretDestroyed):
            extra.append(
                EffectSnapshot(
                    EffectKind.DEATH, event.position, 36.0, 14, 14
                )
            )
        elif isinstance(event, TurretFired):
            extra.append(
                EffectSnapshot(
                    EffectKind.HIT, event.target_position, 22.0, 8, 8
                )
            )
    if not extra:
        return snapshot
    return replace(snapshot, effects=snapshot.effects + tuple(extra))


def _turret_position_is_legal(
    snapshot: GameSnapshot, position: Vec2
) -> bool:
    if not (
        position.x - TURRET_RADIUS >= 0.0
        and position.x + TURRET_RADIUS <= FIELD_WIDTH
        and position.y - TURRET_RADIUS >= 0.0
        and position.y + TURRET_RADIUS <= FIELD_HEIGHT
    ):
        return False
    generator = snapshot.generator
    if (
        position - generator.position
    ).length() < TURRET_RADIUS + generator.radius:
        return False
    for turret in snapshot.turrets:
        if (position - turret.position).length() < TURRET_RADIUS + turret.radius:
            return False
    return True


def _place_turret(
    snapshot: GameSnapshot,
    frame: InputFrame,
    anchored_roles: set[Role],
) -> tuple[GameSnapshot, list[GameEvent]]:
    if not frame.engineer.place_turret_pressed:
        return snapshot, []
    engineer = snapshot.engineer
    if engineer.downed or Role.ENGINEER in anchored_roles:
        return snapshot, []

    if len(snapshot.turrets) >= snapshot.turret_cap:
        failure = PlacementFailure.AT_CAP
    elif not _turret_position_is_legal(snapshot, engineer.position):
        failure = PlacementFailure.ILLEGAL_POSITION
    else:
        turret = TurretSnapshot(
            turret_id=snapshot.next_turret_id,
            position=engineer.position,
            radius=TURRET_RADIUS,
            health=float(TURRET_MAX_HEALTH),
            max_health=TURRET_MAX_HEALTH,
        )
        return (
            replace(
                snapshot,
                turrets=snapshot.turrets + (turret,),
                next_turret_id=snapshot.next_turret_id + 1,
                placement_feedback=None,
            ),
            [TurretPlaced(turret.turret_id, turret.position)],
        )

    return (
        replace(
            snapshot,
            placement_feedback=PlacementFeedback(
                failure=failure,
                remaining_ticks=TURRET_PLACEMENT_FEEDBACK_TICKS,
            ),
        ),
        [TurretPlacementRejected(failure)],
    )


def _advance_placement(
    snapshot: GameSnapshot,
    frame: InputFrame,
    anchored_roles: set[Role],
    events: list[GameEvent],
) -> GameSnapshot:
    snapshot = _tick_placement_feedback(snapshot)
    snapshot, placement_events = _place_turret(snapshot, frame, anchored_roles)
    events.extend(placement_events)
    return snapshot


class _RepairTarget(NamedTuple):
    kind: RepairTargetKind
    turret_id: int | None = None


def _nearest_damaged_facility(
    snapshot: GameSnapshot, position: Vec2
) -> _RepairTarget | None:
    candidates: list[tuple[float, int, _RepairTarget]] = []
    generator = snapshot.generator
    if generator.health < generator.max_health:
        distance = (position - generator.position).length()
        if distance <= GENERATOR_REPAIR_RANGE:
            candidates.append(
                (distance, 0, _RepairTarget(RepairTargetKind.GENERATOR))
            )
    for index, turret in enumerate(snapshot.turrets):
        if turret.health < turret.max_health:
            distance = (position - turret.position).length()
            if distance <= TURRET_REPAIR_RANGE:
                candidates.append(
                    (
                        distance,
                        index + 1,
                        _RepairTarget(RepairTargetKind.TURRET, turret.turret_id),
                    )
                )
    if not candidates:
        return None
    _, _, target = min(
        candidates, key=lambda candidate: (candidate[0], candidate[1])
    )
    return target


def _repair_target(
    snapshot: GameSnapshot,
    frame: InputFrame,
    revive_channelers: set[Role],
) -> _RepairTarget | None:
    engineer = snapshot.engineer
    if (
        engineer.downed
        or Role.ENGINEER in revive_channelers
        or not frame.engineer.interact_held
        or frame.engineer.move.normalized().length() != 0.0
    ):
        return None
    return _nearest_damaged_facility(snapshot, engineer.position)


def _resolve_channels(
    snapshot: GameSnapshot,
    frame: InputFrame,
    *,
    allow_repair: bool = True,
) -> tuple[set[Role], _RepairTarget | None]:
    """Roles that must hold still this step, plus the engineer's repair target."""
    revive_channelers = _revive_channelers(snapshot, frame)
    repair_target = (
        _repair_target(snapshot, frame, revive_channelers)
        if allow_repair
        else None
    )
    anchored_roles = set(revive_channelers)
    if repair_target is not None:
        anchored_roles.add(Role.ENGINEER)
    return anchored_roles, repair_target


def _advance_repair(
    snapshot: GameSnapshot,
    repair_target: _RepairTarget | None,
    events: list[GameEvent],
) -> GameSnapshot:
    engineer = snapshot.engineer
    previous = engineer.repair_channel
    repair_per_tick = repair_hp_per_tick(
        snapshot.upgrade_level(UpgradeKind.REPAIR_SPEED)
    )
    if engineer.downed or repair_target is None:
        if previous is not None:
            events.append(RepairStopped(previous.kind, previous.turret_id))
            return replace(
                snapshot,
                engineer=replace(engineer, repair_channel=None),
            )
        return snapshot

    kind = repair_target.kind
    turret_id = repair_target.turret_id
    if kind is RepairTargetKind.GENERATOR and snapshot.generator.health <= 0.0:
        if previous is not None:
            events.append(RepairStopped(previous.kind, previous.turret_id))
        return replace(
            snapshot,
            engineer=replace(engineer, repair_channel=None),
        )
    if (
        previous is None
        or previous.kind is not kind
        or previous.turret_id != turret_id
    ):
        if previous is not None:
            events.append(RepairStopped(previous.kind, previous.turret_id))
        events.append(RepairStarted(kind, turret_id))
        ticks = 1
    else:
        ticks = previous.ticks + 1

    if kind is RepairTargetKind.GENERATOR:
        generator = snapshot.generator
        health = min(
            float(generator.max_health),
            generator.health + repair_per_tick,
        )
        snapshot = replace(
            snapshot,
            generator=replace(generator, health=health),
        )
        completed = health >= generator.max_health
    else:
        turrets = list(snapshot.turrets)
        index = next(
            index
            for index, turret in enumerate(turrets)
            if turret.turret_id == turret_id
        )
        turret = turrets[index]
        health = min(
            float(turret.max_health),
            turret.health + repair_per_tick,
        )
        restored = turret.wreck and health >= turret.max_health
        turret = replace(
            turret,
            health=health,
            wreck=turret.wreck and not restored,
        )
        if restored:
            events.append(TurretRestored(turret.turret_id))
        turrets[index] = turret
        snapshot = replace(snapshot, turrets=tuple(turrets))
        completed = health >= turret.max_health

    if completed:
        events.append(RepairStopped(kind, turret_id))
        channel: RepairChannelSnapshot | None = None
    else:
        channel = RepairChannelSnapshot(
            kind=kind, turret_id=turret_id, ticks=ticks
        )
    return replace(
        snapshot,
        engineer=replace(snapshot.engineer, repair_channel=channel),
    )


def _advance_turrets(
    snapshot: GameSnapshot, events: list[GameEvent]
) -> GameSnapshot:
    if not snapshot.turrets:
        return snapshot
    enemies = list(snapshot.enemies)
    boss = snapshot.boss
    scrap = snapshot.scrap
    power_level = snapshot.upgrade_level(UpgradeKind.TURRET_POWER)
    damage = turret_attack_damage(power_level)
    reach = turret_range(power_level)
    interval = turret_attack_interval_ticks(power_level)
    turrets: list[TurretSnapshot] = []
    shots: list[TurretShotSnapshot] = list(snapshot.turret_shots)
    for turret in snapshot.turrets:
        cooldown = max(0, turret.attack_cooldown_ticks - 1)
        if not turret.wreck and cooldown == 0 and (enemies or boss is not None):
            target_index: int | None = None
            target_distance = math.inf
            for index, enemy in enumerate(enemies):
                distance = (enemy.position - turret.position).length()
                if distance <= reach and distance < target_distance:
                    target_index = index
                    target_distance = distance
            target_is_boss = False
            if (
                boss is not None
                and (boss.position - turret.position).length() < target_distance
                and (boss.position - turret.position).length() <= reach
            ):
                target_is_boss = True
            target = boss if target_is_boss else (
                enemies[target_index] if target_index is not None else None
            )
            if target is not None:
                events.append(
                    TurretFired(
                        turret.turret_id,
                        turret.position,
                        target.enemy_id,
                        target.position,
                    )
                )
                shots.append(
                    TurretShotSnapshot(
                        turret_id=turret.turret_id,
                        position=turret.position,
                        target_position=target.position,
                        remaining_ticks=TURRET_SHOT_EFFECT_TICKS,
                    )
                )
                damaged, reward = _hit_enemy(target, damage, events)
                scrap += reward
                if target_is_boss:
                    boss = damaged
                elif damaged is None:
                    enemies.pop(target_index)  # type: ignore[arg-type]
                else:
                    enemies[target_index] = damaged  # type: ignore[index]
                cooldown = interval
        turrets.append(replace(turret, attack_cooldown_ticks=cooldown))
    return replace(
        snapshot,
        turrets=tuple(turrets),
        enemies=tuple(enemies),
        boss=boss,
        scrap=scrap,
        turret_shots=tuple(shots),
    )


def _damage_turret(
    turret: TurretSnapshot,
    damage: int,
    events: list[GameEvent],
) -> TurretSnapshot:
    if turret.wreck:
        return turret
    health = max(0.0, turret.health - damage)
    events.append(TurretDamaged(turret.turret_id, damage, health))
    if health <= 0.0:
        events.append(TurretDestroyed(turret.turret_id, turret.position))
        return replace(turret, health=0.0, wreck=True)
    return replace(turret, health=health)


def _damage_generator(
    generator: GeneratorSnapshot,
    damage: int,
    events: list[GameEvent],
) -> GeneratorSnapshot:
    health = max(0.0, generator.health - damage)
    events.append(GeneratorDamaged(damage, health))
    return replace(generator, health=health)


def _tick_catalogue_feedback(snapshot: GameSnapshot) -> GameSnapshot:
    feedback = snapshot.catalogue_feedback
    if feedback is None:
        return snapshot
    remaining = feedback.remaining_ticks - 1
    if remaining <= 0:
        return replace(snapshot, catalogue_feedback=None)
    return replace(
        snapshot,
        catalogue_feedback=replace(feedback, remaining_ticks=remaining),
    )


def _purchase_failure(
    snapshot: GameSnapshot, buyer: Role, kind: UpgradeKind
) -> CatalogueFailure | None:
    if snapshot.phase is not Phase.INTERMISSION:
        return CatalogueFailure.NOT_INTERMISSION
    definition = UPGRADES_BY_KIND[kind]
    level = snapshot.upgrade_level(kind)
    # Buying always targets the next level, so a level cannot be skipped.
    if level >= UPGRADE_MAX_LEVEL:
        return CatalogueFailure.MAX_LEVEL
    if snapshot.scrap < definition.prices[level]:
        return CatalogueFailure.INSUFFICIENT_SCRAP
    return None


def _attempt_purchase(
    snapshot: GameSnapshot,
    buyer: Role,
    kind: UpgradeKind,
    events: list[GameEvent],
) -> GameSnapshot:
    definition = UPGRADES_BY_KIND[kind]
    level = snapshot.upgrade_level(kind)
    failure = _purchase_failure(snapshot, buyer, kind)
    if failure is not None:
        events.append(UpgradePurchaseRejected(kind, failure, buyer))
        return replace(
            snapshot,
            catalogue_feedback=CatalogueFeedback(
                failure=failure,
                remaining_ticks=CATALOGUE_FEEDBACK_TICKS,
            ),
        )

    new_level = level + 1
    cost = definition.prices[level]
    levels = list(snapshot.upgrade_levels)
    levels[UPGRADE_INDEX[kind]] = new_level
    snapshot = replace(
        snapshot,
        scrap=snapshot.scrap - cost,
        upgrade_levels=tuple(levels),
        catalogue_feedback=None,
    )
    if kind is UpgradeKind.TURRET_CAP:
        snapshot = replace(snapshot, turret_cap=turret_cap(new_level))
    elif kind is UpgradeKind.GENERATOR_MAX_HEALTH:
        generator = snapshot.generator
        new_max_health = generator_max_health(new_level)
        snapshot = replace(
            snapshot,
            generator=replace(
                generator,
                max_health=new_max_health,
                health=generator.health
                + (new_max_health - generator.max_health),
            ),
        )
    events.append(UpgradePurchased(kind, new_level, cost, buyer))
    return snapshot


def _advance_one_hold(
    *,
    held: bool,
    pressed: bool,
    eligible: bool,
    hold_ticks: int,
    long_press: bool,
    consumed: bool,
) -> tuple[int, bool, bool, bool]:
    """Advance one player's E gesture.

    Returns ``(ticks, long_press, consumed, opened)``. Releasing a tap opens
    the catalogue; holding to the threshold is a channel gesture and never
    opens on release.
    """
    if not held:
        if (
            eligible
            and not consumed
            and (hold_ticks > 0 or pressed)
        ):
            return 0, False, False, True
        if hold_ticks or long_press or consumed:
            return 0, False, False, False
        return 0, False, False, False

    if consumed or long_press:
        return hold_ticks, long_press, consumed, False

    if not eligible:
        return 0, long_press, consumed, False

    if hold_ticks == 0:
        hold_ticks = 1
    else:
        hold_ticks += 1
    if hold_ticks >= CATALOGUE_HOLD_TICKS:
        return 0, True, consumed, False
    return hold_ticks, long_press, consumed, False


def _advance_catalogue_hold(
    snapshot: GameSnapshot, frame: InputFrame
) -> tuple[GameSnapshot, list[GameEvent], bool]:
    """Advance both players' E gestures.

    Either player can short-tap E to open the catalogue. Holding E for a
    quarter second is a channel gesture instead: repair for the engineer,
    revive for whoever is next to a downed teammate.
    """
    revive_channelers = _revive_channelers(snapshot, frame)

    guard_ticks, guard_long, guard_consumed, guard_opened = _advance_one_hold(
        held=frame.guard.interact_held,
        pressed=frame.guard.interact_pressed,
        eligible=not snapshot.guard.downed
        and Role.GUARD not in revive_channelers,
        hold_ticks=snapshot.guard_hold_ticks,
        long_press=snapshot.guard_long_press,
        consumed=snapshot.guard_hold_consumed,
    )
    (
        engineer_ticks,
        engineer_long,
        engineer_consumed,
        engineer_opened,
    ) = _advance_one_hold(
        held=frame.engineer.interact_held,
        pressed=frame.engineer.interact_pressed,
        eligible=not snapshot.engineer.downed
        and Role.ENGINEER not in revive_channelers,
        hold_ticks=snapshot.engineer_hold_ticks,
        long_press=snapshot.engineer_long_press,
        consumed=snapshot.engineer_hold_consumed,
    )

    snapshot = replace(
        snapshot,
        guard_hold_ticks=guard_ticks,
        guard_long_press=guard_long,
        guard_hold_consumed=guard_consumed,
        engineer_hold_ticks=engineer_ticks,
        engineer_long_press=engineer_long,
        engineer_hold_consumed=engineer_consumed,
    )
    if not (guard_opened or engineer_opened):
        return snapshot, [], False

    return (
        replace(
            snapshot,
            catalogue_open=True,
            catalogue_feedback=None,
            guard_hold_ticks=0,
            guard_long_press=False,
            guard_hold_consumed=False,
            engineer_hold_ticks=0,
            engineer_long_press=False,
            engineer_hold_consumed=False,
        ),
        [CatalogueOpened()],
        True,
    )


def _advance_open_catalogue(
    snapshot: GameSnapshot,
    frame: InputFrame,
    events: list[GameEvent],
) -> GameSnapshot:
    close_requested = (
        frame.cancel_pressed
        or frame.engineer.interact_pressed
        or frame.guard.interact_pressed
        or frame.engineer.interact_held
        or frame.guard.interact_held
    )
    if close_requested:
        events.append(CatalogueClosed())
        e_consumed = bool(
            frame.engineer.interact_held
            or frame.guard.interact_held
            or frame.engineer.interact_pressed
            or frame.guard.interact_pressed
        )
        return replace(
            snapshot,
            catalogue_open=False,
            catalogue_feedback=None,
            guard_hold_ticks=0,
            engineer_hold_ticks=0,
            # The E press that closed the catalogue is consumed; a continued
            # hold must not be re-read as a repair request.
            guard_long_press=False,
            engineer_long_press=False,
            guard_hold_consumed=e_consumed,
            engineer_hold_consumed=e_consumed,
        )

    delta = 0
    if frame.menu_previous_pressed:
        delta -= 1
    if frame.menu_next_pressed:
        delta += 1
    if delta:
        index = UPGRADE_INDEX[snapshot.catalogue_highlight]
        new_index = (index + delta) % len(UPGRADE_KINDS)
        if new_index != index:
            snapshot = replace(
                snapshot,
                catalogue_highlight=UPGRADE_KINDS[new_index],
                catalogue_feedback=None,
            )

    for role, player_input in (
        (Role.GUARD, frame.guard),
        (Role.ENGINEER, frame.engineer),
    ):
        if player_input.attack_pressed:
            snapshot = _attempt_purchase(
                snapshot,
                role,
                snapshot.catalogue_highlight,
                events,
            )
    return snapshot


def _advance_intermission_world(
    snapshot: GameSnapshot,
    frame: InputFrame,
    anchored_roles: set[Role],
    repair_target: _RepairTarget | None,
    events: list[GameEvent],
) -> GameSnapshot:
    snapshot = _tick_slash_effect(snapshot)
    snapshot = _tick_turret_shots(snapshot)
    snapshot = _tick_effects(snapshot)
    guard, engineer = _advance_players(snapshot, frame, anchored_roles)
    snapshot = replace(
        snapshot,
        tick=snapshot.tick + 1,
        guard=guard,
        engineer=engineer,
    )
    snapshot = _select_weapons(snapshot, frame)
    snapshot = _regenerate_generator(snapshot)
    snapshot = _advance_placement(snapshot, frame, anchored_roles, events)
    snapshot = _advance_turrets(snapshot, events)
    snapshot = _advance_repair(snapshot, repair_target, events)
    return snapshot


def _idle_intermission_tick(
    snapshot: GameSnapshot,
    events: list[GameEvent],
    *,
    guard_shield_held: bool,
) -> GameSnapshot:
    """Advance intermission time while the catalogue locks player actions."""
    idle_frame = InputFrame(
        guard=PlayerInput(shield_held=guard_shield_held)
    )
    return _advance_intermission_world(
        snapshot, idle_frame, set(), None, events
    )


def _advance_intermission(
    snapshot: GameSnapshot, frame: InputFrame
) -> tuple[GameSnapshot, list[GameEvent]]:
    events: list[GameEvent] = []
    if snapshot.hex_choice is not None:
        return _advance_hex_choice(snapshot, frame, events), events
    snapshot = _tick_catalogue_feedback(snapshot)

    if snapshot.catalogue_open:
        snapshot = _advance_open_catalogue(snapshot, frame, events)
        snapshot = _idle_intermission_tick(
            snapshot,
            events,
            guard_shield_held=frame.guard.shield_held,
        )
        return snapshot, events

    snapshot, hold_events, opened = _advance_catalogue_hold(snapshot, frame)
    events.extend(hold_events)
    if opened:
        snapshot = _idle_intermission_tick(
            snapshot,
            events,
            guard_shield_held=frame.guard.shield_held,
        )
        return snapshot, events

    # E first distinguishes a tap from a 0.25 s hold: repair cannot start
    # until the current press has reached the hold state.
    allow_repair = snapshot.engineer_long_press
    anchored_roles, repair_target = _resolve_channels(
        snapshot, frame, allow_repair=allow_repair
    )
    snapshot = _advance_intermission_world(
        snapshot, frame, anchored_roles, repair_target, events
    )

    guard_ready = snapshot.guard.ready
    engineer_ready = snapshot.engineer.ready
    if frame.guard.attack_pressed:
        guard_ready = not guard_ready
        events.append(PlayerReadyToggled(Role.GUARD, guard_ready))
    if frame.engineer.attack_pressed:
        engineer_ready = not engineer_ready
        events.append(PlayerReadyToggled(Role.ENGINEER, engineer_ready))

    snapshot = replace(
        snapshot,
        guard=replace(snapshot.guard, ready=guard_ready),
        engineer=replace(snapshot.engineer, ready=engineer_ready),
    )
    if guard_ready and engineer_ready:
        next_wave = snapshot.wave + 1
        snapshot = _begin_wave(snapshot, next_wave)
        events.append(WaveStarted(next_wave))
    return snapshot, events


def _wave_is_clear(snapshot: GameSnapshot) -> bool:
    return (
        snapshot.pending_spawns == 0
        and not snapshot.spawn_warnings
        and not snapshot.enemies
        and snapshot.boss is None
        and not snapshot.boss_pending
    )


def _advance_downed_player(
    player: PlayerSnapshot,
    other: PlayerSnapshot,
    rescuer_role: Role,
    anchored_roles: set[Role],
    hit_roles: set[Role],
    events: list[GameEvent],
) -> PlayerSnapshot:
    if not player.downed:
        return replace(player, revive_progress_ticks=0)
    if (
        other.downed
        or rescuer_role not in anchored_roles
        or rescuer_role in hit_roles
        or player.downed_remaining_ticks <= 0
    ):
        return replace(player, revive_progress_ticks=0)

    progress = player.revive_progress_ticks + 1
    if progress < REVIVE_TICKS:
        return replace(player, revive_progress_ticks=progress)

    events.append(PlayerRevived(player.role))
    return replace(
        player,
        health=int(player.max_health * REVIVE_HEALTH_FRACTION),
        downed=False,
        downed_remaining_ticks=0,
        revive_progress_ticks=0,
        invulnerable_ticks=REVIVE_INVULNERABLE_TICKS,
        shield_active=False,
        shield_remaining_ticks=0,
    )


def _advance_revive(
    snapshot: GameSnapshot,
    anchored_roles: set[Role],
    hit_roles: set[Role],
    events: list[GameEvent],
) -> GameSnapshot:
    guard = _advance_downed_player(
        snapshot.guard,
        snapshot.engineer,
        Role.ENGINEER,
        anchored_roles,
        hit_roles,
        events,
    )
    engineer = _advance_downed_player(
        snapshot.engineer,
        snapshot.guard,
        Role.GUARD,
        anchored_roles,
        hit_roles,
        events,
    )
    return replace(snapshot, guard=guard, engineer=engineer)


def _player_failure(snapshot: GameSnapshot) -> bool:
    if snapshot.guard.downed and snapshot.engineer.downed:
        return True
    return any(
        player.downed and player.downed_remaining_ticks <= 0
        for player in snapshot.players
    )


def _heal_player_for_intermission(player: PlayerSnapshot) -> PlayerSnapshot:
    return replace(
        player,
        health=player.max_health,
        downed=False,
        downed_remaining_ticks=0,
        revive_progress_ticks=0,
        invulnerable_ticks=0,
    )


def _resolve_outcome(
    snapshot: GameSnapshot,
) -> tuple[GameSnapshot, list[GameEvent]]:
    if snapshot.generator.health <= 0 or _player_failure(snapshot):
        snapshot, outcome_events = _end_repair_channel(snapshot)
        outcome_events.append(GameLost())
        return (
            replace(snapshot, phase=Phase.DEFEAT, projectiles=()),
            outcome_events,
        )
    if not _wave_is_clear(snapshot):
        return snapshot, []
    snapshot, outcome_events = _end_repair_channel(snapshot)
    if snapshot.wave >= WAVE_COUNT:
        outcome_events.append(GameWon())
        return (
            replace(
                snapshot,
                phase=Phase.VICTORY,
                projectiles=(),
                spawn_timer_ticks=0,
            ),
            outcome_events,
        )
    outcome_events.append(IntermissionStarted(snapshot.wave))
    return (
        replace(
            snapshot,
            phase=Phase.INTERMISSION,
            projectiles=(),
            spawn_timer_ticks=0,
            guard=_heal_player_for_intermission(snapshot.guard),
            engineer=_heal_player_for_intermission(snapshot.engineer),
        ),
        outcome_events,
    )


def _end_repair_channel(
    snapshot: GameSnapshot,
) -> tuple[GameSnapshot, list[GameEvent]]:
    """Clear an active repair when the step ends the current phase."""
    channel = snapshot.engineer.repair_channel
    if channel is None:
        return snapshot, []
    return replace(
        snapshot,
        engineer=replace(snapshot.engineer, repair_channel=None),
    ), [RepairStopped(channel.kind, channel.turret_id)]


def _apply_weapon_elements(
    enemy: EnemySnapshot, snapshot: GameSnapshot
) -> EnemySnapshot:
    """Refresh the weapon's burn and poison on a surviving target."""
    fire_level = snapshot.hex_level(HexKind.FIRE)
    poison_level = snapshot.hex_level(HexKind.POISON)
    if fire_level <= 0 and poison_level <= 0:
        return enemy
    changes: dict[str, int | float] = {}
    if fire_level > 0:
        changes["burn_remaining_ticks"] = HEX_FIRE_DURATION_TICKS
        changes["burn_dps"] = hex_fire_dps(fire_level)
    if poison_level > 0:
        changes["poison_remaining_ticks"] = HEX_POISON_DURATION_TICKS
        changes["poison_dps"] = hex_poison_dps(poison_level)
    return replace(enemy, **changes)


def _advance_enemy_dot(
    enemy: EnemySnapshot, events: list[GameEvent]
) -> tuple[EnemySnapshot | None, int]:
    """Tick burn and poison once; return the enemy and any scrap earned."""
    burn = enemy.burn_remaining_ticks
    poison = enemy.poison_remaining_ticks
    if burn <= 0 and poison <= 0:
        return enemy, 0
    damage = 0.0
    if burn > 0:
        damage += enemy.burn_dps / FIXED_FPS
        burn -= 1
    if poison > 0:
        damage += enemy.poison_dps / FIXED_FPS
        poison -= 1
    health = enemy.health - damage
    if health <= 0:
        events.append(EnemyDefeated(enemy.enemy_id, enemy.position))
        return None, scrap_reward(enemy.kind)
    return (
        replace(
            enemy,
            health=health,
            burn_remaining_ticks=burn,
            burn_dps=enemy.burn_dps if burn > 0 else 0.0,
            poison_remaining_ticks=poison,
            poison_dps=enemy.poison_dps if poison > 0 else 0.0,
        ),
        0,
    )


def _advance_dots(
    snapshot: GameSnapshot, events: list[GameEvent]
) -> GameSnapshot:
    if not snapshot.enemies and snapshot.boss is None:
        return snapshot
    enemies: list[EnemySnapshot] = []
    scrap = snapshot.scrap
    for enemy in snapshot.enemies:
        updated, reward = _advance_enemy_dot(enemy, events)
        scrap += reward
        if updated is not None:
            enemies.append(updated)
    boss = snapshot.boss
    if boss is not None:
        boss, reward = _advance_enemy_dot(boss, events)
        scrap += reward
    return replace(
        snapshot,
        enemies=tuple(enemies),
        boss=boss,
        scrap=scrap,
    )


def _apply_lightning_chain(
    enemies: list[EnemySnapshot],
    boss: EnemySnapshot | None,
    source_position: Vec2,
    exclude_id: int,
    exclude_boss: bool,
    damage: float,
    events: list[GameEvent],
) -> tuple[list[EnemySnapshot], EnemySnapshot | None, int, list[Vec2]]:
    """Strike up to two other enemies near a weapon hit with lightning."""
    candidates: list[tuple[float, int, int, bool]] = []
    for enemy in enemies:
        if enemy.enemy_id == exclude_id:
            continue
        distance = (enemy.position - source_position).length()
        if distance <= HEX_LIGHTNING_RADIUS + 1e-9:
            candidates.append((distance, 0, enemy.enemy_id, False))
    if boss is not None and not exclude_boss:
        distance = (boss.position - source_position).length()
        if distance <= HEX_LIGHTNING_RADIUS + 1e-9:
            candidates.append((distance, 1, boss.enemy_id, True))
    candidates.sort(key=lambda candidate: (candidate[0], candidate[1], candidate[2]))
    selected = candidates[:HEX_LIGHTNING_TARGETS]
    selected_ids = {candidate[2] for candidate in selected if not candidate[3]}
    selected_boss = any(candidate[3] for candidate in selected)
    if not selected:
        return enemies, boss, 0, []

    remaining: list[EnemySnapshot] = []
    scrap = 0
    hit_positions: list[Vec2] = []
    for enemy in enemies:
        if enemy.enemy_id in selected_ids:
            hit_positions.append(enemy.position)
            damaged, reward = _hit_enemy(enemy, damage, events)
            scrap += reward
            if damaged is not None:
                remaining.append(damaged)
        else:
            remaining.append(enemy)
    if selected_boss and boss is not None:
        hit_positions.append(boss.position)
        damaged, reward = _hit_enemy(boss, damage, events)
        scrap += reward
        boss = damaged
    return remaining, boss, scrap, hit_positions


def _damage_enemy(
    enemy: EnemySnapshot,
    damage: float,
    events: list[GameEvent],
) -> EnemySnapshot | None:
    health = enemy.health - damage
    if health > 0:
        return replace(enemy, health=health)
    events.append(EnemyDefeated(enemy.enemy_id, enemy.position))
    return None


def _hit_enemy(
    enemy: EnemySnapshot,
    damage: float,
    events: list[GameEvent],
) -> tuple[EnemySnapshot | None, int]:
    """Damage one enemy and return its new state plus any scrap it was worth."""
    damaged = _damage_enemy(enemy, damage, events)
    if damaged is None:
        return None, scrap_reward(enemy.kind)
    return damaged, 0


def _guard_attack(
    snapshot: GameSnapshot, attack_requested: bool
) -> tuple[GameSnapshot, list[GameEvent]]:
    guard = snapshot.guard
    if (
        not attack_requested
        or guard.attack_cooldown_ticks > 0
        or guard.downed
        or guard.shield_active
    ):
        return snapshot, []

    weapon = WEAPONS_BY_KIND[guard.weapon]
    guard = replace(
        guard,
        attack_cooldown_ticks=guard_weapon_cooldown_ticks(
            weapon,
            snapshot.upgrade_level(UpgradeKind.GUARD_ATTACK_SPEED),
            snapshot.hex_level(HexKind.HASTE),
        ),
    )
    events: list[GameEvent] = [GuardSlashed(guard.position, guard.facing)]
    facing = guard.facing.normalized()
    reach = guard_weapon_reach(weapon, snapshot.hex_level(HexKind.GIANT))
    snapshot = replace(
        snapshot,
        slash_effect=SlashEffectSnapshot(
            position=guard.position,
            facing=facing,
            remaining_ticks=GUARD_SLASH_EFFECT_TICKS,
            weapon=weapon.kind,
            reach=reach,
        ),
    )
    minimum_dot = math.cos(math.radians(weapon.half_angle_degrees))
    target_ids: set[int] = set()
    slash_damage = guard_weapon_damage(
        weapon, snapshot.upgrade_level(UpgradeKind.GUARD_DAMAGE)
    ) * hex_power_multiplier(snapshot.hex_level(HexKind.POWER))
    crit = False
    crit_chance = hex_crit_chance(snapshot.hex_level(HexKind.CRIT_CHANCE))
    if crit_chance > 0.0:
        snapshot, crit = _roll_chance(snapshot, crit_chance)
    if crit:
        slash_damage *= hex_crit_multiplier(
            snapshot.hex_level(HexKind.CRIT_DAMAGE)
        )
    lightning_level = snapshot.hex_level(HexKind.LIGHTNING)
    lightning_chance = hex_lightning_chance(lightning_level)
    lightning_damage = hex_lightning_damage(lightning_level)
    rng_state = snapshot.rng_state

    for enemy in snapshot.enemies:
        offset = enemy.position - guard.position
        distance = offset.length()
        if distance > reach:
            continue
        if distance == 0.0 or facing.dot(offset.normalized()) >= minimum_dot - 1e-9:
            target_ids.add(enemy.enemy_id)

    boss = snapshot.boss
    if boss is not None:
        offset = boss.position - guard.position
        distance = offset.length()
        if distance <= reach and (
            distance == 0.0
            or facing.dot(offset.normalized()) >= minimum_dot - 1e-9
        ):
            target_ids.add(boss.enemy_id)

    enemies: list[EnemySnapshot] = []
    scrap = snapshot.scrap
    hit_positions: list[Vec2] = []
    lightning_triggers: list[tuple[Vec2, int, bool]] = []
    for enemy in snapshot.enemies:
        if enemy.enemy_id not in target_ids:
            enemies.append(enemy)
            continue
        hit_positions.append(enemy.position)
        damaged, reward = _hit_enemy(enemy, slash_damage, events)
        scrap += reward
        if damaged is not None:
            damaged = _apply_weapon_elements(damaged, snapshot)
            enemies.append(damaged)
        if lightning_chance > 0.0:
            rng_state, triggered = _rng_roll(rng_state, lightning_chance)
            if triggered:
                lightning_triggers.append((enemy.position, enemy.enemy_id, False))

    if boss is not None and boss.enemy_id in target_ids:
        hit_positions.append(boss.position)
        boss_position = boss.position
        boss_id = boss.enemy_id
        damaged, reward = _hit_enemy(boss, slash_damage, events)
        scrap += reward
        if damaged is not None:
            damaged = _apply_weapon_elements(damaged, snapshot)
        boss = damaged
        if lightning_chance > 0.0:
            rng_state, triggered = _rng_roll(rng_state, lightning_chance)
            if triggered:
                lightning_triggers.append((boss_position, boss_id, True))

    lightning_positions: list[Vec2] = []
    for source_position, source_id, source_is_boss in lightning_triggers:
        enemies, boss, reward, chain_positions = _apply_lightning_chain(
            enemies,
            boss,
            source_position,
            source_id,
            source_is_boss,
            lightning_damage,
            events,
        )
        scrap += reward
        lightning_positions.append(source_position)
        lightning_positions.extend(chain_positions)

    snapshot = replace(
        snapshot,
        guard=guard,
        enemies=tuple(enemies),
        boss=boss,
        scrap=scrap,
        rng_state=rng_state,
    )
    for position in hit_positions:
        snapshot = _spawn_effect(snapshot, EffectKind.HIT, position, 30.0, 10)
        if crit:
            snapshot = _spawn_effect(snapshot, EffectKind.CRIT, position, 44.0, 12)
    for position in lightning_positions:
        snapshot = _spawn_effect(
            snapshot, EffectKind.LIGHTNING, position, 30.0, 8
        )
    return snapshot, events


def _engineer_attack(
    snapshot: GameSnapshot, attack_requested: bool
) -> tuple[GameSnapshot, list[GameEvent]]:
    engineer = snapshot.engineer
    if (
        not attack_requested
        or engineer.attack_cooldown_ticks > 0
        or engineer.downed
    ):
        return snapshot, []

    weapon = WEAPONS_BY_KIND[engineer.weapon]
    engineer = replace(
        engineer,
        attack_cooldown_ticks=engineer_weapon_cooldown_ticks(
            weapon, snapshot.hex_level(HexKind.HASTE)
        ),
    )
    direction = engineer.facing.normalized()
    if direction.length() == 0.0:
        direction = Vec2(0.0, 1.0)
    reach = engineer_weapon_range(
        weapon, snapshot.upgrade_level(UpgradeKind.PULSE_RANGE)
    )
    projectile_radius = hex_giant_projectile_radius(
        snapshot.hex_level(HexKind.GIANT)
    )
    damage = engineer_weapon_damage(
        weapon, snapshot.hex_level(HexKind.POWER)
    )
    crit = False
    crit_chance = hex_crit_chance(snapshot.hex_level(HexKind.CRIT_CHANCE))
    if crit_chance > 0.0:
        snapshot, crit = _roll_chance(snapshot, crit_chance)
    base_angle = math.atan2(direction.y, direction.x)
    spread = math.radians(weapon.spread_degrees)
    projectiles: list[ProjectileSnapshot] = []
    next_id = snapshot.next_projectile_id
    for index in range(weapon.projectiles):
        if weapon.projectiles == 1:
            offset = 0.0
        else:
            offset = -spread / 2 + spread * index / (weapon.projectiles - 1)
        if weapon.projectiles == 1:
            projectile_direction = direction
        else:
            angle = base_angle + offset
            projectile_direction = Vec2(math.cos(angle), math.sin(angle))
        projectiles.append(
            ProjectileSnapshot(
                projectile_id=next_id,
                position=engineer.position,
                direction=projectile_direction,
                remaining_distance=reach,
                damage=damage,
                speed=weapon.projectile_speed,
                radius=projectile_radius,
                crit=crit,
            )
        )
        next_id += 1
    events: list[GameEvent] = [PulseFired(engineer.position, direction)]
    return (
        replace(
            snapshot,
            engineer=engineer,
            projectiles=snapshot.projectiles + tuple(projectiles),
            next_projectile_id=next_id,
        ),
        events,
    )


def _advance_projectiles(
    snapshot: GameSnapshot,
) -> tuple[GameSnapshot, list[GameEvent]]:
    enemies = list(snapshot.enemies)
    boss = snapshot.boss
    scrap = snapshot.scrap
    events: list[GameEvent] = []
    remaining_projectiles: list[ProjectileSnapshot] = []
    rng_state = snapshot.rng_state
    lightning_level = snapshot.hex_level(HexKind.LIGHTNING)
    lightning_chance = hex_lightning_chance(lightning_level)
    lightning_damage = hex_lightning_damage(lightning_level)
    crit_multiplier = hex_crit_multiplier(
        snapshot.hex_level(HexKind.CRIT_DAMAGE)
    )
    crit_positions: list[Vec2] = []
    lightning_positions: list[Vec2] = []

    for projectile in snapshot.projectiles:
        travel = min(
            projectile.speed * FIXED_DT, projectile.remaining_distance
        )
        if travel <= 0.0:
            continue
        end = projectile.position + projectile.direction * travel
        hit_index: int | None = None
        hit_boss = False
        hit_t: float | None = None

        for index, enemy in enumerate(enemies):
            t = segment_circle_entry(
                projectile.position,
                end,
                enemy.position,
                enemy.radius + projectile.radius,
            )
            if t is None:
                continue
            if hit_t is None or t < hit_t:
                hit_index = index
                hit_t = t

        if boss is not None:
            t = segment_circle_entry(
                projectile.position,
                end,
                boss.position,
                boss.radius + projectile.radius,
            )
            if t is not None and (hit_t is None or t < hit_t):
                hit_index = None
                hit_boss = True
                hit_t = t

        if hit_index is None and not hit_boss:
            remaining = projectile.remaining_distance - travel
            if remaining > 1e-9:
                remaining_projectiles.append(
                    replace(
                        projectile,
                        position=end,
                        remaining_distance=remaining,
                    )
                )
            continue

        hit_position = projectile.position + projectile.direction * (
            travel * (hit_t or 0.0)
        )
        events.append(PulseHit(hit_position))
        damage = projectile.damage
        if projectile.crit:
            damage *= crit_multiplier
            crit_positions.append(hit_position)
        if hit_boss:
            assert boss is not None
            source_position = boss.position
            source_id = boss.enemy_id
            damaged, reward = _hit_enemy(boss, damage, events)
            scrap += reward
            if damaged is not None:
                damaged = _apply_weapon_elements(damaged, snapshot)
            boss = damaged
            if lightning_chance > 0.0:
                rng_state, triggered = _rng_roll(rng_state, lightning_chance)
                if triggered:
                    enemies, boss, reward, chain_positions = (
                        _apply_lightning_chain(
                            enemies,
                            boss,
                            source_position,
                            source_id,
                            True,
                            lightning_damage,
                            events,
                        )
                    )
                    scrap += reward
                    lightning_positions.append(source_position)
                    lightning_positions.extend(chain_positions)
        else:
            assert hit_index is not None
            enemy = enemies[hit_index]
            source_position = enemy.position
            source_id = enemy.enemy_id
            damaged, reward = _hit_enemy(
                enemy, damage, events
            )
            scrap += reward
            if damaged is None:
                enemies.pop(hit_index)
            else:
                enemies[hit_index] = _apply_weapon_elements(damaged, snapshot)
            if lightning_chance > 0.0:
                rng_state, triggered = _rng_roll(rng_state, lightning_chance)
                if triggered:
                    enemies, boss, reward, chain_positions = (
                        _apply_lightning_chain(
                            enemies,
                            boss,
                            source_position,
                            source_id,
                            False,
                            lightning_damage,
                            events,
                        )
                    )
                    scrap += reward
                    lightning_positions.append(source_position)
                    lightning_positions.extend(chain_positions)

    snapshot = replace(
        snapshot,
        enemies=tuple(enemies),
        boss=boss,
        projectiles=tuple(remaining_projectiles),
        scrap=scrap,
        rng_state=rng_state,
    )
    for position in crit_positions:
        snapshot = _spawn_effect(
            snapshot, EffectKind.CRIT, position, 40.0, 12
        )
    for position in lightning_positions:
        snapshot = _spawn_effect(
            snapshot, EffectKind.LIGHTNING, position, 28.0, 8
        )
    return snapshot, events


def _advance_wave_spawns(snapshot: GameSnapshot) -> GameSnapshot:
    warnings: list[SpawnWarning] = []
    enemies = list(snapshot.enemies)
    next_enemy_id = snapshot.next_enemy_id

    for warning in snapshot.spawn_warnings:
        remaining = warning.remaining_ticks - 1
        if remaining > 0:
            warnings.append(replace(warning, remaining_ticks=remaining))
            continue
        enemies.append(_enemy_from_warning(warning, next_enemy_id))
        next_enemy_id += 1

    spawn_timer = max(0, snapshot.spawn_timer_ticks - 1)
    spawn_queue = snapshot.spawn_queue
    next_spawn_index = snapshot.next_spawn_index
    next_warning_id = snapshot.next_warning_id

    if spawn_queue and spawn_timer == 0:
        kind = spawn_queue[0]
        point = _spawn_point(kind, snapshot.wave, next_spawn_index)
        warnings.append(
            SpawnWarning(
                warning_id=next_warning_id,
                position=point,
                remaining_ticks=CRAWLER_WARNING_TICKS,
                kind=kind,
            )
        )
        next_warning_id += 1
        next_spawn_index += 1
        spawn_queue = spawn_queue[1:]
        spawn_timer = CRAWLER_SPAWN_INTERVAL_TICKS
    return replace(
        snapshot,
        enemies=tuple(enemies),
        spawn_warnings=tuple(warnings),
        spawn_queue=spawn_queue,
        spawn_timer_ticks=spawn_timer,
        next_spawn_index=next_spawn_index,
        next_warning_id=next_warning_id,
        next_enemy_id=next_enemy_id,
    )


def _advance_enemies(
    snapshot: GameSnapshot,
    events: list[GameEvent],
    hit_roles: set[Role],
) -> GameSnapshot:
    guard = snapshot.guard
    engineer = snapshot.engineer
    generator = snapshot.generator
    turrets = list(snapshot.turrets)
    enemies: list[EnemySnapshot] = []
    poison_slow = hex_poison_slow(snapshot.hex_level(HexKind.POISON))

    for enemy in snapshot.enemies:
        speed_factor = (
            1.0 - poison_slow if enemy.poison_remaining_ticks > 0 else 1.0
        )
        if enemy.kind is EnemyKind.CHARGER:
            enemy, guard, engineer, generator, turrets = _advance_charger(
                enemy,
                guard,
                engineer,
                generator,
                turrets,
                events,
                hit_roles,
                speed_factor,
            )
        elif enemy.kind is EnemyKind.BLOATER:
            enemy, guard, engineer, generator, turrets = _advance_bloater(
                enemy,
                guard,
                engineer,
                generator,
                turrets,
                events,
                hit_roles,
                speed_factor,
            )
        else:
            enemy, generator = _advance_crawler(
                enemy, generator, events, speed_factor
            )
        if enemy is not None:
            enemies.append(enemy)

    boss = snapshot.boss
    if boss is not None:
        boss_speed_factor = (
            1.0 - poison_slow if boss.poison_remaining_ticks > 0 else 1.0
        )
        boss, guard, engineer = _advance_boss(
            boss, guard, engineer, events, hit_roles, boss_speed_factor
        )

    return replace(
        snapshot,
        enemies=tuple(enemies),
        boss=boss,
        guard=guard,
        engineer=engineer,
        generator=generator,
        turrets=tuple(turrets),
    )


def _advance_boss(
    enemy: EnemySnapshot,
    guard: PlayerSnapshot,
    engineer: PlayerSnapshot,
    events: list[GameEvent],
    hit_roles: set[Role],
    speed_factor: float = 1.0,
) -> tuple[EnemySnapshot, PlayerSnapshot, PlayerSnapshot]:
    """A boss only ever hunts standing players, never facilities."""
    cooldown = max(0, enemy.attack_cooldown_ticks - 1)
    candidates: list[tuple[float, int, Role]] = []
    if not guard.downed:
        candidates.append(
            ((enemy.position - guard.position).length(), 0, Role.GUARD)
        )
    if not engineer.downed:
        candidates.append(
            ((enemy.position - engineer.position).length(), 1, Role.ENGINEER)
        )
    if not candidates:
        return replace(enemy, attack_cooldown_ticks=cooldown), guard, engineer

    _, _, target_role = min(
        candidates, key=lambda candidate: (candidate[0], candidate[1])
    )
    target = guard if target_role is Role.GUARD else engineer
    offset = target.position - enemy.position
    distance = offset.length()
    stop_distance = enemy.radius + target.radius + BOSS_ATTACK_REACH
    position = enemy.position
    if distance > stop_distance:
        step = min(
            boss_speed(enemy.boss_wave) * speed_factor * FIXED_DT,
            distance - stop_distance,
        )
        position = enemy.position + offset.normalized() * step
        distance = (target.position - position).length()

    if distance <= stop_distance + 1e-9 and cooldown == 0:
        if target_role is Role.GUARD and _shield_blocks(
            guard, guard.position - position
        ):
            events.append(ShieldBlocked(Role.GUARD))
        else:
            damage = boss_damage(enemy.boss_wave)
            if target_role is Role.GUARD:
                guard, _ = _damage_player(guard, damage, events)
            else:
                engineer, _ = _damage_player(engineer, damage, events)
            hit_roles.add(target_role)
            events.append(BossSlam(target.position))
        cooldown = boss_attack_interval_ticks(enemy.boss_wave)

    target_kind = (
        EnemyTargetKind.GUARD
        if target_role is Role.GUARD
        else EnemyTargetKind.ENGINEER
    )
    return (
        replace(
            enemy,
            position=position,
            attack_cooldown_ticks=cooldown,
            target_kind=target_kind,
        ),
        guard,
        engineer,
    )


def _advance_crawler(
    enemy: EnemySnapshot,
    generator: GeneratorSnapshot,
    events: list[GameEvent],
    speed_factor: float = 1.0,
) -> tuple[EnemySnapshot, GeneratorSnapshot]:
    cooldown = max(0, enemy.attack_cooldown_ticks - 1)
    offset = generator.position - enemy.position
    distance = offset.length()
    stop_distance = generator.radius + enemy.radius
    position = enemy.position

    if distance > stop_distance:
        position = enemy.position + offset.normalized() * min(
            CRAWLER_SPEED * speed_factor * FIXED_DT,
            distance - stop_distance,
        )
        distance = (generator.position - position).length()

    if distance <= stop_distance + 1e-9 and cooldown == 0:
        generator = _damage_generator(
            generator, CRAWLER_ATTACK_DAMAGE, events
        )
        cooldown = CRAWLER_ATTACK_INTERVAL_TICKS

    return (
        replace(enemy, position=position, attack_cooldown_ticks=cooldown),
        generator,
    )


def _bloater_target(
    position: Vec2,
    guard: PlayerSnapshot,
    engineer: PlayerSnapshot,
    generator: GeneratorSnapshot,
) -> EnemyTargetKind:
    """Pick the nearest standing player or the generator for a fresh lock."""
    candidates: list[tuple[float, int, EnemyTargetKind]] = []
    if not guard.downed:
        candidates.append(
            (
                (position - guard.position).length(),
                0,
                EnemyTargetKind.GUARD,
            )
        )
    if not engineer.downed:
        candidates.append(
            (
                (position - engineer.position).length(),
                1,
                EnemyTargetKind.ENGINEER,
            )
        )
    candidates.append(
        (
            (position - generator.position).length(),
            2,
            EnemyTargetKind.GENERATOR,
        )
    )
    return min(candidates, key=lambda candidate: (candidate[0], candidate[1]))[2]


def _bloater_target_position(
    target: EnemyTargetKind,
    guard: PlayerSnapshot,
    engineer: PlayerSnapshot,
    generator: GeneratorSnapshot,
) -> Vec2:
    if target is EnemyTargetKind.GUARD:
        return guard.position
    if target is EnemyTargetKind.ENGINEER:
        return engineer.position
    if target is EnemyTargetKind.GENERATOR:
        return generator.position
    raise ValueError(f"unknown bloater target: {target!r}")


def _bloater_target_down(
    target: EnemyTargetKind,
    guard: PlayerSnapshot,
    engineer: PlayerSnapshot,
) -> bool:
    if target is EnemyTargetKind.GUARD:
        return guard.downed
    if target is EnemyTargetKind.ENGINEER:
        return engineer.downed
    return False


def _advance_bloater(
    enemy: EnemySnapshot,
    guard: PlayerSnapshot,
    engineer: PlayerSnapshot,
    generator: GeneratorSnapshot,
    turrets: list[TurretSnapshot],
    events: list[GameEvent],
    hit_roles: set[Role],
    speed_factor: float = 1.0,
) -> tuple[
    EnemySnapshot | None,
    PlayerSnapshot,
    PlayerSnapshot,
    GeneratorSnapshot,
    list[TurretSnapshot],
]:
    if enemy.mode is EnemyMode.FUSING:
        remaining = enemy.fuse_ticks_remaining - 1
        if remaining > 0:
            return (
                replace(enemy, fuse_ticks_remaining=remaining),
                guard,
                engineer,
                generator,
                turrets,
            )
        return _explode_bloater(
            enemy, guard, engineer, generator, turrets, events, hit_roles
        )

    target = enemy.target_kind
    if target is None or _bloater_target_down(target, guard, engineer):
        target = _bloater_target(enemy.position, guard, engineer, generator)
        enemy = replace(enemy, target_kind=target)

    target_position = _bloater_target_position(
        target, guard, engineer, generator
    )
    offset = target_position - enemy.position
    distance = offset.length()
    if distance <= BLOATER_STOP_DISTANCE + 1e-9:
        return (
            replace(
                enemy,
                mode=EnemyMode.FUSING,
                fuse_ticks_remaining=BLOATER_FUSE_TICKS,
            ),
            guard,
            engineer,
            generator,
            turrets,
        )

    step = BLOATER_SPEED * speed_factor * FIXED_DT
    if distance - step <= BLOATER_STOP_DISTANCE + 1e-9:
        position = enemy.position + offset.normalized() * (
            distance - BLOATER_STOP_DISTANCE
        )
        return (
            replace(
                enemy,
                position=position,
                mode=EnemyMode.FUSING,
                fuse_ticks_remaining=BLOATER_FUSE_TICKS,
            ),
            guard,
            engineer,
            generator,
            turrets,
        )

    position = enemy.position + offset.normalized() * step
    return (
        replace(enemy, position=position),
        guard,
        engineer,
        generator,
        turrets,
    )


def _explode_bloater(
    enemy: EnemySnapshot,
    guard: PlayerSnapshot,
    engineer: PlayerSnapshot,
    generator: GeneratorSnapshot,
    turrets: list[TurretSnapshot],
    events: list[GameEvent],
    hit_roles: set[Role],
) -> tuple[
    None,
    PlayerSnapshot,
    PlayerSnapshot,
    GeneratorSnapshot,
    list[TurretSnapshot],
]:
    events.append(BloaterExploded(enemy.enemy_id, enemy.position))

    def within(position: Vec2) -> bool:
        return (
            (position - enemy.position).length()
            <= BLOATER_EXPLOSION_RADIUS + 1e-9
        )

    if not guard.downed and within(guard.position):
        if _shield_blocks(guard, guard.position - enemy.position):
            events.append(ShieldBlocked(Role.GUARD))
        else:
            guard, _ = _damage_player(
                guard, BLOATER_EXPLOSION_PLAYER_DAMAGE, events
            )
            hit_roles.add(Role.GUARD)

    if not engineer.downed and within(engineer.position):
        engineer, _ = _damage_player(
            engineer, BLOATER_EXPLOSION_PLAYER_DAMAGE, events
        )
        hit_roles.add(Role.ENGINEER)

    if within(generator.position):
        generator = _damage_generator(
            generator,
            BLOATER_EXPLOSION_FACILITY_DAMAGE,
            events,
        )

    for index, turret in enumerate(turrets):
        if within(turret.position):
            turrets[index] = _damage_turret(
                turret, BLOATER_EXPLOSION_FACILITY_DAMAGE, events
            )

    return None, guard, engineer, generator, turrets


def _nearest_charger_target(
    position: Vec2,
    guard: PlayerSnapshot,
    engineer: PlayerSnapshot,
    turrets: list[TurretSnapshot],
) -> Vec2 | None:
    candidates: list[tuple[float, int, Vec2]] = []
    if not guard.downed:
        candidates.append(((position - guard.position).length(), 0, guard.position))
    if not engineer.downed:
        candidates.append(
            ((position - engineer.position).length(), 1, engineer.position)
        )
    for index, turret in enumerate(turrets):
        if not turret.wreck:
            candidates.append(
                ((position - turret.position).length(), 2 + index, turret.position)
            )
    if not candidates:
        return None
    return min(candidates, key=lambda candidate: (candidate[0], candidate[1]))[2]


def _shield_blocks(guard: PlayerSnapshot, incoming_direction: Vec2) -> bool:
    return guard.shield_active and guard.facing.dot(incoming_direction) <= 1e-9


def _damage_player(
    player: PlayerSnapshot, damage: int, events: list[GameEvent]
) -> tuple[PlayerSnapshot, int]:
    if player.downed or player.invulnerable_ticks > 0:
        return player, 0
    health = max(0, player.health - damage)
    events.append(PlayerDamaged(player.role, damage, health))
    if health > 0:
        return replace(player, health=health), damage

    events.append(PlayerDowned(player.role))
    cooldown = player.shield_cooldown_ticks
    if player.shield_active:
        cooldown = max(cooldown, GUARD_SHIELD_COOLDOWN_TICKS)
    downed = replace(
        player,
        health=0,
        downed=True,
        downed_remaining_ticks=DOWNED_DURATION_TICKS,
        revive_progress_ticks=0,
        shield_active=False,
        shield_remaining_ticks=0,
        shield_cooldown_ticks=cooldown,
        invulnerable_ticks=0,
    )
    return downed, damage


def _advance_charger(
    enemy: EnemySnapshot,
    guard: PlayerSnapshot,
    engineer: PlayerSnapshot,
    generator: GeneratorSnapshot,
    turrets: list[TurretSnapshot],
    events: list[GameEvent],
    hit_roles: set[Role],
    speed_factor: float = 1.0,
) -> tuple[
    EnemySnapshot,
    PlayerSnapshot,
    PlayerSnapshot,
    GeneratorSnapshot,
    list[TurretSnapshot],
]:
    if enemy.mode is EnemyMode.APPROACH:
        target_position = _nearest_charger_target(
            enemy.position, guard, engineer, turrets
        )
        if target_position is None:
            return enemy, guard, engineer, generator, turrets
        offset = target_position - enemy.position
        distance = offset.length()
        if distance <= CHARGER_DASH_RANGE:
            direction = offset.normalized()
            if direction.length() == 0.0:
                direction = Vec2(0.0, 1.0)
            return (
                replace(
                    enemy,
                    mode=EnemyMode.CHARGING,
                    charge_ticks_remaining=CHARGER_CHARGE_TICKS,
                    dash_direction=direction,
                    dash_remaining_distance=CHARGER_DASH_RANGE,
                    recovery_ticks_remaining=0,
                ),
                guard,
                engineer,
                generator,
                turrets,
            )
        step = min(CHARGER_SPEED * speed_factor * FIXED_DT, distance)
        return (
            replace(enemy, position=enemy.position + offset.normalized() * step),
            guard,
            engineer,
            generator,
            turrets,
        )

    if enemy.mode is EnemyMode.CHARGING:
        remaining = enemy.charge_ticks_remaining - 1
        if remaining > 0:
            return (
                replace(enemy, charge_ticks_remaining=remaining),
                guard,
                engineer,
                generator,
                turrets,
            )
        return (
            replace(
                enemy,
                mode=EnemyMode.DASHING,
                charge_ticks_remaining=0,
                dash_remaining_distance=CHARGER_DASH_RANGE,
            ),
            guard,
            engineer,
            generator,
            turrets,
        )

    if enemy.mode is EnemyMode.DASHING:
        return _advance_charger_dash(
            enemy,
            guard,
            engineer,
            generator,
            turrets,
            events,
            hit_roles,
            speed_factor,
        )

    remaining = enemy.recovery_ticks_remaining - 1
    if remaining > 0:
        return (
            replace(enemy, recovery_ticks_remaining=remaining),
            guard,
            engineer,
            generator,
            turrets,
        )
    return (
        replace(
            enemy,
            mode=EnemyMode.APPROACH,
            recovery_ticks_remaining=0,
            dash_direction=Vec2(),
            dash_remaining_distance=0.0,
        ),
        guard,
        engineer,
        generator,
        turrets,
    )


def _advance_charger_dash(
    enemy: EnemySnapshot,
    guard: PlayerSnapshot,
    engineer: PlayerSnapshot,
    generator: GeneratorSnapshot,
    turrets: list[TurretSnapshot],
    events: list[GameEvent],
    hit_roles: set[Role],
    speed_factor: float = 1.0,
) -> tuple[
    EnemySnapshot,
    PlayerSnapshot,
    PlayerSnapshot,
    GeneratorSnapshot,
    list[TurretSnapshot],
]:
    travel = min(
        CHARGER_DASH_SPEED * speed_factor * FIXED_DT,
        enemy.dash_remaining_distance,
    )
    if travel <= 0.0:
        return (
            replace(
                enemy,
                mode=EnemyMode.RESTING,
                recovery_ticks_remaining=CHARGER_REST_TICKS,
                dash_remaining_distance=0.0,
            ),
            guard,
            engineer,
            generator,
            turrets,
        )

    end = enemy.position + enemy.dash_direction * travel
    end, hit_wall = clip_segment_to_field(
        enemy.position,
        end,
        FIELD_WIDTH,
        FIELD_HEIGHT,
    )
    travel = (end - enemy.position).length()

    hit_role: Role | None = None
    hit_generator = False
    hit_turret_index: int | None = None
    hit_t: float | None = None
    for role, player in ((Role.GUARD, guard), (Role.ENGINEER, engineer)):
        if player.downed:
            continue
        t = segment_circle_entry(
            enemy.position, end, player.position, player.radius
        )
        if t is not None and (hit_t is None or t < hit_t):
            hit_role = role
            hit_generator = False
            hit_turret_index = None
            hit_t = t
    t = segment_circle_entry(
        enemy.position, end, generator.position, generator.radius
    )
    if t is not None and (hit_t is None or t < hit_t):
        hit_role = None
        hit_generator = True
        hit_turret_index = None
        hit_t = t
    for index, turret in enumerate(turrets):
        if turret.wreck:
            continue
        t = segment_circle_entry(
            enemy.position, end, turret.position, turret.radius
        )
        if t is not None and (hit_t is None or t < hit_t):
            hit_role = None
            hit_generator = False
            hit_turret_index = index
            hit_t = t

    if hit_t is not None:
        contact = enemy.position + enemy.dash_direction * (travel * hit_t)
        if hit_turret_index is not None:
            turrets[hit_turret_index] = _damage_turret(
                turrets[hit_turret_index], CHARGER_DASH_DAMAGE, events
            )
        elif hit_generator:
            generator = _damage_generator(
                generator, CHARGER_DASH_DAMAGE, events
            )
        elif hit_role is Role.GUARD:
            if _shield_blocks(guard, enemy.dash_direction):
                events.append(ShieldBlocked(Role.GUARD))
                return (
                    replace(
                        enemy,
                        position=contact,
                        mode=EnemyMode.STUNNED,
                        recovery_ticks_remaining=CHARGER_STUN_TICKS,
                        dash_remaining_distance=0.0,
                    ),
                    guard,
                    engineer,
                    generator,
                    turrets,
                )
            guard, _ = _damage_player(guard, CHARGER_DASH_DAMAGE, events)
            hit_roles.add(Role.GUARD)
        else:
            engineer, _ = _damage_player(
                engineer, CHARGER_DASH_DAMAGE, events
            )
            hit_roles.add(Role.ENGINEER)
        return (
            replace(
                enemy,
                position=contact,
                mode=EnemyMode.RESTING,
                recovery_ticks_remaining=CHARGER_REST_TICKS,
                dash_remaining_distance=0.0,
            ),
            guard,
            engineer,
            generator,
            turrets,
        )

    remaining = enemy.dash_remaining_distance - travel
    if hit_wall or remaining <= 1e-9:
        return (
            replace(
                enemy,
                position=end,
                mode=EnemyMode.RESTING,
                recovery_ticks_remaining=CHARGER_REST_TICKS,
                dash_remaining_distance=0.0,
            ),
            guard,
            engineer,
            generator,
            turrets,
        )
    return (
        replace(
            enemy,
            position=end,
            dash_remaining_distance=remaining,
        ),
        guard,
        engineer,
        generator,
        turrets,
    )


def initial_snapshot(phase: Phase = Phase.TITLE) -> GameSnapshot:
    """Build a pristine snapshot; no previous game state can leak into it."""
    snapshot = GameSnapshot(
        phase=phase,
        tick=0,
        guard=PlayerSnapshot(
            role=Role.GUARD,
            position=GUARD_SPAWN,
            facing=INITIAL_FACING,
            radius=GUARD_RADIUS,
            health=GUARD_MAX_HEALTH,
            max_health=GUARD_MAX_HEALTH,
            weapon=DEFAULT_GUARD_WEAPON,
        ),
        engineer=PlayerSnapshot(
            role=Role.ENGINEER,
            position=ENGINEER_SPAWN,
            facing=INITIAL_FACING,
            radius=ENGINEER_RADIUS,
            health=ENGINEER_MAX_HEALTH,
            max_health=ENGINEER_MAX_HEALTH,
            weapon=DEFAULT_ENGINEER_WEAPON,
        ),
        generator=GeneratorSnapshot(
            position=GENERATOR_POSITION,
            radius=GENERATOR_RADIUS,
            health=GENERATOR_MAX_HEALTH,
            max_health=GENERATOR_MAX_HEALTH,
        ),
        scrap=0,
        turrets=(),
    )
    if phase is Phase.PLAYING:
        snapshot = _begin_wave(snapshot, 1)
    return snapshot
