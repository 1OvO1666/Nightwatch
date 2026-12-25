"""Save and restore the immutable game snapshot as JSON.

The save file is a small, versioned JSON document in the user's data
directory. Only the domain snapshot is stored: the renderer, audio and
keyboard adapter rebuild themselves around it after loading.
"""

from __future__ import annotations

from dataclasses import fields, is_dataclass
from enum import Enum
import json
import os
from pathlib import Path
from typing import Any

from .core import snapshot as snapshot_module
from .core.data import EnemyKind, UpgradeKind
from .core.geometry import Vec2
from .core.snapshot import GameSnapshot

SAVE_VERSION = 1


def default_save_path() -> Path:
    """Return the per-user save location without touching the repository."""
    if os.name == "nt":
        base = os.environ.get("APPDATA") or str(Path.home())
        return Path(base) / "Nightwatch" / "save.json"
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "nightwatch" / "save.json"


def _build_registries() -> tuple[dict[str, type], dict[str, type[Enum]]]:
    dataclasses: dict[str, type] = {"Vec2": Vec2}
    enums: dict[str, type[Enum]] = {
        EnemyKind.__name__: EnemyKind,
        UpgradeKind.__name__: UpgradeKind,
    }
    for value in vars(snapshot_module).values():
        if isinstance(value, type) and is_dataclass(value):
            dataclasses[value.__name__] = value
        elif isinstance(value, type) and issubclass(value, Enum):
            enums[value.__name__] = value
    return dataclasses, enums


_DATACLASSES, _ENUMS = _build_registries()


def _encode(value: Any) -> Any:
    if isinstance(value, Enum):
        return {"__enum__": type(value).__name__, "value": value.value}
    if is_dataclass(value):
        return {
            "__type__": type(value).__name__,
            "fields": {
                field.name: _encode(getattr(value, field.name))
                for field in fields(value)
            },
        }
    if isinstance(value, (tuple, list)):
        return [_encode(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise TypeError(f"cannot encode save value of type {type(value)!r}")


def _decode(value: Any) -> Any:
    if isinstance(value, list):
        return tuple(_decode(item) for item in value)
    if isinstance(value, dict):
        if "__enum__" in value:
            enum_type = _ENUMS[value["__enum__"]]
            return enum_type(value["value"])
        if "__type__" in value:
            dataclass_type = _DATACLASSES[value["__type__"]]
            fields_data = value.get("fields", {})
            return dataclass_type(
                **{name: _decode(item) for name, item in fields_data.items()}
            )
    return value


def encode_snapshot(snapshot: GameSnapshot) -> dict[str, Any]:
    """Return the JSON-ready payload for one snapshot."""
    return {"version": SAVE_VERSION, "snapshot": _encode(snapshot)}


def decode_snapshot(payload: dict[str, Any]) -> GameSnapshot:
    """Decode a save payload, rejecting unknown versions or shapes."""
    if not isinstance(payload, dict) or payload.get("version") != SAVE_VERSION:
        raise ValueError("unsupported save version")
    try:
        snapshot = _decode(payload["snapshot"])
    except (KeyError, TypeError) as error:
        raise ValueError("malformed save data") from error
    if not isinstance(snapshot, GameSnapshot):
        raise ValueError("save data is not a game snapshot")
    return snapshot


def save_snapshot(snapshot: GameSnapshot, path: Path | str | None = None) -> Path:
    """Write a snapshot to ``path`` atomically; return the path used."""
    target = Path(path) if path is not None else default_save_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".tmp")
    temporary.write_text(
        json.dumps(encode_snapshot(snapshot), ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    os.replace(temporary, target)
    return target


def load_snapshot(path: Path | str | None = None) -> GameSnapshot:
    """Read and decode a saved snapshot."""
    target = Path(path) if path is not None else default_save_path()
    payload = json.loads(target.read_text(encoding="utf-8"))
    return decode_snapshot(payload)
