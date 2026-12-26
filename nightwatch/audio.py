"""Procedural sound effects for Nightwatch.

Every sound is synthesized from simple waveforms when the application starts.
No external audio files are loaded and no background music is played. The
player ignores rules entirely: it only consumes domain events and keeps the
mute flag in memory for the current process.
"""

from __future__ import annotations

from array import array
import math
import sys
from typing import Any, Iterable, Mapping

import pygame

from .core import (
    BloaterExploded,
    GameEvent,
    GameStarted,
    GameLost,
    GameWon,
    GuardUltimateUsed,
    GuardSlashed,
    HexChosen,
    EngineerUltimateUsed,
    PlayerDowned,
    PlayerRevived,
    PulseFired,
    PulseHit,
    UpgradePurchased,
    WaveStarted,
)

SAMPLE_RATE = 44100

SOUND_NAMES = (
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
)

_EVENT_SOUNDS: tuple[tuple[type[GameEvent], str], ...] = (
    (GuardSlashed, "slash"),
    (GuardUltimateUsed, "slash"),
    (EngineerUltimateUsed, "pulse"),
    (PulseFired, "pulse"),
    (PulseHit, "hit"),
    (BloaterExploded, "explosion"),
    (UpgradePurchased, "upgrade"),
    (HexChosen, "upgrade"),
    (PlayerDowned, "downed"),
    (PlayerRevived, "revive"),
    (GameStarted, "wave"),
    (WaveStarted, "wave"),
    (GameWon, "victory"),
    (GameLost, "defeat"),
)


def event_sound_name(event: GameEvent) -> str | None:
    """Return the sound effect name for a domain event, if it has one."""
    for event_type, name in _EVENT_SOUNDS:
        if isinstance(event, event_type):
            return name
    return None


# ---------------------------------------------------------------------------
# Synthesis
# ---------------------------------------------------------------------------


def _buffer(duration: float, sample_rate: int) -> list[float]:
    return [0.0] * max(1, int(duration * sample_rate))


def _oscillator(waveform: str, phase: float) -> float:
    if waveform == "sine":
        return math.sin(phase)
    if waveform == "square":
        return 1.0 if math.sin(phase) >= 0.0 else -1.0
    if waveform == "triangle":
        return (2.0 / math.pi) * math.asin(math.sin(phase))
    if waveform == "saw":
        return 2.0 * ((phase / math.tau) % 1.0) - 1.0
    raise ValueError(f"unknown waveform: {waveform!r}")


def _add_note(
    buffer: list[float],
    start: float,
    duration: float,
    frequency: float,
    *,
    end_frequency: float | None = None,
    volume: float = 0.2,
    waveform: str = "sine",
    attack: float = 0.005,
    decay: float = 1.2,
    sample_rate: int,
) -> None:
    first = int(start * sample_rate)
    count = min(int(duration * sample_rate), len(buffer) - first)
    if count <= 0:
        return
    end_frequency = frequency if end_frequency is None else end_frequency
    attack_samples = max(1, int(attack * sample_rate))
    phase = 0.0
    for index in range(count):
        fraction = index / max(1, count - 1)
        current_frequency = frequency + (
            end_frequency - frequency
        ) * fraction
        phase += math.tau * current_frequency / sample_rate
        envelope = min(1.0, (index + 1) / attack_samples) * (
            (1.0 - fraction) ** decay
        )
        buffer[first + index] += (
            _oscillator(waveform, phase) * volume * envelope
        )


def _add_noise(
    buffer: list[float],
    start: float,
    duration: float,
    *,
    volume: float = 0.15,
    decay: float = 1.4,
    seed: int = 0,
    sample_rate: int,
) -> None:
    first = int(start * sample_rate)
    count = min(int(duration * sample_rate), len(buffer) - first)
    if count <= 0:
        return
    state = (seed * 1103515245 + 12345) & 0xFFFFFFFF
    attack_samples = max(1, int(0.003 * sample_rate))
    for index in range(count):
        state = (state * 1664525 + 1013904223) & 0xFFFFFFFF
        noise = ((state >> 8) & 0xFFFF) / 32768.0 - 1.0
        fraction = index / max(1, count - 1)
        envelope = min(1.0, (index + 1) / attack_samples) * (
            (1.0 - fraction) ** decay
        )
        buffer[first + index] += noise * volume * envelope


def _make_slash(sample_rate: int) -> list[float]:
    buffer = _buffer(0.18, sample_rate)
    _add_note(
        buffer,
        0.0,
        0.16,
        900.0,
        end_frequency=280.0,
        volume=0.22,
        waveform="saw",
        attack=0.002,
        decay=1.4,
        sample_rate=sample_rate,
    )
    _add_noise(
        buffer,
        0.0,
        0.07,
        volume=0.12,
        decay=1.2,
        seed=1,
        sample_rate=sample_rate,
    )
    return buffer


def _make_pulse(sample_rate: int) -> list[float]:
    buffer = _buffer(0.18, sample_rate)
    _add_note(
        buffer,
        0.0,
        0.16,
        520.0,
        end_frequency=1240.0,
        volume=0.20,
        waveform="sine",
        attack=0.003,
        decay=1.1,
        sample_rate=sample_rate,
    )
    _add_note(
        buffer,
        0.0,
        0.12,
        1040.0,
        end_frequency=2480.0,
        volume=0.05,
        waveform="triangle",
        decay=1.6,
        sample_rate=sample_rate,
    )
    return buffer


def _make_hit(sample_rate: int) -> list[float]:
    buffer = _buffer(0.10, sample_rate)
    _add_note(
        buffer,
        0.0,
        0.09,
        1800.0,
        end_frequency=760.0,
        volume=0.15,
        waveform="square",
        attack=0.001,
        decay=2.0,
        sample_rate=sample_rate,
    )
    _add_noise(
        buffer,
        0.0,
        0.03,
        volume=0.08,
        decay=1.0,
        seed=2,
        sample_rate=sample_rate,
    )
    return buffer


def _make_explosion(sample_rate: int) -> list[float]:
    buffer = _buffer(0.55, sample_rate)
    _add_note(
        buffer,
        0.0,
        0.50,
        105.0,
        end_frequency=40.0,
        volume=0.32,
        waveform="sine",
        attack=0.002,
        decay=1.2,
        sample_rate=sample_rate,
    )
    _add_note(
        buffer,
        0.0,
        0.35,
        80.0,
        end_frequency=32.0,
        volume=0.12,
        waveform="triangle",
        decay=1.4,
        sample_rate=sample_rate,
    )
    _add_noise(
        buffer,
        0.0,
        0.45,
        volume=0.20,
        decay=1.6,
        seed=3,
        sample_rate=sample_rate,
    )
    return buffer


def _make_upgrade(sample_rate: int) -> list[float]:
    buffer = _buffer(0.52, sample_rate)
    for index, frequency in enumerate((523.25, 659.25, 783.99, 1046.5)):
        start = index * 0.085
        _add_note(
            buffer,
            start,
            0.16,
            frequency,
            volume=0.15,
            waveform="triangle",
            attack=0.003,
            decay=1.5,
            sample_rate=sample_rate,
        )
        _add_note(
            buffer,
            start,
            0.12,
            frequency * 2.0,
            volume=0.04,
            waveform="sine",
            decay=1.8,
            sample_rate=sample_rate,
        )
    return buffer


def _make_downed(sample_rate: int) -> list[float]:
    buffer = _buffer(0.55, sample_rate)
    _add_note(
        buffer,
        0.0,
        0.25,
        392.0,
        end_frequency=220.0,
        volume=0.20,
        waveform="saw",
        decay=1.2,
        sample_rate=sample_rate,
    )
    _add_note(
        buffer,
        0.15,
        0.38,
        220.0,
        end_frequency=98.0,
        volume=0.18,
        waveform="triangle",
        decay=1.2,
        sample_rate=sample_rate,
    )
    return buffer


def _make_revive(sample_rate: int) -> list[float]:
    buffer = _buffer(0.55, sample_rate)
    for start, duration, frequency in (
        (0.0, 0.16, 392.0),
        (0.11, 0.16, 523.25),
        (0.22, 0.28, 783.99),
    ):
        _add_note(
            buffer,
            start,
            duration,
            frequency,
            volume=0.16,
            waveform="triangle",
            decay=1.3,
            sample_rate=sample_rate,
        )
    _add_note(
        buffer,
        0.22,
        0.28,
        1568.0,
        volume=0.05,
        waveform="sine",
        decay=1.6,
        sample_rate=sample_rate,
    )
    return buffer


def _make_wave(sample_rate: int) -> list[float]:
    buffer = _buffer(0.55, sample_rate)
    _add_note(
        buffer,
        0.0,
        0.18,
        196.0,
        volume=0.18,
        waveform="square",
        attack=0.01,
        decay=1.0,
        sample_rate=sample_rate,
    )
    _add_note(
        buffer,
        0.18,
        0.30,
        293.66,
        volume=0.18,
        waveform="square",
        attack=0.01,
        decay=1.3,
        sample_rate=sample_rate,
    )
    _add_note(
        buffer,
        0.18,
        0.30,
        146.83,
        volume=0.10,
        waveform="triangle",
        decay=1.2,
        sample_rate=sample_rate,
    )
    return buffer


def _make_victory(sample_rate: int) -> list[float]:
    buffer = _buffer(1.0, sample_rate)
    for start, duration, frequency in (
        (0.0, 0.16, 523.25),
        (0.14, 0.16, 659.25),
        (0.28, 0.16, 783.99),
        (0.42, 0.52, 1046.5),
    ):
        _add_note(
            buffer,
            start,
            duration,
            frequency,
            volume=0.16,
            waveform="triangle",
            decay=1.0,
            sample_rate=sample_rate,
        )
    for frequency in (523.25, 659.25, 783.99):
        _add_note(
            buffer,
            0.42,
            0.52,
            frequency,
            volume=0.08,
            waveform="sine",
            decay=1.2,
            sample_rate=sample_rate,
        )
    return buffer


def _make_defeat(sample_rate: int) -> list[float]:
    buffer = _buffer(1.05, sample_rate)
    for start, duration, frequency, volume in (
        (0.0, 0.28, 329.63, 0.18),
        (0.24, 0.28, 277.18, 0.18),
        (0.48, 0.52, 220.0, 0.18),
        (0.48, 0.52, 110.0, 0.10),
    ):
        _add_note(
            buffer,
            start,
            duration,
            frequency,
            volume=volume,
            waveform="saw",
            decay=1.0,
            sample_rate=sample_rate,
        )
    return buffer


_BUILDERS = {
    "slash": _make_slash,
    "pulse": _make_pulse,
    "hit": _make_hit,
    "explosion": _make_explosion,
    "upgrade": _make_upgrade,
    "downed": _make_downed,
    "revive": _make_revive,
    "wave": _make_wave,
    "victory": _make_victory,
    "defeat": _make_defeat,
}


def synthesize_sound(
    name: str,
    *,
    sample_rate: int = SAMPLE_RATE,
    channels: int = 1,
) -> bytes:
    """Return raw signed 16-bit little-endian PCM for one named effect."""
    builder = _BUILDERS.get(name)
    if builder is None:
        raise ValueError(f"unknown sound: {name!r}")
    samples = builder(sample_rate)
    values = [
        int(max(-1.0, min(1.0, sample)) * 32767) for sample in samples
    ]
    if channels > 1:
        interleaved: list[int] = []
        for value in values:
            interleaved.extend([value] * channels)
        values = interleaved
    output = array("h", values)
    if sys.byteorder != "little":
        output.byteswap()
    return output.tobytes()


# ---------------------------------------------------------------------------
# Playback and mute state
# ---------------------------------------------------------------------------


class AudioPlayer:
    """Plays synthesized effects for domain events and remembers mute state."""

    def __init__(
        self,
        *,
        enabled: bool = True,
        sounds: Mapping[str, Any] | None = None,
    ) -> None:
        self.muted = False
        self.available = False
        self._sounds: dict[str, Any] = {}
        if sounds is not None:
            self._sounds = dict(sounds)
            self.available = True
            return
        if not enabled:
            return
        try:
            if pygame.mixer.get_init() is None:
                pygame.mixer.init(
                    frequency=SAMPLE_RATE,
                    size=-16,
                    channels=1,
                    buffer=512,
                )
            mixer = pygame.mixer.get_init()
            if mixer is None:
                return
            frequency, size, channels = mixer
            if size != -16:
                return
            self._sounds = {
                name: self._make_sound(name, frequency, channels)
                for name in SOUND_NAMES
            }
            self.available = True
        except (pygame.error, OSError):
            self._sounds = {}
            self.available = False

    @staticmethod
    def _make_sound(name: str, frequency: int, channels: int) -> Any:
        sound = pygame.mixer.Sound(
            buffer=synthesize_sound(
                name, sample_rate=frequency, channels=channels
            )
        )
        sound.set_volume(0.8)
        return sound

    def toggle_mute(self) -> bool:
        """Flip and return the in-memory mute flag."""
        self.muted = not self.muted
        return self.muted

    def play_events(self, events: Iterable[GameEvent]) -> None:
        """Play one effect for each recognised domain event while unmuted."""
        if self.muted or not self.available:
            return
        for event in events:
            name = event_sound_name(event)
            if name is None:
                continue
            sound = self._sounds.get(name)
            if sound is None:
                continue
            try:
                sound.play()
            except pygame.error:
                pass
