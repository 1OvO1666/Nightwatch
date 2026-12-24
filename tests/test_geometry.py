from nightwatch.core import Vec2
from nightwatch.core.geometry import clip_segment_to_field


def test_clip_segment_to_field_reports_a_wall_hit_when_an_outside_start_crosses_the_field() -> None:
    end, hit_wall = clip_segment_to_field(
        Vec2(-28.0, 180.0),
        Vec2(1308.0, 180.0),
        1280.0,
        720.0,
    )

    assert hit_wall
    assert end == Vec2(1280.0, 180.0)


def test_clip_segment_to_field_allows_an_outside_start_to_enter() -> None:
    end, hit_wall = clip_segment_to_field(
        Vec2(-28.0, 180.0),
        Vec2(100.0, 200.0),
        1280.0,
        720.0,
    )

    assert not hit_wall
    assert end == Vec2(100.0, 200.0)


def test_clip_segment_to_field_stops_an_inside_start_at_the_wall() -> None:
    end, hit_wall = clip_segment_to_field(
        Vec2(100.0, 200.0),
        Vec2(1400.0, 200.0),
        1280.0,
        720.0,
    )

    assert hit_wall
    assert end == Vec2(1280.0, 200.0)


def test_clip_segment_to_field_ignores_a_segment_that_stays_outside() -> None:
    end, hit_wall = clip_segment_to_field(
        Vec2(-28.0, 180.0),
        Vec2(-28.0, 600.0),
        1280.0,
        720.0,
    )

    assert not hit_wall
    assert end == Vec2(-28.0, 600.0)
