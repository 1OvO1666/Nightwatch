from __future__ import annotations

from dataclasses import dataclass

from .geometry import Vec2
from .data import HexKind, UpgradeKind
from .snapshot import (
    CatalogueFailure,
    HexOfferSnapshot,
    PlacementFailure,
    RepairTargetKind,
    Role,
)


@dataclass(frozen=True, slots=True)
class GameStarted:
    """A fresh game was started from the title screen."""


@dataclass(frozen=True, slots=True)
class GamePaused:
    """Active play was paused."""


@dataclass(frozen=True, slots=True)
class GameResumed:
    """A paused game resumed without losing simulation time."""


@dataclass(frozen=True, slots=True)
class ReturnedToTitle:
    """The session left play and reset itself to the title screen."""


@dataclass(frozen=True, slots=True)
class GuardSlashed:
    """The guard swung a cone attack."""

    position: Vec2
    facing: Vec2


@dataclass(frozen=True, slots=True)
class GuardUltimateUsed:
    """The guard unleashed the spinning ultimate."""

    position: Vec2


@dataclass(frozen=True, slots=True)
class EngineerUltimateUsed:
    """The engineer unleashed the overload pulse ultimate."""

    position: Vec2


@dataclass(frozen=True, slots=True)
class BossAppeared:
    """The wave's boss entered the field after the regular enemies fell."""

    wave: int
    position: Vec2


@dataclass(frozen=True, slots=True)
class BossSlam:
    """A boss landed a heavy blow on a player."""

    position: Vec2


@dataclass(frozen=True, slots=True)
class EnemyDefeated:
    """A monster was killed and its scrap reward was added to the shared pool."""

    enemy_id: int
    position: Vec2


@dataclass(frozen=True, slots=True)
class BloaterExploded:
    """A bloater's fuse ended and its area blast was resolved."""

    enemy_id: int
    position: Vec2


@dataclass(frozen=True, slots=True)
class PulseFired:
    """The engineer fired one pulse projectile."""

    position: Vec2
    direction: Vec2


@dataclass(frozen=True, slots=True)
class PulseHit:
    """A pulse projectile hit the first monster on its path and vanished."""

    position: Vec2


@dataclass(frozen=True, slots=True)
class IntermissionStarted:
    """A wave was cleared and the no-countdown intermission began."""

    wave: int


@dataclass(frozen=True, slots=True)
class GameWon:
    """The tenth wave was cleared and dawn arrived."""


@dataclass(frozen=True, slots=True)
class GameLost:
    """The generator reached zero health or the players can no longer fight."""


@dataclass(frozen=True, slots=True)
class PlayerReadyToggled:
    """A player toggled their ready state during an intermission."""

    role: Role
    ready: bool


@dataclass(frozen=True, slots=True)
class WaveStarted:
    """Both players readied and the next wave began."""

    wave: int


@dataclass(frozen=True, slots=True)
class PlayerDamaged:
    """A player took damage from a charger impact."""

    role: Role
    damage: int
    health: int


@dataclass(frozen=True, slots=True)
class PlayerDowned:
    """A player's health reached zero and they entered the downed state."""

    role: Role


@dataclass(frozen=True, slots=True)
class PlayerRevived:
    """A downed player was revived by their teammate."""

    role: Role


@dataclass(frozen=True, slots=True)
class ShieldBlocked:
    """The guard's raised shield blocked a charger impact or bloater blast."""

    role: Role


@dataclass(frozen=True, slots=True)
class GeneratorDamaged:
    """The generator took damage from a monster."""

    amount: int
    health: float


@dataclass(frozen=True, slots=True)
class TurretPlaced:
    """The engineer placed a fresh turret at their feet."""

    turret_id: int
    position: Vec2


@dataclass(frozen=True, slots=True)
class TurretPlacementRejected:
    """A turret placement request was refused without spending anything."""

    reason: PlacementFailure


@dataclass(frozen=True, slots=True)
class TurretFired:
    """A working turret shot the nearest monster in range."""

    turret_id: int
    position: Vec2
    target_id: int
    target_position: Vec2


@dataclass(frozen=True, slots=True)
class TurretDamaged:
    """A charger impact damaged a working turret."""

    turret_id: int
    damage: int
    health: float


@dataclass(frozen=True, slots=True)
class TurretDestroyed:
    """A turret reached zero health and became a wreck."""

    turret_id: int
    position: Vec2


@dataclass(frozen=True, slots=True)
class TurretRestored:
    """A wreck was repaired to full health and can fire again."""

    turret_id: int


@dataclass(frozen=True, slots=True)
class RepairStarted:
    """The engineer began channel-repairing a damaged facility."""

    kind: RepairTargetKind
    turret_id: int | None


@dataclass(frozen=True, slots=True)
class RepairStopped:
    """The engineer's channel-repair ended."""

    kind: RepairTargetKind
    turret_id: int | None


@dataclass(frozen=True, slots=True)
class CatalogueOpened:
    """The engineer opened the shared upgrade catalogue in the intermission."""


@dataclass(frozen=True, slots=True)
class CatalogueClosed:
    """The intermission upgrade catalogue was closed."""


@dataclass(frozen=True, slots=True)
class UpgradePurchased:
    """A player bought the next level of one upgrade with shared scrap."""

    kind: UpgradeKind
    level: int
    cost: int
    buyer: Role


@dataclass(frozen=True, slots=True)
class UpgradePurchaseRejected:
    """A player could not buy the highlighted upgrade."""

    kind: UpgradeKind
    reason: CatalogueFailure
    buyer: Role


@dataclass(frozen=True, slots=True)
class HexChoiceOpened:
    """Enough monsters were defeated and a shared Hex choice appeared."""

    offers: tuple[HexOfferSnapshot, ...]


@dataclass(frozen=True, slots=True)
class HexChosen:
    """The team picked one Hex augmentation."""

    kind: HexKind
    level: int


@dataclass(frozen=True, slots=True)
class HexChoiceSkipped:
    """The team skipped the pending Hex choice."""


GameEvent = (
    GameStarted
    | GamePaused
    | GameResumed
    | ReturnedToTitle
    | GuardSlashed
    | GuardUltimateUsed
    | EngineerUltimateUsed
    | BossAppeared
    | BossSlam
    | EnemyDefeated
    | BloaterExploded
    | PulseFired
    | PulseHit
    | IntermissionStarted
    | GameWon
    | GameLost
    | PlayerReadyToggled
    | WaveStarted
    | PlayerDamaged
    | PlayerDowned
    | PlayerRevived
    | ShieldBlocked
    | GeneratorDamaged
    | TurretPlaced
    | TurretPlacementRejected
    | TurretFired
    | TurretDamaged
    | TurretDestroyed
    | TurretRestored
    | RepairStarted
    | RepairStopped
    | CatalogueOpened
    | CatalogueClosed
    | UpgradePurchased
    | UpgradePurchaseRejected
    | HexChoiceOpened
    | HexChosen
    | HexChoiceSkipped
)
