"""Places, passes and forecast points (AP-06), on the tiny MADE-UP area and small made-up inputs.
The real area's places are checked in tests/test_area_real.py (AT-02)."""

import pytest

from backend.io.area_asset import current_area, load_settings
from scripts.area_places import display_name, forecast_points, kind_of, point_id, points_report, spellings
from tests.make_tiny_area import FIXTURE

CLASSES = tuple(load_settings()["road"]["classes"])


@pytest.fixture(scope="module")
def tiny():
    return current_area(FIXTURE, CLASSES)


def by_name(area, name):
    return [p for p in area.places if p["name"] == name]


def test_every_spelling_is_kept_once():
    tags = {"name": "केलांग", "name:en": "Keylang", "alt_name": "Keylong;Kyelang", "old_name": "Keylong", "name:hi": "केलांग"}
    assert spellings(tags) == ["केलांग", "Keylang", "Keylong", "Kyelang"]
    assert display_name(tags) == "Keylang"
    assert display_name({"name": "  Shimla   town "}) == "Shimla town"


@pytest.mark.parametrize(("tags", "kind"), [
    ({"place": "town"}, "town"), ({"place": "village"}, "village"), ({"place": "city"}, "city"),
    ({"place": "hamlet"}, None), ({"mountain_pass": "yes"}, "pass"), ({"natural": "saddle"}, "pass"), ({}, None),
])
def test_kinds(tags, kind):
    assert kind_of(tags) == kind


def test_tiny_places_inside_the_outline_and_passes_near_a_road(tiny):
    names = {p["name"] for p in tiny.places}
    assert {"Avalon", "Brook", "Cedar", "Delta", "Elm", "Test Pass", "Fir"} <= names
    assert "Outer" not in names  # outside the outline
    assert by_name(tiny, "Delta")[0]["other_names"] == ["Deltaganj", "Delta Bazar"]
    assert by_name(tiny, "Cedar")[0]["other_names"] == ["Cedarbury"]
    assert by_name(tiny, "Test Pass")[0]["kind"] == "pass"


def test_a_repeated_name_carries_its_nearest_town(tiny):
    elms = by_name(tiny, "Elm")
    assert len(elms) == 2 and {e["near"] for e in elms} == {"Avalon", "Cedar"}
    assert all(p["near"] is None for p in tiny.places if p["name"] != "Elm")


def test_point_ids_name_the_square():
    assert point_id((765, 320)) == "N32.0E076.5"
    assert point_id((779, 309)) == "N30.9E077.9"


def test_a_point_sits_at_the_middle_height_and_a_tie_goes_to_the_lower_id():
    middles = [(76.501, 32.05), (76.502, 32.05), (76.503, 32.05), (76.601, 32.05)]
    heights = [100_000, 300_000, 200_000, 150_000]
    content, report = forecast_points("t", middles, heights, [1_000_000] * 4, [], 0.1, 300)
    first, second = content["points"]
    assert (first["weather_point_id"], first["cell"], first["height_cm"]) == ("N32.0E076.5", 2, 200_000)
    assert second["weather_point_id"] == "N32.0E076.6"
    assert content["cell_point"] == [0, 0, 0, 1]
    # A piece exactly halfway between the two points takes the lower ID.
    halfway = ((first["lon_e7"] + second["lon_e7"]) / 2e7, 32.05)
    tied, _ = forecast_points("t", [*middles, halfway], [*heights, 150_000], [1_000_000] * 5, [], 0.1, 300)
    assert tied["cell_point"][-1] == 0
    # 3,000 m and 1,000 m are each 1,000 m from the 2,000 m point.
    assert report == {"points": 2, "road_km": 4.0, "km_over_difference_above": 1.0, "km_over_difference_below": 1.0, "km_height_unknown": 0.0}


def test_road_far_above_or_below_its_point_and_unknown_height_are_counted():
    middles = [(76.501, 32.05), (76.502, 32.05), (76.503, 32.05), (76.504, 32.05)]
    _, report = forecast_points("t", middles, [100_000, 140_000, 170_000, None], [2_000_000] * 4, [], 0.1, 300)
    # The point is at the middle height, 1,400 m: 1,000 m is 400 m below it, 1,700 m exactly 300 m above (not over).
    assert (report["km_over_difference_above"], report["km_over_difference_below"], report["km_height_unknown"]) == (0.0, 2.0, 2.0)


def test_every_tiny_road_piece_has_a_point_and_the_report_adds_up(tiny):
    assert len(tiny.cell_point) == tiny.network.cells
    text = points_report(tiny)
    assert f"{len(tiny.points)} points for" in text and "MADE" not in text
