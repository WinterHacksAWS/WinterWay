"""The real Himachal Pradesh area in data/areas (AP-06, AP-07, AP-10, AP-12): places, known trips, high
roads, the way back, trip lengths and the Atal Tunnel. AT-02, AT-06, AT-08 to AT-11 and AT-13.

Forecasts here are INVENTED, in a temporary folder, only so that a trip can be answered; the real area
has no stored forecast yet (AP-22).
"""

import json

import pytest

from backend.api import area_context
from backend.api.handler import handle
from backend.io.area_route import AreaRouteError, find_routes, load_index
from tests.area_testing import area_data, open_area_gate
from tests.pilot_cases import CLOCK, ROOT

AREAS = ROOT / "data" / "areas"
if not (AREAS / "current.json").exists():
    pytest.skip("no built area in data/areas (python -m scripts.build_area)", allow_module_level=True)

# docs/ANY_ROUTE_PLAN.md section 10: positions, and the outside router's answers recorded there (km).
PLACES = {
    "Shimla": (77.1734, 31.1048), "Narkanda": (77.4606, 31.2549), "Kullu": (77.1095, 31.9579),
    "Manali": (77.1887, 32.2432), "Keylong": (77.0330, 32.5710), "Mandi": (76.9318, 31.7080),
    "Rampur": (77.6300, 31.4490), "Solan": (77.0967, 30.9045), "Kasauli": (76.9650, 30.8988),
}
PLAN_KM = {
    ("Kullu", "Manali"): 40.7, ("Manali", "Kullu"): 40.2, ("Manali", "Keylong"): 70.1, ("Mandi", "Kullu"): 70.5,
    ("Kullu", "Mandi"): 69.6, ("Mandi", "Manali"): 107.3, ("Manali", "Mandi"): 109.7, ("Shimla", "Rampur"): 124.4,
    ("Kasauli", "Shimla"): 75.6, ("Shimla", "Kasauli"): 72.2,
}
# Solan to Shimla (plan 51.7 and 48.1 km) is 15% and 9% shorter here: the router recorded in the plan goes
# through the towns' own streets for about 9 km at each end. Listed with its reason in
# docs/evidence/area-himachal-roads.md, for the person who checks the roads (AP-08).


@pytest.fixture(scope="module")
def index():
    return load_index(AREAS)


def place(index, name):
    found = [p for p in index.area.places if p["name"] == name or name in (p.get("other_names") or [])]
    assert len(found) == 1, (name, found)
    return found[0]


def at(index, name):
    p = place(index, name)
    return p["lon_e7"] / 1e7, p["lat_e7"] / 1e7


def chosen(found):
    return next(o for o in found["options"] if o["selected"])


@pytest.mark.parametrize(("spelling", "name"), [("Keylong", "Keylang"), ("Keylang", "Keylang"), ("Simla", "Shimla"), ("Narkanda", "Narkanda")])
def test_places_are_found_by_their_spellings(index, spelling, name):
    """AT-02 (AP-06)."""
    assert place(index, spelling)["name"] == name


def test_every_road_piece_has_a_forecast_point_and_a_height(index):
    area = index.area
    assert len(area.cell_point) == area.network.cells
    assert {area.points[i]["weather_point_id"] for i in set(area.cell_point)} <= {p["weather_point_id"] for p in area.points}
    assert all(area.terrain(c).height_cm is not None for c in range(0, area.network.cells, 97))


def test_a_height_read_alone_is_the_record_s_height(index):
    area = index.area
    assert all(area.height_cm(c) == area.terrain(c).height_cm for c in range(0, area.network.cells, 53))


def test_the_main_roads_inside_are_about_13300_km(index):
    """AT-06: the build stops if this is more than 5% off; the check is kept in the manifest."""
    check = next(c for c in index.area.manifest["checks"] if c["name"] == "main roads inside the area as expected")
    assert check["passed"] and "about 13300 km expected" in check["detail"]


@pytest.mark.parametrize(("there", "back"), sorted(PLAN_KM))
def test_known_trips_are_within_5_percent_of_the_plan(index, there, back):
    """Section 10 of the plan (AP-08, automatic part)."""
    found = find_routes(index, PLACES[there], PLACES[back])
    km = chosen(found)["length_m"] / 1000
    assert abs(km - PLAN_KM[there, back]) / PLAN_KM[there, back] <= 0.05, km


def test_shimla_to_narkanda_climbs_to_the_stored_road_s_highest_point(index):
    """AT-08: the highest point agrees with the stored road (2,723 m at Narkanda, AD-6)."""
    option = chosen(find_routes(index, PLACES["Shimla"], PLACES["Narkanda"]))
    assert (option["highest_point_m"], option["highest_point_place"]) == (2723, "Narkanda")
    assert not option["high_road"] and option["high_road_notice"] is None


def test_a_road_to_rohtang_pass_carries_the_notice(index):
    """AT-09: the notice names the pass and its height. No lower road reaches the pass, so there is one option."""
    found = find_routes(index, PLACES["Manali"], at(index, "Rohtang Pass"))
    assert len(found["options"]) == 1
    option = found["options"][0]
    assert option["high_road"] and option["highest_point_place"] == "Rohtang Pass"
    assert 3_900 < option["highest_point_m"] < 4_000
    assert option["high_road_notice"].startswith(f"This road climbs to {option['highest_point_m']:,} m at Rohtang Pass.")
    assert "can't tell you whether it is open" in option["high_road_notice"]


def test_jalori_pass_is_offered_beside_the_lower_road_which_is_selected(index):
    """AT-09, AR-08: Banjar to Ani crosses Jalori Galu (OSM alt_name "Jalori Pass") in 70 km. The lower road is
    203 km, so it can be offered only since the owner raised the trip limit from 150 to 1,000 km (AD-4, 20 December)."""
    found = find_routes(index, at(index, "Banjar"), at(index, "Ani"))
    assert [(o["choice"], o["selected"]) for o in found["options"]] == [("b", True), ("a", False)]
    lower, over = found["options"]
    assert not lower["high_road"] and lower["high_road_notice"] is None and lower["highest_point_m"] < 3_000
    assert 195 < lower["length_m"] / 1000 < 210 and 68 < over["length_m"] / 1000 < 72
    assert over["high_road"] and [p["name"] for p in over["passes"]] == ["Jalori Galu"]
    assert over["highest_point_place"] == "Jalori Galu" and over["high_road_notice"]


def test_the_way_back_differs_from_mandi_but_not_from_shimla(index):
    """AT-10."""
    assert chosen(find_routes(index, PLACES["Mandi"], PLACES["Kullu"]))["return_differs_m"] > 1_000
    assert chosen(find_routes(index, PLACES["Shimla"], PLACES["Rampur"]))["return_differs_m"] == 0


def test_trip_lengths(index):
    """AT-11, with AD-4 as the owner raised it on 20 December 2026 (2 to 1,000 km, so every trip in Himachal
    Pradesh): about 1 km is refused; 149.6 km (Mandi to Parwanoo) and 240 km (Shimla to Manali) work."""
    with pytest.raises(AreaRouteError) as refused:
        find_routes(index, PLACES["Shimla"], (77.1830, 31.1048))
    assert refused.value.code == "TRIP_LENGTH_UNSUPPORTED"
    assert "WinterWay plans trips of 2 to 1000 km each way." in str(refused.value)
    km = chosen(find_routes(index, PLACES["Mandi"], at(index, "Parwanoo")))["length_m"] / 1000
    assert 149 <= km <= 150
    km = chosen(find_routes(index, PLACES["Shimla"], PLACES["Manali"]))["length_m"] / 1000
    assert 239.5 <= km < 240.5


@pytest.fixture(scope="module")
def real_data(tmp_path_factory):
    return area_data(tmp_path_factory.mktemp("real"), fixture=AREAS)


def test_atal_tunnel_stretches_say_they_are_in_a_tunnel(real_data, monkeypatch):
    """AT-13 and AT-08: Manali to Keylong through the Atal Tunnel, answered with an INVENTED forecast."""
    open_area_gate(monkeypatch)
    area_context._contexts.clear()

    def post(path, body):
        return handle("POST", path, {}, json.dumps(body).encode(), real_data, now=CLOCK)

    status, found = post("/v1/routes", {"schema_version": "ww.v1", "mode": "LIVE", "origin": dict(zip(("lon", "lat"), PLACES["Manali"])),
                                        "destination": dict(zip(("lon", "lat"), PLACES["Keylong"]))})
    assert status == 200
    key = chosen(found)["route_key"]
    status, ctx = post("/v1/context", {"schema_version": "ww.v1", "mode": "LIVE", "route_key": key})
    assert status == 200, ctx
    tunnel = [s for s in ctx["segments"] if s["tunnel_m"] > 0]
    assert 9_000 < sum(s["tunnel_m"] for s in tunnel) < 9_300  # the Atal Tunnel is 9.02 km by its portals
    assert sum(s["tunnel_m"] for s in ctx["segments"]) == pytest.approx(ctx["route_summary"]["facts"]["tunnel_m"], abs=0.01)
    assert sum(s["length_m"] for s in ctx["segments"]) == pytest.approx(ctx["route_summary"]["facts"]["length_m"], abs=0.01)
    ends = sorted(ctx["waypoints"], key=lambda w: w["chainage_m"])
    request = {
        "schema_version": "ww.v1", "context_id": ctx["context_id"], "mode": "LIVE", "route_key": key,
        "origin_waypoint_id": ends[0]["waypoint_id"], "destination_waypoint_id": ends[-1]["waypoint_id"],
        "travel_date_local": "2026-12-19", "departure_time_local": "09:00", "timezone": "Asia/Kolkata",
        "stay_minutes": 60, "vehicle_class": "UNSPECIFIED", "selected_delay_min": 0,
    }
    status, answer = post("/v1/assess", request)
    assert status == 200, answer
    traces = {t["trace_id"]: t for t in answer["traces"]}
    inside = {s["segment_id"] for s in tunnel}
    for traversal in answer["outbound"]["traversals"]:
        details = [a["detail"] for a in traces[traversal["trace_id"]]["solar_terrain"]["absent_values"]]
        assert (traversal["segment_id"] in inside) == any("tunnel" in d for d in details)
    area_context._contexts.clear()
