from dataclasses import replace
import json

import pytest

from nightwatch.core import (
    EffectKind,
    EffectSnapshot,
    EnemyKind,
    EnemySnapshot,
    GameSession,
    InputFrame,
    Phase,
    PlayerInput,
    Vec2,
)
from nightwatch.savegame import (
    SAVE_VERSION,
    decode_snapshot,
    encode_snapshot,
    load_snapshot,
    save_snapshot,
)


def build_active_snapshot():
    session = GameSession()
    session.step(InputFrame(confirm_pressed=True))
    session.step(InputFrame(guard=PlayerInput(attack_pressed=True)))
    for _ in range(3):
        session.step()
    assert session.snapshot.phase is Phase.PLAYING
    return session.snapshot


def test_a_saved_snapshot_round_trips_and_continues_identically(tmp_path) -> None:
    snapshot = build_active_snapshot()
    assert snapshot.slash_effect is not None

    path = save_snapshot(snapshot, tmp_path / "save.json")
    restored = load_snapshot(path)

    assert restored == snapshot
    assert encode_snapshot(restored)["version"] == SAVE_VERSION

    session_one = GameSession.restore(snapshot)
    session_two = GameSession.restore(restored)
    for _ in range(12):
        frame = InputFrame(guard=PlayerInput(attack_held=True))
        one = session_one.step(frame)
        two = session_two.step(frame)
        assert one.events == two.events
        assert one.snapshot == two.snapshot


def test_decode_rejects_unknown_versions_and_garbage(tmp_path) -> None:
    with pytest.raises(ValueError):
        decode_snapshot({"version": SAVE_VERSION + 1, "snapshot": {}})
    with pytest.raises(ValueError):
        decode_snapshot({"version": SAVE_VERSION, "snapshot": {"bogus": 1}})

    bad = tmp_path / "broken.json"
    bad.write_text("not json", encoding="utf-8")
    with pytest.raises(ValueError):
        load_snapshot(bad)

    wrong_shape = tmp_path / "wrong.json"
    wrong_shape.write_text(
        json.dumps({"version": SAVE_VERSION, "snapshot": 12}), encoding="utf-8"
    )
    with pytest.raises(ValueError):
        load_snapshot(wrong_shape)

    with pytest.raises(FileNotFoundError):
        load_snapshot(tmp_path / "missing.json")


def test_boss_and_effect_state_round_trips_through_the_save_file(tmp_path) -> None:
    snapshot = build_active_snapshot()
    boss = EnemySnapshot(
        enemy_id=77,
        kind=EnemyKind.BOSS,
        position=Vec2(640.0, 430.0),
        radius=30.0,
        health=300,
        max_health=400,
        boss_wave=4,
        target_kind=None,
    )
    effect = EffectSnapshot(
        kind=EffectKind.ULTIMATE_GUARD,
        position=Vec2(640.0, 360.0),
        radius=170.0,
        remaining_ticks=11,
        max_ticks=22,
    )
    snapshot = replace(
        snapshot,
        boss=boss,
        boss_pending=False,
        effects=(effect,),
    )

    path = save_snapshot(snapshot, tmp_path / "boss-save.json")
    restored = load_snapshot(path)

    assert restored == snapshot
    assert restored.boss is not None
    assert restored.boss.boss_wave == 4
    assert restored.effects == (effect,)
