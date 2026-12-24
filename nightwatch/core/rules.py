from __future__ import annotations

from dataclasses import replace
import math

from .data import (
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
    ENGINEER_ATTACK_COOLDOWN_TICKS,
    ENGINEER_MAX_HEALTH,
    ENGINEER_PROJECTILE_DAMAGE,
    ENGINEER_PROJECTILE_RANGE,
    ENGINEER_PROJECTILE_SPEED,
    ENGINEER_RADIUS,
    ENGINEER_SPAWN,
    ENGINEER_SPEED,
    FIELD_HEIGHT,
    FIELD_WIDTH,
    FIXED_DT,
    FIXED_FPS,
    GUARD_ATTACK_COOLDOWN_TICKS,
    GUARD_ATTACK_DAMAGE,
    GUARD_ATTACK_HALF_ANGLE_DEGREES,
    GUARD_ATTACK_RANGE,
    GUARD_MAX_HEALTH,
    GUARD_RADIUS,
    GUARD_SPAWN,
    GUARD_SPEED,
    GENERATOR_MAX_HEALTH,
    GENERATOR_POSITION,
    GENERATOR_RADIUS,
    DOWNED_DURATION_TICKS,
    GUARD_SHIELD_COOLDOWN_TICKS,
    GUARD_SHIELD_DURATION_TICKS,
    GUARD_SHIELD_SPEED_MULTIPLIER,
    INITIAL_FACING,
    REVIVE_INVULNERABLE_TICKS,
    REVIVE_HEALTH_FRACTION,
    REVIVE_RANGE,
    REVIVE_TICKS,
    WAVE_COUNT,
    charger_spawn_point,
    crawler_spawn_point,
    scrap_reward,
    wave_spawn_plan,
)
from .events import (
    EnemyDefeated,
    GameEvent,
    GameLost,
    GameWon,
    GeneratorDamaged,
    GuardSlashed,
    IntermissionStarted,
    PlayerDamaged,
    PlayerDowned,
    PlayerReadyToggled,
    PlayerRevived,
    PulseFired,
    PulseHit,
    ShieldBlocked,
    WaveStarted,
)
from .geometry import Vec2, clip_segment_to_field, segment_circle_entry
from .input import InputFrame
from .snapshot import (
    EnemyKind,
    EnemyMode,
    EnemySnapshot,
    GameSnapshot,
    GeneratorSnapshot,
    Phase,
    PlayerSnapshot,
    ProjectileSnapshot,
    Role,
    SpawnWarning,
)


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
) -> PlayerSnapshot:
    is_guard = player.role is Role.GUARD
    attack_cooldown = max(0, player.attack_cooldown_ticks - 1)
    shield_cooldown = max(0, player.shield_cooldown_ticks - 1)
    invulnerable = max(0, player.invulnerable_ticks - 1)

    if player.downed:
        return replace(
            player,
            attack_cooldown_ticks=attack_cooldown,
            shield_cooldown_ticks=shield_cooldown,
            invulnerable_ticks=invulnerable,
            downed_remaining_ticks=max(0, player.downed_remaining_ticks - 1),
            shield_active=False,
            shield_remaining_ticks=0,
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
            shield_remaining = GUARD_SHIELD_DURATION_TICKS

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
    )


def _advance_players(
    snapshot: GameSnapshot,
    frame: InputFrame,
    channelers: set[Role],
) -> tuple[PlayerSnapshot, PlayerSnapshot]:
    return (
        _advance_player(
            snapshot.guard,
            frame.guard,
            channeling=Role.GUARD in channelers,
        ),
        _advance_player(
            snapshot.engineer,
            frame.engineer,
            channeling=Role.ENGINEER in channelers,
        ),
    )


def _advance_world(
    snapshot: GameSnapshot, frame: InputFrame
) -> tuple[GameSnapshot, list[GameEvent]]:
    """Advance active play by one fixed 1/60 second step."""
    events: list[GameEvent] = []
    channelers = _revive_channelers(snapshot, frame)
    guard, engineer = _advance_players(snapshot, frame, channelers)
    snapshot = replace(
        snapshot,
        tick=snapshot.tick + 1,
        guard=guard,
        engineer=engineer,
    )
    snapshot = _advance_wave_spawns(snapshot)
    snapshot, attack_events = _guard_attack(
        snapshot,
        (frame.guard.attack_held or frame.guard.attack_pressed)
        and Role.GUARD not in channelers,
    )
    events.extend(attack_events)
    snapshot, pulse_events = _engineer_attack(
        snapshot,
        (frame.engineer.attack_held or frame.engineer.attack_pressed)
        and Role.ENGINEER not in channelers,
    )
    events.extend(pulse_events)
    snapshot, projectile_events = _advance_projectiles(snapshot)
    events.extend(projectile_events)
    hit_roles: set[Role] = set()
    snapshot = _advance_enemies(snapshot, events, hit_roles)
    snapshot = _advance_revive(snapshot, channelers, hit_roles, events)
    snapshot, outcome_events = _resolve_outcome(snapshot)
    events.extend(outcome_events)
    return snapshot, events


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
        projectiles=(),
        spawn_warnings=(warning,),
        spawn_queue=plan[1:],
        spawn_timer_ticks=CRAWLER_SPAWN_INTERVAL_TICKS,
        next_spawn_index=1,
        next_warning_id=snapshot.next_warning_id + 1,
        guard=replace(snapshot.guard, ready=False),
        engineer=replace(snapshot.engineer, ready=False),
        paused_from=None,
    )


def _spawn_point(kind: EnemyKind, wave: int, spawn_index: int) -> Vec2:
    if kind is EnemyKind.CHARGER:
        return charger_spawn_point(wave, spawn_index)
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
    return EnemySnapshot(
        enemy_id=enemy_id,
        kind=EnemyKind.CRAWLER,
        position=warning.position,
        radius=CRAWLER_RADIUS,
        health=CRAWLER_MAX_HEALTH,
        max_health=CRAWLER_MAX_HEALTH,
    )


def _advance_intermission(
    snapshot: GameSnapshot, frame: InputFrame
) -> tuple[GameSnapshot, list[GameEvent]]:
    events: list[GameEvent] = []
    guard, engineer = _advance_players(snapshot, frame, set())
    snapshot = replace(
        snapshot,
        tick=snapshot.tick + 1,
        guard=guard,
        engineer=engineer,
    )

    guard_ready = guard.ready
    engineer_ready = engineer.ready
    if frame.guard.attack_pressed:
        guard_ready = not guard_ready
        events.append(PlayerReadyToggled(Role.GUARD, guard_ready))
    if frame.engineer.attack_pressed:
        engineer_ready = not engineer_ready
        events.append(PlayerReadyToggled(Role.ENGINEER, engineer_ready))

    snapshot = replace(
        snapshot,
        guard=replace(guard, ready=guard_ready),
        engineer=replace(engineer, ready=engineer_ready),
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
    )


def _advance_downed_player(
    player: PlayerSnapshot,
    other: PlayerSnapshot,
    rescuer_role: Role,
    channelers: set[Role],
    hit_roles: set[Role],
    events: list[GameEvent],
) -> PlayerSnapshot:
    if not player.downed:
        return replace(player, revive_progress_ticks=0)
    if (
        other.downed
        or rescuer_role not in channelers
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
    channelers: set[Role],
    hit_roles: set[Role],
    events: list[GameEvent],
) -> GameSnapshot:
    guard = _advance_downed_player(
        snapshot.guard,
        snapshot.engineer,
        Role.ENGINEER,
        channelers,
        hit_roles,
        events,
    )
    engineer = _advance_downed_player(
        snapshot.engineer,
        snapshot.guard,
        Role.GUARD,
        channelers,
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
        return (
            replace(snapshot, phase=Phase.DEFEAT, projectiles=()),
            [GameLost()],
        )
    if not _wave_is_clear(snapshot):
        return snapshot, []
    if snapshot.wave >= WAVE_COUNT:
        return (
            replace(
                snapshot,
                phase=Phase.VICTORY,
                projectiles=(),
                spawn_timer_ticks=0,
            ),
            [GameWon()],
        )
    return (
        replace(
            snapshot,
            phase=Phase.INTERMISSION,
            projectiles=(),
            spawn_timer_ticks=0,
            guard=_heal_player_for_intermission(snapshot.guard),
            engineer=_heal_player_for_intermission(snapshot.engineer),
        ),
        [IntermissionStarted(snapshot.wave)],
    )


def _damage_enemy(
    enemy: EnemySnapshot,
    damage: int,
    events: list[GameEvent],
) -> EnemySnapshot | None:
    health = enemy.health - damage
    if health > 0:
        return replace(enemy, health=health)
    events.append(EnemyDefeated(enemy.enemy_id, enemy.position))
    return None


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

    guard = replace(guard, attack_cooldown_ticks=GUARD_ATTACK_COOLDOWN_TICKS)
    events: list[GameEvent] = [GuardSlashed(guard.position, guard.facing)]
    facing = guard.facing.normalized()
    minimum_dot = math.cos(math.radians(GUARD_ATTACK_HALF_ANGLE_DEGREES))
    target_ids: set[int] = set()

    for enemy in snapshot.enemies:
        offset = enemy.position - guard.position
        distance = offset.length()
        if distance > GUARD_ATTACK_RANGE:
            continue
        if distance == 0.0 or facing.dot(offset.normalized()) >= minimum_dot - 1e-9:
            target_ids.add(enemy.enemy_id)

    enemies: list[EnemySnapshot] = []
    defeated = 0
    for enemy in snapshot.enemies:
        if enemy.enemy_id not in target_ids:
            enemies.append(enemy)
            continue
        damaged = _damage_enemy(enemy, GUARD_ATTACK_DAMAGE, events)
        if damaged is None:
            defeated += scrap_reward(enemy.kind)
        else:
            enemies.append(damaged)

    return (
        replace(
            snapshot,
            guard=guard,
            enemies=tuple(enemies),
            scrap=snapshot.scrap + defeated,
        ),
        events,
    )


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

    engineer = replace(
        engineer,
        attack_cooldown_ticks=ENGINEER_ATTACK_COOLDOWN_TICKS,
    )
    direction = engineer.facing.normalized()
    projectile = ProjectileSnapshot(
        projectile_id=snapshot.next_projectile_id,
        position=engineer.position,
        direction=direction,
        remaining_distance=ENGINEER_PROJECTILE_RANGE,
    )
    events: list[GameEvent] = [PulseFired(engineer.position, direction)]
    return (
        replace(
            snapshot,
            engineer=engineer,
            projectiles=snapshot.projectiles + (projectile,),
            next_projectile_id=snapshot.next_projectile_id + 1,
        ),
        events,
    )


def _advance_projectiles(
    snapshot: GameSnapshot,
) -> tuple[GameSnapshot, list[GameEvent]]:
    enemies = list(snapshot.enemies)
    scrap = snapshot.scrap
    events: list[GameEvent] = []
    remaining_projectiles: list[ProjectileSnapshot] = []
    step_distance = ENGINEER_PROJECTILE_SPEED * FIXED_DT

    for projectile in snapshot.projectiles:
        travel = min(step_distance, projectile.remaining_distance)
        if travel <= 0.0:
            continue
        end = projectile.position + projectile.direction * travel
        hit_index: int | None = None
        hit_t: float | None = None

        for index, enemy in enumerate(enemies):
            t = segment_circle_entry(
                projectile.position, end, enemy.position, enemy.radius
            )
            if t is None:
                continue
            if hit_t is None or t < hit_t:
                hit_index = index
                hit_t = t

        if hit_index is None:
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

        enemy = enemies[hit_index]
        hit_position = projectile.position + projectile.direction * (
            travel * (hit_t or 0.0)
        )
        events.append(PulseHit(hit_position))
        damaged = _damage_enemy(enemy, ENGINEER_PROJECTILE_DAMAGE, events)
        if damaged is None:
            enemies.pop(hit_index)
            scrap += scrap_reward(enemy.kind)
        else:
            enemies[hit_index] = damaged

    return (
        replace(
            snapshot,
            enemies=tuple(enemies),
            projectiles=tuple(remaining_projectiles),
            scrap=scrap,
        ),
        events,
    )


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
    enemies: list[EnemySnapshot] = []

    for enemy in snapshot.enemies:
        if enemy.kind is EnemyKind.CHARGER:
            enemy, guard, engineer, generator = _advance_charger(
                enemy, guard, engineer, generator, events, hit_roles
            )
        else:
            enemy, generator = _advance_crawler(enemy, generator, events)
        enemies.append(enemy)

    return replace(
        snapshot,
        enemies=tuple(enemies),
        guard=guard,
        engineer=engineer,
        generator=generator,
    )


def _advance_crawler(
    enemy: EnemySnapshot,
    generator: GeneratorSnapshot,
    events: list[GameEvent],
) -> tuple[EnemySnapshot, GeneratorSnapshot]:
    cooldown = max(0, enemy.attack_cooldown_ticks - 1)
    offset = generator.position - enemy.position
    distance = offset.length()
    stop_distance = generator.radius + enemy.radius
    position = enemy.position

    if distance > stop_distance:
        position = enemy.position + offset.normalized() * min(
            CRAWLER_SPEED * FIXED_DT, distance - stop_distance
        )
        distance = (generator.position - position).length()

    if distance <= stop_distance + 1e-9 and cooldown == 0:
        health = max(0, generator.health - CRAWLER_ATTACK_DAMAGE)
        generator = replace(
            generator,
            health=health,
        )
        events.append(GeneratorDamaged(CRAWLER_ATTACK_DAMAGE, health))
        cooldown = CRAWLER_ATTACK_INTERVAL_TICKS

    return (
        replace(enemy, position=position, attack_cooldown_ticks=cooldown),
        generator,
    )


def _nearest_standing_player(
    position: Vec2, guard: PlayerSnapshot, engineer: PlayerSnapshot
) -> PlayerSnapshot | None:
    candidates: list[tuple[float, PlayerSnapshot]] = []
    if not guard.downed:
        candidates.append(((position - guard.position).length(), guard))
    if not engineer.downed:
        candidates.append(((position - engineer.position).length(), engineer))
    if not candidates:
        return None
    return min(candidates, key=lambda candidate: candidate[0])[1]


def _shield_blocks(guard: PlayerSnapshot, dash_direction: Vec2) -> bool:
    return guard.shield_active and guard.facing.dot(dash_direction) <= 1e-9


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
    events: list[GameEvent],
    hit_roles: set[Role],
) -> tuple[EnemySnapshot, PlayerSnapshot, PlayerSnapshot, GeneratorSnapshot]:
    if enemy.mode is EnemyMode.APPROACH:
        target = _nearest_standing_player(enemy.position, guard, engineer)
        if target is None:
            return enemy, guard, engineer, generator
        offset = target.position - enemy.position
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
            )
        step = min(CHARGER_SPEED * FIXED_DT, distance)
        return (
            replace(enemy, position=enemy.position + offset.normalized() * step),
            guard,
            engineer,
            generator,
        )

    if enemy.mode is EnemyMode.CHARGING:
        remaining = enemy.charge_ticks_remaining - 1
        if remaining > 0:
            return (
                replace(enemy, charge_ticks_remaining=remaining),
                guard,
                engineer,
                generator,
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
        )

    if enemy.mode is EnemyMode.DASHING:
        return _advance_charger_dash(
            enemy, guard, engineer, generator, events, hit_roles
        )

    remaining = enemy.recovery_ticks_remaining - 1
    if remaining > 0:
        return (
            replace(enemy, recovery_ticks_remaining=remaining),
            guard,
            engineer,
            generator,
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
    )


def _advance_charger_dash(
    enemy: EnemySnapshot,
    guard: PlayerSnapshot,
    engineer: PlayerSnapshot,
    generator: GeneratorSnapshot,
    events: list[GameEvent],
    hit_roles: set[Role],
) -> tuple[EnemySnapshot, PlayerSnapshot, PlayerSnapshot, GeneratorSnapshot]:
    travel = min(
        CHARGER_DASH_SPEED * FIXED_DT,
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
            hit_t = t
    t = segment_circle_entry(
        enemy.position, end, generator.position, generator.radius
    )
    if t is not None and (hit_t is None or t < hit_t):
        hit_role = None
        hit_generator = True
        hit_t = t

    if hit_t is not None:
        contact = enemy.position + enemy.dash_direction * (travel * hit_t)
        if hit_generator:
            health = max(0, generator.health - CHARGER_DASH_DAMAGE)
            generator = replace(
                generator,
                health=health,
            )
            events.append(GeneratorDamaged(CHARGER_DASH_DAMAGE, health))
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
        ),
        engineer=PlayerSnapshot(
            role=Role.ENGINEER,
            position=ENGINEER_SPAWN,
            facing=INITIAL_FACING,
            radius=ENGINEER_RADIUS,
            health=ENGINEER_MAX_HEALTH,
            max_health=ENGINEER_MAX_HEALTH,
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
