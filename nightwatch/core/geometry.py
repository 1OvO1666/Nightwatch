from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True, slots=True)
class Vec2:
    """An immutable two-dimensional vector."""

    x: float = 0.0
    y: float = 0.0

    def __add__(self, other: Vec2) -> Vec2:
        return Vec2(self.x + other.x, self.y + other.y)

    def __sub__(self, other: Vec2) -> Vec2:
        return Vec2(self.x - other.x, self.y - other.y)

    def __mul__(self, scalar: float) -> Vec2:
        return Vec2(self.x * scalar, self.y * scalar)

    def dot(self, other: Vec2) -> float:
        return self.x * other.x + self.y * other.y

    def length(self) -> float:
        return math.hypot(self.x, self.y)

    def normalized(self) -> Vec2:
        length = self.length()
        if length == 0.0:
            return Vec2()
        return Vec2(self.x / length, self.y / length)


ZERO = Vec2()
DOWN = Vec2(0.0, 1.0)


def segment_circle_entry(
    start: Vec2, end: Vec2, center: Vec2, radius: float
) -> float | None:
    """Return where a segment first enters a circle, or None if it misses."""
    direction = end - start
    offset = start - center
    a = direction.dot(direction)
    c = offset.dot(offset) - radius * radius
    if c <= 0.0:
        return 0.0
    if a == 0.0:
        return None
    b = 2.0 * offset.dot(direction)
    discriminant = b * b - 4.0 * a * c
    if discriminant < 0.0:
        return None
    root = math.sqrt(discriminant)
    t1 = (-b - root) / (2.0 * a)
    t2 = (-b + root) / (2.0 * a)
    if t1 > 1.0 or t2 < 0.0:
        return None
    return max(0.0, t1)
