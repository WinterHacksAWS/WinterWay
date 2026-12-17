"""M3 stage 5: sun position and terrain shade (R02, T02, contract SolarTerrain).

Roads, horizons and suns made up here are test inputs. The real-route cases check
shapes and contract rules only; they classify nothing.
"""

import math
import random
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta

import pytest

from backend.api.contract import validator
from backend.domain.shade import SegmentGeometry, ShadeConfig, horizon_at, solar_terrain
from backend.domain.solar import Sun, sun_at
from backend.io.route_asset import current_route
from backend.io.terrain_asset import current_terrain, segment_geometry
from scripts.common import ROOT, ROUTES
from tests import solar_reference as reference

CHECK = validator("SolarTerrain")
ROUTE = current_route(ROUTES)
LAND = current_terrain(ROOT / "data" / "terrain", ROUTE)
NOON = datetime(2026, 1, 22, 6, 30, tzinfo=UTC)  # About 12:00 in India.
NIGHT = datetime(2026, 1, 22, 18, 30, tzinfo=UTC)  # About midnight.


def valid(result: dict) -> dict:
    errors = [e.message for e in CHECK.iter_errors(result)]
    assert errors == [], (errors[:3], result)
    return result


def reasons(result: dict) -> dict:
    return {a["field"]: a["reason"] for a in result["absent_values"]}


# --- The sun itself -------------------------------------------------------------


def test_nrel_published_example():
    """SPA example: 17 October 2003, 12:30:30 MST at Golden, Colorado. True altitude, no refraction."""
    altitude, azimuth = sun_at(datetime(2003, 10, 17, 19, 30, 30, tzinfo=UTC)).at(-105.1786, 39.742476)
    assert altitude == pytest.approx(39.87205, abs=0.02)
    assert azimuth == pytest.approx(194.34024, abs=0.02)


def test_agrees_with_the_nrel_algorithm_over_a_winter():
    pd = pytest.importorskip("pandas")
    solar_position = pytest.importorskip("pvlib.solarposition")
    times = pd.date_range("2026-11-01", "2027-03-15", freq="97min", tz="UTC")
    worst_altitude = worst_azimuth = 0.0
    for lon, lat in (ROUTE.places["SHIMLA"], ROUTE.places["NARKANDA"]):
        truth = solar_position.spa_python(times, lat, lon, altitude=2400)
        for when, altitude, azimuth in zip(times.to_pydatetime(), truth.elevation.values, truth.azimuth.values):
            found, bearing = sun_at(when).at(lon, lat)
            worst_altitude = max(worst_altitude, abs(found - altitude))
            if -10 < altitude < 85:
                worst_azimuth = max(worst_azimuth, abs((bearing - azimuth + 180) % 360 - 180))
    # Regression limits just above the measured 0.0042 and 0.0055 degrees; the
    # owner has agreed no limit.
    assert worst_altitude < 0.006 and worst_azimuth < 0.008


def test_one_sunrise_and_one_sunset_each_day():
    lon, lat = ROUTE.places["THEOG"]
    day = datetime(2026, 1, 21, 18, 30, tzinfo=UTC)  # Midnight in India.
    up = [sun_at(day + timedelta(minutes=m)).at(lon, lat)[0] > 0 for m in range(1441)]
    changes = [i for i in range(1440) if up[i] != up[i + 1]]
    assert len(changes) == 2 and not up[0] and up[changes[0] + 1]
    rise, setting = (timedelta(minutes=c) for c in changes)
    assert timedelta(hours=6, minutes=30) < rise < timedelta(hours=8)
    assert timedelta(hours=17) < setting < timedelta(hours=18, minutes=30)


def test_only_utc_instants_are_looked_up():
    with pytest.raises(ValueError):
        sun_at(datetime(2026, 1, 1))


# --- Horizon interpolation ----------------------------------------------------


def test_the_horizon_wraps_through_north():
    angles = [0.0] * 72
    angles[0], angles[71] = 10.0, 20.0
    assert horizon_at(angles, 357.5) == pytest.approx(15)
    assert horizon_at(angles, 360) == horizon_at(angles, 0) == 10
    assert horizon_at(angles, -2.5) == pytest.approx(15)


def test_a_missing_bin_is_not_guessed():
    angles = [1.0] * 72
    angles[18] = None
    assert horizon_at(angles, 87.5) is None  # Needs bins 17 and 18.
    assert horizon_at(angles, 85.0) == 1.0  # Exactly on bin 17.


# --- A made-up segment with a controllable sun ---------------------------------


@dataclass(frozen=True)
class Sample:
    chainage_mm: int
    lon: float
    lat: float
    weight_mm: int = 250_000
    height_m: float | None = 2300.0
    horizon_deg: tuple = (10.0,) * 72
    patched_directions: tuple = (False,) * 72
    patched: bool = False


class FixedSun:
    """The same altitude and azimuth everywhere, or a chosen altitude per place."""

    def __init__(self, altitude, azimuth=180.0, by_place=None):
        self.altitude, self.azimuth, self.by_place = altitude, azimuth, by_place or {}

    def at(self, lon, lat):
        return self.by_place.get((lon, lat), self.altitude), self.azimuth


def suns(*by_offset):
    """A sun for the passage and 15, 30 and 45 minutes earlier."""
    table = {NOON - timedelta(minutes=15 * i): s for i, s in enumerate(by_offset)}
    return lambda instant: table[instant]


def steady(altitude, **options):
    sun = FixedSun(altitude, **options)
    return lambda instant: sun


POINTS = ((77.0, 31.0), (77.001, 31.0), (77.002, 31.0))
FOUR = tuple(Sample(i * 250_000 + 125_000, 77.0 + i * 0.0005, 31.0) for i in range(4))


def segment(samples=FOUR, terrain="terrain-test", tunnels=()):
    return SegmentGeometry(POINTS, POINTS[1], samples, len(samples), tunnels, terrain)


def test_open_sunshine():
    result = valid(solar_terrain(segment(), NOON, sun=steady(30)))
    assert (result["light"], result["shade_fraction"], result["recent_shade_fraction"]) == ("DAYLIGHT", 0, 0)
    assert (result["daylight_length_m"], result["samples_valid"], result["weak_terrain_fraction"]) == (1000, 4, 0)
    assert result["absent_values"] == []


@pytest.mark.parametrize("altitude, shaded", [(9.99, 1), (10.0, 1), (10.01, 0)])
def test_at_or_below_the_obstruction_is_shade(altitude, shaded):
    assert valid(solar_terrain(segment(), NOON, sun=steady(altitude)))["shade_fraction"] == shaded


def test_shade_is_weighted_by_road_length():
    samples = (replace(FOUR[0], horizon_deg=(40.0,) * 72, weight_mm=100_000), replace(FOUR[1], weight_mm=300_000))
    assert valid(solar_terrain(segment(samples), NOON, sun=steady(20)))["shade_fraction"] == pytest.approx(0.25)


def test_weak_ground_is_used_and_reported():
    samples = (replace(FOUR[0], patched=True), *FOUR[1:])
    result = valid(solar_terrain(segment(samples), NOON, sun=steady(30)))
    assert result["weak_terrain_fraction"] == 0.25 and result["shade_fraction"] == 0


def test_night_everywhere():
    result = valid(solar_terrain(segment(), NOON, sun=steady(-5)))
    assert (result["light"], result["daylight_length_m"]) == ("NIGHT", 0)
    assert result["shade_fraction"] is None and result["recent_shade_fraction"] is None
    assert set(reasons(result).values()) == {"NO_DAYLIGHT"}


def test_exactly_on_the_horizon_is_night():
    assert valid(solar_terrain(segment(), NOON, sun=steady(0.0)))["light"] == "NIGHT"
    assert valid(solar_terrain(segment(), NOON, sun=steady(1e-9)))["light"] == "DAYLIGHT"


def test_just_after_sunset_the_recent_shade_still_has_a_value():
    result = valid(solar_terrain(segment(), NOON, sun=suns(FixedSun(-1), FixedSun(2), FixedSun(5), FixedSun(20))))
    assert result["light"] == "NIGHT"
    assert result["recent_shade_fraction"] == pytest.approx(2 / 3)  # Two shaded times of three in daylight.


def test_recent_shade_leaves_out_night_positions():
    result = valid(solar_terrain(segment(), NOON, sun=suns(FixedSun(30), FixedSun(5), FixedSun(-1), FixedSun(-4))))
    assert result["recent_shade_fraction"] == 0.5


def test_daylight_on_the_road_but_at_no_sample():
    """A road point above the horizon between samples in night: shade cannot be measured."""
    sun = FixedSun(-0.001, by_place={POINTS[2]: 0.001})
    result = valid(solar_terrain(segment(), NOON, sun=lambda instant: sun))
    assert result["light"] == "DAYLIGHT" and result["shade_fraction"] is None
    assert set(reasons(result).values()) == {"NO_SAMPLE_IN_DAYLIGHT"}


def test_the_midpoint_never_decides_light():
    for midpoint in (-30.0, 30.0):
        sun = FixedSun(-5, by_place={POINTS[1]: midpoint})
        result = valid(solar_terrain(segment(samples=FOUR), NOON, sun=lambda i: sun))
        assert result["sun_altitude_deg"] == midpoint
        # POINTS[1] is a road point too, so here it is part of the maximum.
        assert result["light"] == ("DAYLIGHT" if midpoint > 0 else "NIGHT")
    off_road = SegmentGeometry((POINTS[0], POINTS[2]), POINTS[1], FOUR, 4, (), "t")
    sun = FixedSun(-5, by_place={POINTS[1]: 30.0})
    assert valid(solar_terrain(off_road, NOON, sun=lambda i: sun))["light"] == "NIGHT"


@pytest.mark.parametrize("missing_bin", [35, 36])
def test_a_missing_horizon_direction_withholds_shade(missing_bin):
    angles = tuple(None if i == missing_bin else 10.0 for i in range(72))
    samples = (replace(FOUR[0], horizon_deg=angles), *FOUR[1:])
    result = valid(solar_terrain(segment(samples), NOON, sun=steady(30, azimuth=177.0)))
    assert result["samples_valid"] == 3
    assert result["shade_fraction"] is None and result["recent_shade_fraction"] is None
    assert reasons(result)["shade_fraction"] == "TERRAIN_SAMPLES_INVALID"


@pytest.mark.parametrize("altitude", [30, -5])
def test_no_usable_sample_never_gives_a_zero(altitude):
    samples = tuple(replace(s, height_m=None) for s in FOUR)
    result = valid(solar_terrain(segment(samples), NOON, sun=steady(altitude)))
    assert result["samples_valid"] == 0 and result["weak_terrain_fraction"] is None
    assert result["shade_fraction"] is None and result["recent_shade_fraction"] is None


@pytest.mark.parametrize("altitude", [30, -5])
def test_without_terrain_only_the_sun_is_known(altitude):
    geometry = SegmentGeometry(POINTS, POINTS[1], (), 4, (), None)
    result = valid(solar_terrain(geometry, NOON, sun=steady(altitude)))
    assert result["light"] == ("DAYLIGHT" if altitude > 0 else "NIGHT")
    assert result["terrain_version"] is None and result["samples_valid"] is None
    assert result["shade_fraction"] is None and result["maximum_sun_altitude_deg"] == altitude


def test_a_failed_sun_calculation_is_unknown():
    def broken(instant):
        raise ValueError("no sun")

    result = valid(solar_terrain(segment(), NOON, sun=broken))
    assert result["light"] == "UNKNOWN" and result["maximum_sun_altitude_deg"] is None
    assert set(reasons(result).values()) == {"SOLAR_CALCULATION_UNAVAILABLE"}


def test_a_tunnel_sample_leaves_shade_unknown_until_decided():
    tunnel = ((0, 250_000),)  # Holds the first sample.
    result = valid(solar_terrain(segment(tunnels=tunnel), NOON, sun=steady(30)))
    assert result["shade_fraction"] is None and result["samples_valid"] == 3
    assert "excluded_tunnel_length_m" not in result
    assert "D5" in result["absent_values"][0]["detail"]


def test_tunnel_policies():
    tunnel = ((0, 250_000),)
    excluded = valid(solar_terrain(segment(tunnels=tunnel), NOON, ShadeConfig("EXCLUDE"), sun=steady(30)))
    assert (excluded["shade_fraction"], excluded["excluded_tunnel_length_m"], excluded["daylight_length_m"]) == (0, 250, 750)
    unknown = valid(solar_terrain(segment(tunnels=tunnel), NOON, ShadeConfig("UNKNOWN"), sun=steady(30)))
    assert unknown["shade_fraction"] is None
    with pytest.raises(ValueError):
        ShadeConfig("IGNORE")
    assert len({ShadeConfig(p).version for p in (None, "EXCLUDE", "UNKNOWN")}) == 3


# --- The application passes the earlier specification cases --------------------


class ReferenceSun:
    """A test sun given as a direction, seen through the application's interface."""

    def __init__(self, vector):
        self.vector = vector

    def at(self, lon, lat):
        return reference.altitude((lon, lat), self.vector), WEST


WEST = 270.0


def test_a_bend_between_samples_is_not_called_night():
    from tests.test_solar_line import BEND, samples, sun_reaching

    sun = ReferenceSun(sun_reaching(BEND, 0.0003))
    road = tuple(Sample(i * 250_000 + 125_000, lon, lat) for i, (lon, lat) in enumerate(samples(BEND)))
    geometry = SegmentGeometry(tuple(BEND), BEND[len(BEND) // 2], road, len(road), (), "t")
    assert max(sun.at(*p)[0] for p in samples(BEND)) <= 0  # Every sample is in night.
    result = valid(solar_terrain(geometry, NOON, sun=lambda i: sun))
    assert result["light"] == "DAYLIGHT"
    assert set(reasons(result).values()) == {"NO_SAMPLE_IN_DAYLIGHT"}


def test_the_application_takes_the_maximum_over_every_road_point():
    geometry = segment_geometry(ROUTE, LAND, "r1.s012")
    now = sun_at(NOON)
    result = solar_terrain(geometry, NOON)
    assert result["maximum_sun_altitude_deg"] == max(now.at(*p)[0] for p in ROUTE.geometry["r1.s012"])
    assert result["sun_altitude_deg"] == now.at(*ROUTE.midpoints["r1.s012"])[0]


def test_midpoints_lie_on_their_segment_halfway_by_distance():
    for s in ROUTE.route.segments:
        line, mid = ROUTE.geometry[s.segment_id], ROUTE.midpoints[s.segment_id]
        lengths = [reference_distance(a, b) for a, b in zip(line, line[1:])]
        walked = 0.0
        for (a, b), step in zip(zip(line, line[1:]), lengths):
            if reference_distance(a, mid) + reference_distance(mid, b) <= step + 0.5:
                walked += reference_distance(a, mid)
                break
            walked += step
        assert walked == pytest.approx(sum(lengths) / 2, rel=0.01), s.segment_id


def reference_distance(a, b):
    return math.acos(min(1.0, reference.dot(reference.vertical(a), reference.vertical(b)))) * 6_371_000


# --- The real route: every result obeys the contract ----------------------------


@pytest.mark.parametrize("config", [ShadeConfig(), ShadeConfig("EXCLUDE"), ShadeConfig("UNKNOWN")])
def test_every_real_segment_gives_a_contract_shaped_result(config):
    random.seed(5)
    winter = datetime(2026, 11, 1, tzinfo=UTC)
    seen = set()
    for s in ROUTE.route.segments:
        for with_terrain in (True, False):
            geometry = segment_geometry(ROUTE, LAND if with_terrain else None, s.segment_id)
            for _ in range(4):
                when = winter + timedelta(seconds=random.randrange(130 * 86400))
                seen.add(valid(solar_terrain(geometry, when, config))["light"])
    assert seen == {"DAYLIGHT", "NIGHT"}


def test_around_every_sunset_on_the_real_route_the_contract_holds():
    geometry = segment_geometry(ROUTE, LAND, "r1.s031")
    sunset = datetime(2026, 1, 22, 12, 0, tzinfo=UTC)
    states = [valid(solar_terrain(geometry, sunset + timedelta(seconds=10 * i)))["light"] for i in range(180)]
    assert states[0] == "DAYLIGHT" and states[-1] == "NIGHT"


def test_tunnel_segments_are_the_only_ones_withheld_by_day():
    withheld = [
        s.segment_id
        for s in ROUTE.route.segments
        if solar_terrain(segment_geometry(ROUTE, LAND, s.segment_id), NOON)["shade_fraction"] is None
    ]
    assert withheld == ["r1.s005"]  # The untagged part of Dhalli Tunnel holds one sample.


def test_a_round_trip_of_segments_is_fast_enough():
    """Measured time is reported in the run log; this only stops a large slowdown."""
    geometries = [segment_geometry(ROUTE, LAND, s.segment_id) for s in ROUTE.route.segments]
    start = datetime.now(UTC)
    for g in geometries + geometries:
        solar_terrain(g, NOON)
    assert datetime.now(UTC) - start < timedelta(seconds=5)
