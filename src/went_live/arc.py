"""The arc of the tier meter: where a launched count sits on it, where each tier number sits, and the drawing.

The arc is not a straight scale. Each tier number sits at a fixed place on it (the first tier near the left end, the
middle tier at the top, the last tier at the right end) and a count between two tier numbers is placed in a straight
line between their places. So the filled part always ends at the place that belongs to the count."""
from __future__ import annotations

import math

from . import tiers as tiers_mod

# Where the first, second and third tier numbers sit on the arc: 0 is the left end, 1 the right end.
THREE_TIERS = (0.15, 0.5, 1.0)

# The drawing: a circle of radius R, seen from its centre; the arc runs from -HALF to +HALF degrees around the top.
# The ends sit half a line width (11) inside the picture, so the drawn arc is exactly as wide as its box.
WIDTH, HEIGHT, RADIUS, TOP = 1000.0, 170.0, 1500.0, 60.0
HALF_DEGREES = math.degrees(math.asin((WIDTH / 2 - 11.0) / RADIUS))
CENTRE_Y = TOP + RADIUS


def _places(count: int) -> tuple[float, ...]:
    return THREE_TIERS if count == 3 else tuple((i + 1) / count for i in range(count))


def scale(tier_list: list[dict] | None = None) -> list[tuple[float, float]]:
    """Pairs of (launched count, place on the arc), from the left end to the right end."""
    tier_list = tier_list if tier_list is not None else tiers_mod.load_tiers()["tiers"]
    return [(0.0, 0.0)] + [(float(t["launched"]), place) for t, place in zip(tier_list, _places(len(tier_list)))]


def position(count: float, tier_list: list[dict] | None = None) -> float:
    """The place on the arc for a launched count. Never below 0 or above 1."""
    points = scale(tier_list)
    count = max(0.0, min(float(count), points[-1][0]))
    for (a, pa), (b, pb) in zip(points, points[1:]):
        if count <= b:
            return pa + (pb - pa) * (count - a) / (b - a)
    return 1.0


def point(fraction: float) -> dict:
    """Drawing coordinates (in the 1000 wide picture) and the tilt in degrees of the arc at a place on it."""
    angle = -HALF_DEGREES + 2 * HALF_DEGREES * fraction
    rad = math.radians(angle)
    x, y = WIDTH / 2 + RADIUS * math.sin(rad), CENTRE_Y - RADIUS * math.cos(rad)
    return {"x": round(x, 2), "y": round(y, 2), "left": round(x / WIDTH * 100, 3), "top": round(y / HEIGHT * 100, 3),
            "tilt": round(angle, 2)}


def path() -> str:
    a, b = point(0.0), point(1.0)
    return f"M {a['x']} {a['y']} A {RADIUS} {RADIUS} 0 0 1 {b['x']} {b['y']}"


def ticks(tier_list: list[dict]) -> list[dict]:
    out = []
    for tier, place in zip(tier_list, _places(len(tier_list))):
        out.append({"name": tier["name"], "number": tier["launched"], "fraction": place, **point(place)})
    return out


def drawing(launched: int, tier_list: list[dict]) -> dict:
    """Everything the page needs to draw the arc for a launched count."""
    fraction = position(launched, tier_list)
    tip = point(fraction)
    marks = ticks(tier_list)
    for mark in marks:
        mark["show_number"] = abs(mark["fraction"] - fraction) > 0.08
    return {"path": path(), "fraction": round(fraction, 4), "tip": tip, "ticks": marks, "height": HEIGHT, "width": WIDTH}
