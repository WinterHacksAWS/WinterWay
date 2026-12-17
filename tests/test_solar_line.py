"""The proposed rule for `light` (D11, readiness assessment 4.2), as specification tests.

No application code computes the sun yet; stage 5 must pass these with real code.
The reference is tests/solar_reference.py. Finite checks here illustrate the
derivation in the assessment; they are not the proof.
"""

import math
from pathlib import Path

import pytest

from backend.io.route_asset import current_route
from tests.solar_reference import (
    added,
    altitude,
    bent,
    both_ends_in_night,
    dot,
    interior_bound,
    light,
    on_line,
    scaled,
    sun_at,
    unit,
    vertical,
    worst_sun,
)

ROOT = Path(__file__).resolve().parents[1]
ROUTE = current_route(ROOT / "data" / "route")
EDGES = [
    (g.segment_id, a, b)
    for g in ROUTE.route.segments
    for a, b in zip(ROUTE.geometry[g.segment_id], ROUTE.geometry[g.segment_id][1:])
]
RADIUS = 6_371_000.0
WEST = 270.0


def bent_horizon():
    """The true altitude at which the default light bending gives an apparent altitude of 0."""
    low, high = -0.8333, 0.0
    for _ in range(200):
        middle = (low + high) / 2
        low, high = (middle, high) if bent(middle) <= 0 else (low, middle)
    return low


LEVELS = [(0.0, lambda a: a), (math.sin(math.radians(bent_horizon())), bent)]
LEVEL_IDS = ["true altitude", "with light bending"]


def move(place, azimuth, metres):
    lon, lat = place
    north = metres * math.cos(math.radians(azimuth)) / RADIUS
    east = metres * math.sin(math.radians(azimuth)) / (RADIUS * math.cos(math.radians(lat)))
    return (lon + math.degrees(east), lat + math.degrees(north))


def walk(start, *legs):
    line = [start]
    for azimuth, metres in legs:
        line.append(move(line[-1], azimuth, metres))
    return line


def length(line):
    return sum(math.acos(min(1.0, dot(vertical(a), vertical(b)))) * RADIUS for a, b in zip(line, line[1:]))


def along(line, metres):
    for a, b in zip(line, line[1:]):
        step = length([a, b])
        if metres <= step:
            return on_line(a, b, metres / step)
        metres -= step
    return line[-1]


def samples(line):
    """Placed as the route builder places them: equal shares, each at the middle of its share."""
    total = length(line)
    count = max(1, round(total / 250))
    return [along(line, (i + 0.5) * total / count) for i in range(count)]


def heights(points, sun, correct=lambda a: a):
    return [correct(altitude(p, sun)) for p in points]


def edge(lon_lat_a, lon_lat_b):
    """Finds a stored interval of the real route by its two road points."""
    return next(e for e in EDGES if e[1] == lon_lat_a and e[2] == lon_lat_b)


# --- The counterexample: both stored points in night, the line between them not ----

R1_S012 = edge((77.285407, 31.091438), (77.285794, 31.090773))


@pytest.mark.parametrize("level, correct", LEVELS, ids=LEVEL_IDS)
def test_both_ends_night_but_the_middle_is_not_on_the_real_route(level, correct):
    _, a, b = R1_S012
    sun = both_ends_in_night(a, b, level)
    ends = [dot(vertical(p), sun) for p in (a, b)]
    middle = dot(vertical(on_line(a, b, 0.5)), sun)
    assert max(ends) < level < middle
    assert abs(math.degrees(math.asin(sun[2]))) <= 23.44  # A sun the Earth really has.
    if level < 0:  # The same with the apparent altitude itself.
        assert max(heights((a, b), sun, correct)) <= 0 < heights([on_line(a, b, 0.5)], sun, correct)[0]
    # The proposed rule therefore says NIGHT, which is about the two stored points only.
    assert light(heights((a, b), sun, correct)) == "NIGHT"
    assert middle - level <= interior_bound(a, b, level)


def test_a_two_kilometre_line_can_do_the_same():
    a = (77.3, 31.25)
    b = move(a, 30, 2000)
    sun = both_ends_in_night(a, b)
    assert max(dot(vertical(p), sun) for p in (a, b)) < 0 < dot(vertical(on_line(a, b, 0.5)), sun)
    assert math.degrees(interior_bound(a, b)) < 5.1e-7


def test_on_a_great_circle_night_is_convex_only_when_the_level_is_not_above_zero():
    a = (77.3, 31.25)  # 2 km apart, so that the effect above zero stands clear of rounding.
    b = move(a, 30, 2000)
    up_a, up_b = vertical(a), vertical(b)
    arc = [unit(added(scaled(up_a, 1 - t), scaled(up_b, t))) for t in [i / 40 for i in range(41)]]
    for level in (0.0, LEVELS[1][0]):
        sun = worst_sun(a, b, level)
        assert max(dot(r, sun) for r in arc) <= level + 1e-15
    above = 4.4e-5  # Night ends just above a true altitude of 0 once the observer's distance from the centre counts.
    sun = worst_sun(a, b, above)
    assert dot(arc[20], sun) - above > 1e-13 and max(dot(arc[i], sun) for i in (0, 40)) <= above + 1e-15


def test_no_real_interval_exceeds_its_derived_bound():
    excess = []
    for _, a, b in EDGES:
        sun = worst_sun(a, b)
        top = max(dot(vertical(on_line(a, b, i / 16)), sun) for i in range(17))
        assert top <= interior_bound(a, b) + 5e-16
        excess.append(top)
    assert len(EDGES) == 2308 and max(excess) > 0


# --- Shade samples are not enough; stored road points are ----------------------

START = (77.3, 31.15)
BEND = walk(START, (0, 435), (WEST, 120), (80, 1), (90, 119), (0, 800))  # A hairpin towards the evening sun.


def sun_reaching(line, peak, azimuth=WEST):
    """A sun whose highest altitude at the stored points of `line` is `peak` degrees."""
    flat = max(heights(line, sun_at(START, 0, azimuth)))
    return sun_at(START, peak - flat, azimuth)


@pytest.mark.parametrize("peak", [0.0001, 0.0003, 0.0005])
def test_daylight_between_two_samples_is_not_called_night(peak):
    """This bend puts the road 0.000536 degrees higher than its highest sample."""
    sun = sun_reaching(BEND, peak)
    assert light(heights(BEND, sun)) == "DAYLIGHT"
    assert light(heights(samples(BEND), sun)) == "NIGHT"  # The earlier rule was wrong here.


@pytest.mark.parametrize("azimuth", [WEST, 90.0])
def test_daylight_at_a_segment_end_is_not_called_night(azimuth):
    line = walk(START, *[(WEST, 100)] * 12)
    sun = sun_reaching(line, 0.0002, azimuth)
    assert light(heights(line, sun)) == "DAYLIGHT"
    assert light(heights(samples(line), sun)) == "NIGHT"


def test_sun_exactly_on_the_horizon_is_night():
    assert [light([0.0]), light([-0.0]), light([math.nextafter(0.0, 1.0)])] == ["NIGHT", "NIGHT", "DAYLIGHT"]


@pytest.mark.parametrize("missing", [None, float("nan")])
def test_one_missing_point_makes_it_unknown(missing):
    assert light([-1.0, missing, -2.0]) == "UNKNOWN"
    assert light([5.0, missing]) == "UNKNOWN"


def test_sample_spacing_is_not_exactly_250_metres():
    longest = max(s.weight_mm for s in ROUTE.samples) / 1000
    assert 250 < longest <= 281.25


# --- Light bending, as pvlib does it ---------------------------------------------


def test_light_bending_never_lowers_a_higher_sun():
    values = [bent(-2 + i * 1e-4) for i in range(70_001)]
    assert all(b >= a for a, b in zip(values, values[1:]))
    assert -0.58 < bent_horizon() < -0.56


def test_reference_light_bending_matches_pvlib():
    spa = pytest.importorskip("pvlib.spa")
    for x in [-2 + i * 0.013 for i in range(600)]:
        assert bent(x) == pytest.approx(x + float(spa.atmospheric_refraction_correction(1013.25, 12.0, x, 0.5667)), abs=1e-12)


def test_reference_altitudes_match_pvlib_along_the_route():
    pd = pytest.importorskip("pandas")
    solar = pytest.importorskip("pvlib.solarposition")
    times = pd.date_range("2026-01-22 06:30", "2026-01-22 18:30", freq="37min", tz="Asia/Kolkata")
    at = solar.spa_python(times, START[1], START[0], altitude=2400)
    for place in (ROUTE.geometry["r1.s001"][0], ROUTE.geometry["r1.s040"][-1]):
        truth = solar.spa_python(times, place[1], place[0], altitude=2400).elevation.values
        for i, (e, z) in enumerate(zip(at.elevation.values, at.azimuth.values)):
            assert altitude(place, sun_at(START, e, z)) == pytest.approx(truth[i], abs=1e-4)
