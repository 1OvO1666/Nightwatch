from __future__ import annotations

from array import array

import pytest

from nightwatch.audio import (
    AudioPlayer,
    SOUND_NAMES,
    event_sound_name,
    synthesize_sound,
)
from nightwatch.core import (
    BloaterExploded,
    EnemyDefeated,
    GameLost,
    GameStarted,
    GameWon,
    GuardSlashed,
    HexChosen,
    HexKind,
    PlayerDowned,
    PlayerRevived,
    PulseFired,
    PulseHit,
    Role,
    UpgradeKind,
    UpgradePurchased,
    Vec2,
    WaveStarted,
)


def mapped_events() -> list[tuple[object, str]]:
    return [
        (GuardSlashed(Vec2(1.0, 2.0), Vec2(1.0, 0.0)), "slash"),
        (PulseFired(Vec2(1.0, 2.0), Vec2(0.0, 1.0)), "pulse"),
        (PulseHit(Vec2(3.0, 4.0)), "hit"),
        (BloaterExploded(7, Vec2(5.0, 6.0)), "explosion"),
        (
            UpgradePurchased(
                UpgradeKind.GUARD_DAMAGE, 1, 20, Role.GUARD
            ),
            "upgrade",
        ),
        (PlayerDowned(Role.ENGINEER), "downed"),
        (PlayerRevived(Role.GUARD), "revive"),
        (WaveStarted(2), "wave"),
        (GameWon(), "victory"),
        (GameLost(), "defeat"),
    ]


def test_every_required_sound_is_synthesized_from_code_without_audio_files() -> None:
    pcms: dict[str, bytes] = {}
    for name in SOUND_NAMES:
        pcm = synthesize_sound(name)
        samples = array("h")
        samples.frombytes(pcm)
        assert len(samples) > 1000
        assert max(samples) > 1000
        assert min(samples) < -1000
        pcms[name] = pcm

    assert set(SOUND_NAMES) == {
        "slash",
        "pulse",
        "hit",
        "explosion",
        "upgrade",
        "downed",
        "revive",
        "wave",
        "victory",
        "defeat",
    }
    assert len(set(pcms.values())) == len(SOUND_NAMES)


def test_stereo_mixer_sample_count_matches_the_requested_channels() -> None:
    mono = synthesize_sound("hit", sample_rate=22050, channels=1)
    stereo = synthesize_sound("hit", sample_rate=22050, channels=2)
    assert len(stereo) == 2 * len(mono)


def test_unknown_sound_name_is_rejected() -> None:
    with pytest.raises(ValueError):
        synthesize_sound("not-a-sound")


@pytest.mark.parametrize(("event", "expected"), mapped_events())
def test_critical_domain_events_map_to_their_sound(event, expected: str) -> None:
    assert event_sound_name(event) is expected


def test_title_or_result_start_also_plays_the_wave_open_sound() -> None:
    assert event_sound_name(GameStarted()) == "wave"


def test_choosing_a_hex_plays_the_upgrade_sound() -> None:
    assert event_sound_name(HexChosen(HexKind.FIRE, 2)) == "upgrade"


def test_events_without_a_sound_mapping_are_ignored() -> None:
    assert event_sound_name(EnemyDefeated(3, Vec2(0.0, 0.0))) is None


class _FakeSound:
    def __init__(self) -> None:
        self.plays = 0

    def play(self) -> None:
        self.plays += 1


def test_audio_player_plays_each_mapped_event_and_respects_mute() -> None:
    sounds = {name: _FakeSound() for name in SOUND_NAMES}
    audio = AudioPlayer(sounds=sounds)
    assert audio.available is True
    assert audio.muted is False

    events = [event for event, _ in mapped_events()]
    audio.play_events([*events, EnemyDefeated(1, Vec2(0.0, 0.0))])

    for name in SOUND_NAMES:
        assert sounds[name].plays == 1, name

    assert audio.toggle_mute() is True
    assert audio.muted is True
    audio.play_events(events)
    for name in SOUND_NAMES:
        assert sounds[name].plays == 1, name

    assert audio.toggle_mute() is False
    audio.play_events([PulseHit(Vec2(0.0, 0.0))])
    assert sounds["hit"].plays == 2
    assert sounds["slash"].plays == 1


def test_disabled_audio_player_is_safely_silent() -> None:
    audio = AudioPlayer(enabled=False)
    assert audio.available is False
    audio.play_events([PulseHit(Vec2(0.0, 0.0))])
    assert audio.toggle_mute() is True
    audio.play_events([PulseHit(Vec2(0.0, 0.0))])
