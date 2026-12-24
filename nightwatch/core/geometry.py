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


def clip_segment_to_field(
    start: Vec2,
    end: Vec2,
    width: float,
    height: float,
) -> tuple[Vec2, bool]:
    """Clip a segment to the field; report whether it exits through a wall."""
    delta = end - start
    t_enter = 0.0
    t_exit = 1.0
    for p, q in (
        (-delta.x, start.x),
        (delta.x, width - start.x),
        (-delta.y, start.y),
        (delta.y, height - start.y),
    ):
        if p == 0.0:
            if q < 0.0:
                return end, False
            continue
        ratio = q / p
        if p < 0.0:
            t_enter = max(t_enter, ratio)
        else:
            t_exit = min(t_exit, ratio)
    if t_enter > t_exit:
        return end, False

    start_inside = (
        0.0 <= start.x <= width and 0.0 <= start.y <= height
    )
    if start_inside:
        if t_exit < 1.0:
            return start + delta * max(0.0, t_exit), True
        return end, False
    if t_exit < 1.0:
        return start + delta * t_exit, True
    return end, False
