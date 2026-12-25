from dataclasses import replace

from nightwatch.core import (
    BossAppeared,
    BossSlam,
    EffectKind,
    EnemyKind,
    EnemySnapshot,
    GameSession,
    InputFrame,
    Phase,
    PlayerDamaged,
    PlayerInput,
    TurretSnapshot,
    UpgradeKind,
    Vec2,
)
from nightwatch.core.data import (
    UPGRADE_INDEX,
    boss_attack_interval_ticks,
    boss_damage,
    boss_max_health,
    boss_radius,
    boss_speed,
    turret_attack_damage,
    turret_attack_interval_ticks,
    turret_range,
)
from helpers import start_session


def boss(position: Vec2, wave: int = 1, enemy_id: int = 1) -> EnemySnapshot:
    return EnemySnapshot(
        enemy_id=enemy_id,
        kind=EnemyKind.BOSS,
        position=position,
        radius=boss_radius(wave),
        health=boss_max_health(wave),
        max_health=boss_max_health(wave),
        boss_wave=wave,
    )


def test_every_wave_has_a_boss_whose_stats_grow_with_the_wave() -> None:
    healths = [boss_max_health(wave) for wave in range(1, 11)]
    damages = [boss_damage(wave) for wave in range(1, 11)]
    speeds = [boss_speed(wave) for wave in range(1, 11)]
    intervals = [boss_attack_interval_ticks(wave) for wave in range(1, 11)]
    radii = [boss_radius(wave) for wave in range(1, 11)]

    assert all(later > earlier for earlier, later in zip(healths, healths[1:]))
    assert all(later > earlier for earlier, later in zip(damages, damages[1:]))
    assert all(later > earlier for earlier, later in zip(speeds, speeds[1:]))
    assert all(later > earlier for earlier, later in zip(radii, radii[1:]))
    assert all(
        later <= earlier for earlier, later in zip(intervals, intervals[1:])
    )
    # Even the wave-one boss is much tougher than a wave-one crawler.
    assert boss_max_health(1) > 26 * 3
    assert boss_damage(1) > 7


def test_a_wave_spawns_its_boss_only_after_regular_enemies_are_gone() -> None:
    session = start_session()
    assert session.snapshot.boss is None
    assert session.snapshot.boss_pending is True

    snapshot = session.snapshot
    empty = replace(
        snapshot,
        enemies=(),
        spawn_warnings=(),
        spawn_queue=(),
        spawn_timer_ticks=0,
    )
    session = GameSession.restore(empty)
    result = session.step()

    assert any(isinstance(event, BossAppeared) for event in result.events)
    spawned = result.snapshot.boss
    assert spawned is not None
    assert spawned.kind is EnemyKind.BOSS
    assert spawned.boss_wave == 1
    assert spawned.health == spawned.max_health == boss_max_health(1)
    assert result.snapshot.boss_pending is False


def test_the_boss_only_attacks_players_and_never_facilities() -> None:
    session = start_session()
    snapshot = session.snapshot
    turret = TurretSnapshot(
        turret_id=1,
        position=Vec2(560.0, 520.0),
        radius=20.0,
        health=120.0,
        max_health=120,
    )
    guarded = replace(
        snapshot,
        enemies=(),
        spawn_warnings=(),
        spawn_queue=(),
        spawn_timer_ticks=0,
        boss=boss(Vec2(480.0, 590.0)),
        boss_pending=False,
        turrets=(turret,),
    )
    session = GameSession.restore(guarded)
    generator_before = guarded.generator.health
    damaged_players = False
    slammed = False

    for _ in range(240):
        result = session.step()
        damaged_players = damaged_players or any(
            isinstance(event, PlayerDamaged) for event in result.events
        )
        slammed = slammed or any(
            isinstance(event, BossSlam) for event in result.events
        )
        assert result.snapshot.generator.health == generator_before
        assert result.snapshot.turrets[0].health == 120
        if damaged_players:
            break

    assert damaged_players
    assert slammed
    assert session.snapshot.guard.health < session.snapshot.guard.max_health


def test_a_boss_can_be_slashed_and_dies_without_paying_scrap() -> None:
    session = start_session()
    snapshot = session.snapshot
    placed = replace(
        snapshot,
        enemies=(),
        spawn_warnings=(),
        spawn_queue=(),
        spawn_timer_ticks=0,
        boss=boss(Vec2(480.0, 590.0)),
        boss_pending=False,
    )
    session = GameSession.restore(placed)

    result = session.step(InputFrame(guard=PlayerInput(attack_pressed=True)))
    damaged = result.snapshot.boss
    assert damaged is not None
    assert damaged.health == boss_max_health(1) - 34
    assert result.snapshot.scrap == 0

    for _ in range(120):
        result = session.step(
            InputFrame(guard=PlayerInput(attack_pressed=True))
        )
        if result.snapshot.boss is None:
            break
    assert result.snapshot.boss is None
    assert result.snapshot.phase is Phase.INTERMISSION
    assert result.snapshot.scrap == 0


def test_turret_power_upgrade_raises_damage_fire_rate_and_range() -> None:
    assert turret_attack_damage(0) == 20.0
    assert turret_attack_damage(1) == 25.0
    assert turret_attack_damage(3) == 35.0
    assert turret_attack_interval_ticks(0) == 33
    assert turret_attack_interval_ticks(1) == 30
    assert turret_attack_interval_ticks(3) == 25
    assert turret_range(0) == 320.0
    assert turret_range(3) == 380.0

    session = start_session()
    snapshot = session.snapshot
    levels = list(snapshot.upgrade_levels)
    levels[UPGRADE_INDEX[UpgradeKind.TURRET_POWER]] = 3
    turret = TurretSnapshot(
        turret_id=1,
        position=Vec2(480.0, 520.0),
        radius=20.0,
        health=120.0,
        max_health=120,
    )
    enemy = EnemySnapshot(
        enemy_id=1,
        kind=EnemyKind.CRAWLER,
        position=Vec2(600.0, 520.0),
        radius=14.0,
        health=200,
        max_health=200,
    )
    powered = replace(
        snapshot,
        enemies=(enemy,),
        spawn_warnings=(),
        spawn_queue=(),
        spawn_timer_ticks=0,
        turrets=(turret,),
        upgrade_levels=tuple(levels),
        boss_pending=False,
        boss=None,
    )
    session = GameSession.restore(powered)
    result = session.step()
    assert result.snapshot.enemies[0].health == 200 - 35


def test_combat_events_leave_short_lived_effects_in_the_snapshot() -> None:
    session = start_session()
    snapshot = session.snapshot
    enemy = EnemySnapshot(
        enemy_id=1,
        kind=EnemyKind.CRAWLER,
        position=Vec2(480.0, 590.0),
        radius=14.0,
        health=1,
        max_health=1,
    )
    prepared = replace(
        snapshot,
        enemies=(enemy,),
        spawn_warnings=(),
        spawn_queue=(),
        spawn_timer_ticks=0,
        boss_pending=False,
        boss=None,
    )
    session = GameSession.restore(prepared)
    result = session.step(InputFrame(guard=PlayerInput(attack_pressed=True)))
    kinds = {effect.kind for effect in result.snapshot.effects}
    assert EffectKind.HIT in kinds
    assert EffectKind.DEATH in kinds
    assert result.snapshot.phase is Phase.INTERMISSION
