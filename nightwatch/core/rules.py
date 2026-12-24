from __future__ import annotations

from dataclasses import replace
import math

from .data import (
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
    INITIAL_FACING,
    SCRAP_PER_CRAWLER,
    WAVE_CRAWLER_COUNTS,
    WAVE_COUNT,
    crawler_spawn_point,
)
from .events import (
    EnemyDefeated,
    GameEvent,
    GameLost,
    GameWon,
    GuardSlashed,
    IntermissionStarted,
    PlayerReadyToggled,
    PulseFired,
    PulseHit,
    WaveStarted,
)
from .geometry import Vec2, segment_circle_entry
from .input import InputFrame
from .snapshot import (
    EnemyKind,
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


def _advance_players(
    snapshot: GameSnapshot, frame: InputFrame
) -> tuple[PlayerSnapshot, PlayerSnapshot]:
    return (
        _tick_cooldown(
            _move_player(snapshot.guard, frame.guard.move, GUARD_SPEED)
        ),
        _tick_cooldown(
            _move_player(snapshot.engineer, frame.engineer.move, ENGINEER_SPEED)
        ),
    )


def _advance_world(
    snapshot: GameSnapshot, frame: InputFrame
) -> tuple[GameSnapshot, list[GameEvent]]:
    """Advance active play by one fixed 1/60 second step."""
    events: list[GameEvent] = []
    guard, engineer = _advance_players(snapshot, frame)
    snapshot = replace(
        snapshot,
        tick=snapshot.tick + 1,
        guard=guard,
        engineer=engineer,
    )
    snapshot = _advance_wave_spawns(snapshot)
    snapshot, attack_events = _guard_attack(
        snapshot,
        frame.guard.attack_held or frame.guard.attack_pressed,
    )
    events.extend(attack_events)
    snapshot, pulse_events = _engineer_attack(
        snapshot, frame.engineer.attack_held or frame.engineer.attack_pressed
    )
    events.extend(pulse_events)
    snapshot, projectile_events = _advance_projectiles(snapshot)
    events.extend(projectile_events)
    snapshot = _advance_crawlers(snapshot)
    snapshot, outcome_events = _resolve_outcome(snapshot)
    events.extend(outcome_events)
    return snapshot, events


def _begin_wave(snapshot: GameSnapshot, wave: int) -> GameSnapshot:
    count = WAVE_CRAWLER_COUNTS[wave - 1]
    point = crawler_spawn_point(wave, 0)
    warning = SpawnWarning(
        warning_id=snapshot.next_warning_id,
        position=point,
        remaining_ticks=CRAWLER_WARNING_TICKS,
        kind=EnemyKind.CRAWLER,
    )
    return replace(
        snapshot,
        phase=Phase.PLAYING,
        wave=wave,
        enemies=(),
        projectiles=(),
        spawn_warnings=(warning,),
        pending_spawns=count - 1,
        spawn_timer_ticks=CRAWLER_SPAWN_INTERVAL_TICKS,
        next_spawn_index=1,
        next_warning_id=snapshot.next_warning_id + 1,
        guard=replace(snapshot.guard, ready=False),
        engineer=replace(snapshot.engineer, ready=False),
        paused_from=None,
    )


def _advance_intermission(
    snapshot: GameSnapshot, frame: InputFrame
) -> tuple[GameSnapshot, list[GameEvent]]:
    events: list[GameEvent] = []
    guard, engineer = _advance_players(snapshot, frame)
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


def _resolve_outcome(
    snapshot: GameSnapshot,
) -> tuple[GameSnapshot, list[GameEvent]]:
    if snapshot.generator.health <= 0:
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
    if not attack_requested or guard.attack_cooldown_ticks > 0:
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
            defeated += 1
        else:
            enemies.append(damaged)

    return (
        replace(
            snapshot,
            guard=guard,
            enemies=tuple(enemies),
            scrap=snapshot.scrap + defeated * SCRAP_PER_CRAWLER,
        ),
        events,
    )


def _engineer_attack(
    snapshot: GameSnapshot, attack_requested: bool
) -> tuple[GameSnapshot, list[GameEvent]]:
    engineer = snapshot.engineer
    if not attack_requested or engineer.attack_cooldown_ticks > 0:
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
            scrap += SCRAP_PER_CRAWLER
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
        enemies.append(
            EnemySnapshot(
                enemy_id=next_enemy_id,
                kind=warning.kind,
                position=warning.position,
                radius=CRAWLER_RADIUS,
                health=CRAWLER_MAX_HEALTH,
                max_health=CRAWLER_MAX_HEALTH,
            )
        )
        next_enemy_id += 1

    spawn_timer = max(0, snapshot.spawn_timer_ticks - 1)
    pending = snapshot.pending_spawns
    next_spawn_index = snapshot.next_spawn_index
    next_warning_id = snapshot.next_warning_id

    if pending > 0 and spawn_timer == 0:
        point = crawler_spawn_point(snapshot.wave, next_spawn_index)
        warnings.append(
            SpawnWarning(
                warning_id=next_warning_id,
                position=point,
                remaining_ticks=CRAWLER_WARNING_TICKS,
                kind=EnemyKind.CRAWLER,
            )
        )
        next_warning_id += 1
        next_spawn_index += 1
        pending -= 1
        spawn_timer = CRAWLER_SPAWN_INTERVAL_TICKS

    return replace(
        snapshot,
        enemies=tuple(enemies),
        spawn_warnings=tuple(warnings),
        pending_spawns=pending,
        spawn_timer_ticks=spawn_timer,
        next_spawn_index=next_spawn_index,
        next_warning_id=next_warning_id,
        next_enemy_id=next_enemy_id,
    )


def _advance_crawlers(snapshot: GameSnapshot) -> GameSnapshot:
    generator = snapshot.generator
    enemies: list[EnemySnapshot] = []
    damage = 0
    step_distance = CRAWLER_SPEED * FIXED_DT

    for enemy in snapshot.enemies:
        cooldown = max(0, enemy.attack_cooldown_ticks - 1)
        offset = generator.position - enemy.position
        distance = offset.length()
        stop_distance = generator.radius + enemy.radius
        position = enemy.position

        if distance > stop_distance:
            position = enemy.position + offset.normalized() * min(
                step_distance, distance - stop_distance
            )
            distance = (generator.position - position).length()

        if distance <= stop_distance + 1e-9 and cooldown == 0:
            damage += CRAWLER_ATTACK_DAMAGE
            cooldown = CRAWLER_ATTACK_INTERVAL_TICKS

        enemies.append(
            replace(enemy, position=position, attack_cooldown_ticks=cooldown)
        )

    if damage:
        generator = replace(
            generator, health=max(0, generator.health - damage)
        )

    return replace(snapshot, enemies=tuple(enemies), generator=generator)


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
