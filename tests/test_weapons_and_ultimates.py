from dataclasses import replace

from nightwatch.core import (
    EnemyKind,
    EnemySnapshot,
    EngineerUltimateUsed,
    GameSession,
    GuardSlashed,
    GuardUltimateUsed,
    InputFrame,
    Phase,
    PlayerInput,
    Vec2,
)
from nightwatch.core.data import (
    ENGINEER_ULTIMATE_COOLDOWN_TICKS,
    GUARD_ULTIMATE_COOLDOWN_TICKS,
    GUARD_WEAPON_KINDS,
    ENGINEER_WEAPON_KINDS,
    WeaponKind,
)
from helpers import start_session


def enemy(position: Vec2, health: int = 100, enemy_id: int = 1) -> EnemySnapshot:
    return EnemySnapshot(
        enemy_id=enemy_id,
        kind=EnemyKind.CRAWLER,
        position=position,
        radius=14.0,
        health=health,
        max_health=health,
    )


def restored_session(*enemies: EnemySnapshot) -> GameSession:
    base = start_session().snapshot
    snapshot = replace(
        base,
        enemies=enemies,
        spawn_warnings=(),
        spawn_queue=(),
    )
    return GameSession.restore(snapshot)


def test_switching_weapons_changes_damage_reach_and_arc() -> None:
    # The axe is heavier than the sword: more damage, wider cone.
    sword = restored_session(enemy(Vec2(480.0, 590.0)))
    result = sword.step(InputFrame(guard=PlayerInput(attack_pressed=True)))
    assert result.snapshot.guard.weapon is WeaponKind.SWORD
    assert result.snapshot.enemies[0].health == 100 - 34

    axe = restored_session(enemy(Vec2(480.0, 590.0)))
    result = axe.step(
        InputFrame(guard=PlayerInput(attack_pressed=True, weapon_select=1))
    )
    assert result.snapshot.guard.weapon is WeaponKind.AXE
    assert result.snapshot.enemies[0].health == 100 - 62

    # The spear reaches much farther than the sword.
    far = Vec2(480.0, 520.0 + 120.0)
    sword = restored_session(enemy(far))
    result = sword.step(InputFrame(guard=PlayerInput(attack_pressed=True)))
    assert result.snapshot.enemies[0].health == 100

    spear = restored_session(enemy(far))
    result = spear.step(
        InputFrame(guard=PlayerInput(attack_pressed=True, weapon_select=2))
    )
    assert result.snapshot.enemies[0].health == 100 - 25


def test_the_axe_hits_inside_its_wider_arc_where_the_sword_misses() -> None:
    # 70 degrees off the facing direction: outside sword (55), inside axe (78).
    sideways = Vec2(480.0 + 80.0 * 0.94, 520.0 + 80.0 * 0.34)
    sword = restored_session(enemy(sideways))
    result = sword.step(InputFrame(guard=PlayerInput(attack_pressed=True)))
    assert result.snapshot.enemies[0].health == 100

    axe = restored_session(enemy(sideways))
    result = axe.step(
        InputFrame(guard=PlayerInput(attack_pressed=True, weapon_select=1))
    )
    assert result.snapshot.enemies[0].health == 100 - 62


def test_switching_the_guard_weapon_cycle_covers_all_three_kinds() -> None:
    for index, kind in enumerate(GUARD_WEAPON_KINDS):
        session = restored_session()
        result = session.step(
            InputFrame(guard=PlayerInput(weapon_select=index))
        )
        assert result.snapshot.guard.weapon is kind


def test_the_scatter_gun_fires_five_spread_projectiles_and_the_cannon_hits_hard() -> None:
    far_enemy = enemy(Vec2(1100.0, 650.0), health=1000)
    scatter = restored_session(far_enemy)
    result = scatter.step(
        InputFrame(engineer=PlayerInput(attack_pressed=True, weapon_select=1))
    )
    projectiles = result.snapshot.projectiles
    assert result.snapshot.engineer.weapon is WeaponKind.SCATTER
    assert len(projectiles) == 5
    assert {round(projectile.direction.x, 3) for projectile in projectiles} != {
        0.0
    }
    assert all(projectile.damage == 8.0 for projectile in projectiles)
    assert all(projectile.speed == 720.0 for projectile in projectiles)
    assert result.snapshot.engineer.attack_cooldown_ticks == 36

    cannon = restored_session(enemy(Vec2(1100.0, 650.0), health=1000))
    result = cannon.step(
        InputFrame(engineer=PlayerInput(attack_pressed=True, weapon_select=2))
    )
    assert result.snapshot.engineer.weapon is WeaponKind.CANNON
    assert len(result.snapshot.projectiles) == 1
    assert result.snapshot.projectiles[0].damage == 44.0
    assert result.snapshot.engineer.attack_cooldown_ticks == 50


def test_each_engineer_weapon_has_a_distinct_identity() -> None:
    defaults = restored_session(enemy(Vec2(1100.0, 650.0), health=1000))
    result = defaults.step(
        InputFrame(engineer=PlayerInput(attack_pressed=True))
    )
    assert result.snapshot.engineer.weapon is WeaponKind.PULSE
    assert result.snapshot.projectiles[0].damage == 14.0

    for index, kind in enumerate(ENGINEER_WEAPON_KINDS):
        session = restored_session()
        result = session.step(
            InputFrame(engineer=PlayerInput(weapon_select=index))
        )
        assert result.snapshot.engineer.weapon is kind


def test_guard_ultimate_hits_everything_in_its_radius_and_starts_a_cooldown() -> None:
    session = restored_session(
        enemy(Vec2(480.0, 580.0), enemy_id=1),
        enemy(Vec2(480.0 + 80.0, 520.0), enemy_id=2),
        enemy(Vec2(900.0, 650.0), health=1000, enemy_id=3),
    )
    result = session.step(
        InputFrame(guard=PlayerInput(ultimate_pressed=True))
    )
    snapshot = result.snapshot

    assert any(isinstance(event, GuardUltimateUsed) for event in result.events)
    assert snapshot.guard.ultimate_cooldown_ticks == GUARD_ULTIMATE_COOLDOWN_TICKS
    # The two nearby enemies fall; the far one is outside the radius.
    assert len(snapshot.enemies) == 1
    assert snapshot.enemies[0].health == 1000
    assert snapshot.scrap > 0
    assert any(effect.kind.name.startswith("ULTIMATE_GUARD") for effect in snapshot.effects)

    # While on cooldown the ultimate cannot fire again.
    result = session.step(
        InputFrame(guard=PlayerInput(ultimate_pressed=True))
    )
    assert not any(
        isinstance(event, GuardUltimateUsed) for event in result.events
    )
    assert result.snapshot.guard.ultimate_cooldown_ticks == (
        GUARD_ULTIMATE_COOLDOWN_TICKS - 1
    )


def test_engineer_ultimate_has_a_bigger_radius_and_its_own_cooldown() -> None:
    session = restored_session(
        enemy(Vec2(800.0, 650.0), enemy_id=1),
        enemy(Vec2(1000.0, 520.0), enemy_id=2),
    )
    result = session.step(
        InputFrame(engineer=PlayerInput(ultimate_pressed=True))
    )
    snapshot = result.snapshot
    assert any(isinstance(event, EngineerUltimateUsed) for event in result.events)
    assert (
        snapshot.engineer.ultimate_cooldown_ticks
        == ENGINEER_ULTIMATE_COOLDOWN_TICKS
    )
    assert [remaining.health for remaining in snapshot.enemies] == [15, 15]
    assert snapshot.guard.ultimate_cooldown_ticks == 0


def test_the_guard_ultimate_comes_back_after_its_cooldown() -> None:
    session = restored_session(enemy(Vec2(900.0, 650.0), health=1000))
    result = session.step(
        InputFrame(guard=PlayerInput(ultimate_pressed=True))
    )
    assert result.snapshot.guard.ultimate_cooldown_ticks == (
        GUARD_ULTIMATE_COOLDOWN_TICKS
    )

    for _ in range(GUARD_ULTIMATE_COOLDOWN_TICKS):
        result = session.step(InputFrame(guard=PlayerInput(move=Vec2())))
    assert result.snapshot.guard.ultimate_cooldown_ticks == 0
    assert result.snapshot.phase is Phase.PLAYING

    result = session.step(
        InputFrame(guard=PlayerInput(ultimate_pressed=True))
    )
    assert any(isinstance(event, GuardUltimateUsed) for event in result.events)


def test_the_default_guard_attack_still_slashes_and_emits_the_same_event() -> None:
    session = restored_session(enemy(Vec2(480.0, 590.0)))
    result = session.step(InputFrame(guard=PlayerInput(attack_pressed=True)))
    assert any(isinstance(event, GuardSlashed) for event in result.events)
    assert result.snapshot.guard.weapon is WeaponKind.SWORD
