"""AP-12: the local API answers for any two places of the tiny MADE-UP area, with an INVENTED forecast.

AT-04, AT-05, AT-07, AT-09, AT-11 to AT-16, AT-19, AT-20 and AT-21. The real area is checked in
tests/test_area_real.py.
"""

import json
from types import SimpleNamespace
import logging
import shutil
import socket
from datetime import datetime, timedelta

import pytest

from backend.api import area_context
from backend.api.contract import validator
from backend.api.handler import handle
from backend.domain.road_search import distance_m
from tests.area_testing import FETCHED, area_data, open_area_gate, publish_invented_forecast
from tests.pilot_cases import CASES, CLOCK, comparable

AVALON, BROOK, CEDAR, DELTA = (76.5005, 32.0008), (76.6003, 32.0006), (76.7004, 31.9995), (76.7002, 32.1003)
SPEED_KMH = 28


@pytest.fixture(scope="module")
def data(tmp_path_factory):
    return area_data(tmp_path_factory.mktemp("area"))


@pytest.fixture
def gate(monkeypatch):
    open_area_gate(monkeypatch)
    area_context._contexts.clear()


def call(data, method, path, body=None, query=None, now=CLOCK):
    raw = b"" if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode())
    return handle(method, path, query or {}, raw, data, now=now)


def routes(data, origin, destination, **extra):
    body = {"schema_version": "ww.v1", "mode": "LIVE", "origin": dict(zip(("lon", "lat"), origin)),
            "destination": dict(zip(("lon", "lat"), destination)), **extra}
    return call(data, "POST", "/v1/routes", body)


def context(data, key, mode="LIVE"):
    return call(data, "POST", "/v1/context", {"schema_version": "ww.v1", "mode": mode, "route_key": key})


def trip(ctx, key, departure="09:00", stay=60, day="2026-12-19", origin=None, destination=None):
    ends = sorted(ctx["waypoints"], key=lambda w: w["chainage_m"])
    return {
        "schema_version": "ww.v1", "context_id": ctx["context_id"], "mode": "LIVE",
        "origin_waypoint_id": origin or ends[0]["waypoint_id"], "destination_waypoint_id": destination or ends[-1]["waypoint_id"],
        "travel_date_local": day, "departure_time_local": departure, "timezone": "Asia/Kolkata",
        "stay_minutes": stay, "vehicle_class": "UNSPECIFIED", "selected_delay_min": 0, "route_key": key,
    }


def planned(data, origin, destination, **kw):
    status, found = routes(data, origin, destination)
    assert status == 200, found
    option = next(o for o in found["options"] if o["selected"])
    status, ctx = context(data, option["route_key"])
    assert status == 200, ctx
    status, answer = call(data, "POST", "/v1/assess", trip(ctx, option["route_key"], **kw))
    assert status == 200, answer
    return found, option, ctx, answer


def test_routes_context_and_assess_fit_the_contract(data, gate):
    found, option, ctx, answer = planned(data, AVALON, CEDAR)
    validator("RoutesResponse").validate(found)
    validator("ContextResponse").validate(ctx)
    validator("AssessResponse").validate(answer)
    assert ctx["route_summary"]["facts"]["route_key"] == option["route_key"]
    assert {s["section"] for s in ctx["segments"]} == {"AREA_ROAD"}
    assert ctx["capabilities"]["any_route"]["area_version"] == found["area_version"]
    assert all("name" in p for p in ctx["weather_points"])
    assert answer["exposure_assessment"] == "ASSESSED"  # The owner's levels (E8) grade found roads too.


@pytest.mark.parametrize(("place", "status", "note"), [
    ((76.5300, 32.0009), 200, False),  # about 100 m from TR-1
    ((76.5300, 32.0081), 200, True),  # about 900 m: accepted, pointed out
    ((76.5300, 32.0270), 422, None),  # about 3 km: refused, with the nearest road offered
])
def test_distance_to_the_road(data, gate, place, status, note):
    """AT-04."""
    code, answer = routes(data, place, CEDAR)
    assert code == status
    if status == 200:
        assert answer["origin"]["far_from_road"] is note
        assert answer["origin"]["distance_to_road_m"] == pytest.approx(distance_m(*place, place[0], 32.0), abs=15)
    else:
        assert answer["code"] == "NO_ROAD_NEARBY" and answer["field"] == "origin"
        offer = answer["allowed_values"][0]
        assert 2_900 < offer["distance_to_road_m"] < 3_100
        assert answer["message"].startswith("The nearest main road is 3.0 km away.")
        # Taking the offer works.
        assert routes(data, tuple(offer["road_lon_lat"]), CEDAR)[0] == 200


def test_outside_the_area_is_refused_but_a_road_may_leave_it(data, gate):
    """AT-05."""
    code, answer = routes(data, (76.7900, 32.0500), CEDAR)
    assert code == 422 and answer["code"] == "OUTSIDE_AREA" and "Made-up test area" in answer["message"]
    code, found = routes(data, CEDAR, DELTA)
    lower = next(o for o in found["options"] if o["choice"] == "b")
    assert max(lon for lon, _ in lower["geometry_coordinates_lon_lat"]) > 76.76  # the outline's east edge


def test_a_high_road_is_offered_with_the_lower_one_selected(data, gate):
    """AT-09."""
    code, found = routes(data, CEDAR, DELTA)
    assert code == 200 and [o["choice"] for o in found["options"]] == ["b", "a"]
    lower, high = found["options"]
    assert lower["selected"] and not high["selected"]
    assert high["high_road"] and high["highest_point_m"] == 3200 and high["highest_point_place"] == "Test Pass"
    assert high["high_road_notice"].startswith("This road climbs to 3,200 m at Test Pass.")
    assert "can't tell you whether it is open" in high["high_road_notice"]
    assert not lower["high_road"] and lower["high_road_notice"] is None
    assert [p["name"] for p in high["passes"]] == ["Test Pass"]


def test_a_piece_without_a_height_never_hides_a_known_high_road(data, gate, monkeypatch):
    """AT-09 (review AP-21): a road known to climb over the limit keeps its notice and the lower road is still
    offered, even if another piece of it has no height."""
    from backend.io.area_route import find_routes, from_key

    index = area_context.area_index(data)
    before = find_routes(index, CEDAR, DELTA)
    high = next(o for o in before["options"] if o["high_road"])
    path, _ = from_key(index, high["route_key"])
    area = index.area
    heights = [area.terrain(c).height_cm for c in path.cells]
    low_cell = next(c for c, h in zip(path.cells, heights) if h is not None and h < max(x for x in heights if x is not None)
                    and not area.network.tunnel[c])
    real = type(area).terrain
    monkeypatch.setattr(type(area), "terrain", lambda self, c: SimpleNamespace(height_cm=None) if c == low_cell else real(self, c))
    after = find_routes(index, CEDAR, DELTA)
    assert len(after["options"]) == 2
    again = next(o for o in after["options"] if o["route_key"] == high["route_key"])
    assert again["high_road"] and again["highest_point_m"] == high["highest_point_m"] and again["high_road_notice"]


def test_trip_lengths(data, gate):
    """AT-11, with what the tiny area allows: a trip under 2 km is refused, a longer one works."""
    code, answer = routes(data, AVALON, (76.5150, 32.0003))
    assert code == 422 and answer["code"] == "TRIP_LENGTH_UNSUPPORTED"
    assert "WinterWay plans trips of 2 to 1000 km each way" in answer["message"]  # Every trip in Himachal (owner, 20 Dec)
    assert routes(data, AVALON, AVALON)[1]["code"] == "TRIP_LENGTH_UNSUPPORTED"
    assert routes(data, AVALON, (76.5250, 32.0003))[0] == 200


def test_a_late_trip_past_the_forecast_is_marked_as_today(data, gate):
    _, _, ctx, answer = planned(data, AVALON, CEDAR, day="2026-12-22", departure="18:00", stay=120)
    assert answer["missing"] and any("OUTSIDE_DATA_COVERAGE" in r for m in answer["missing"] for r in m["reasons"])


def test_times_are_worked_out_at_28_kmh(data, gate):
    """AT-12: for three roads, the times match a hand calculation."""
    for there, back in ((AVALON, CEDAR), (CEDAR, DELTA), (BROOK, DELTA)):
        found, option, _, answer = planned(data, there, back)
        leg = answer["outbound"]
        start = datetime.fromisoformat(leg["departure_utc"].replace("Z", "+00:00"))
        end = datetime.fromisoformat(leg["arrival_utc"].replace("Z", "+00:00"))
        expected = timedelta(hours=option["length_m"] / 1000 / SPEED_KMH)
        assert abs((end - start) - expected) <= timedelta(seconds=1)
        assert leg["length_m"] == pytest.approx(option["length_m"], abs=0.001)


def test_the_road_summary_adds_up(data, gate):
    """AT-08."""
    found, option, ctx, _ = planned(data, AVALON, CEDAR)
    facts = ctx["route_summary"]["facts"]
    assert sum(r["length_m"] for r in facts["roads"]) == pytest.approx(facts["length_m"], abs=0.001)
    assert sum(s["length_m"] for s in ctx["segments"]) == pytest.approx(facts["length_m"], abs=0.001)
    assert ctx["route_length_m"] == pytest.approx(facts["length_m"], abs=0.001)
    assert facts["tunnel_m"] == pytest.approx(sum(s["tunnel_m"] for s in ctx["segments"]), abs=0.001)
    assert 1_400 < facts["tunnel_m"] < 1_450  # the Test Tunnel
    assert [r["label"] for r in facts["roads"]] == ["TR-1", "PR-2"]
    assert len(ctx["waypoints"]) <= 8
    assert [w["name"] for w in sorted(ctx["waypoints"], key=lambda w: w["chainage_m"])][0] == "Avalon"


def test_terrain_gap_and_tunnel(data, gate):
    """AT-13: the gap gives "not available" there and nowhere else; the tunnel says it is a tunnel."""
    _, _, ctx, answer = planned(data, AVALON, CEDAR)
    traces = {t["trace_id"]: t for t in answer["traces"]}
    tunnel = {s["segment_id"] for s in ctx["segments"] if s["tunnel_m"] > 0}
    no_height = set()
    for traversal in answer["outbound"]["traversals"]:
        trace = traces[traversal["trace_id"]]
        terrain = trace["solar_terrain"]
        if traversal["segment_id"] in tunnel:
            assert any("tunnel" in a["detail"] for a in terrain["absent_values"])
        if terrain["samples_valid"] < terrain["samples_total"] and traversal["segment_id"] not in tunnel:
            no_height.add(traversal["segment_id"])
    assert len(no_height) == 1  # the one road piece made without terrain


def test_the_server_calls_nothing_while_planning(data, gate, monkeypatch):
    """AT-14: no weather, road or search service is asked."""
    def refuse(*args, **kwargs):
        raise AssertionError("a network call was made")

    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket.socket, "connect", refuse)
    planned(data, AVALON, DELTA)


def test_an_old_forecast_and_a_missing_hour_are_treated_as_today(tmp_path, gate):
    """AT-15."""
    data = area_data(tmp_path, forecast=False)
    from backend.io.area_asset import current_area, load_settings

    area = current_area(data / "areas", tuple(load_settings()["road"]["classes"]))
    publish_invented_forecast(data, area, gap=(0, 20))
    found, option, ctx, answer = planned(data, AVALON, CEDAR, departure="09:00")
    assert any(flag.startswith("GAP:") for flag in ctx["gap_flags"])
    # Weeks later the same forecast is out of date, exactly as on the stored road.
    late = CLOCK + timedelta(hours=30)
    code, aged = call(data, "POST", "/v1/assess", trip(ctx, option["route_key"], day="2026-12-20", departure="10:00"), now=late)
    assert code == 200
    stored = handle("POST", "/v1/assess", {}, json.dumps({**CASES["outbound-full"], "context_id": handle("GET", "/v1/context", {"mode": "LIVE"}, b"", data)[1]["context_id"], "travel_date_local": "2026-12-20", "departure_time_local": "10:00"}).encode(), data, now=late)[1]
    assert {t["freshness"] for t in aged["outbound"]["traversals"]} == {t["freshness"] for t in stored["outbound"]["traversals"]}
    # A large height difference between road and forecast point is given, for the site to mention.
    differences = [t["source_point"]["height_difference_m"] for t in (answer["traces"]) if "height_difference_m" in t["source_point"]]
    assert any(abs(d) > 300 for d in differences)


def test_an_old_route_key_gives_context_changed(data, gate):
    """AT-07."""
    _, found = routes(data, AVALON, CEDAR)
    key = found["options"][0]["route_key"]
    old = "tiny-r1-000000000000" + key[key.index(":"):]
    code, answer = context(data, old)
    assert code == 409 and answer["code"] == "CONTEXT_CHANGED"


def test_a_replay_is_unavailable_for_other_roads(data, gate):
    _, found = routes(data, AVALON, CEDAR)
    code, answer = context(data, found["options"][0]["route_key"], mode="HISTORICAL_REPLAY")
    assert code == 503 and answer["code"] == "REPLAY_UNAVAILABLE"


@pytest.mark.parametrize("body", [
    b"not json",
    b"[]",
    json.dumps({"schema_version": "ww.v1", "mode": "LIVE", "origin": {"lon": 76.5, "lat": 32.0}}).encode(),
    json.dumps({"schema_version": "ww.v1", "mode": "LIVE", "origin": {"lon": 76.5, "lat": 32.0},
                "destination": {"lon": 76.7, "lat": 32.0}, "name": "my home"}).encode(),
    json.dumps({"schema_version": "ww.v1", "mode": "LIVE", "origin": {"lon": 976.5, "lat": 32.0},
                "destination": {"lon": 76.7, "lat": 32.0}}).encode(),
    json.dumps({"schema_version": "ww.v1", "mode": "LIVE", "origin": {"lon": "76.5", "lat": 32.0},
                "destination": {"lon": 76.7, "lat": 32.0}}).encode(),
    json.dumps({"schema_version": "ww.v1", "mode": "LIVE", "origin": {"lon": 1e400, "lat": 32.0},
                "destination": {"lon": 76.7, "lat": 32.0}}).encode().replace(b"Infinity", b"1" + b"0" * 5000),
    b"{" + b'"x": 1,' * 4000 + b'"y": 2}',
])
def test_wrong_huge_extra_and_out_of_range_inputs_get_a_short_400(data, gate, body):
    """AT-20."""
    code, answer = call(data, "POST", "/v1/routes", body)
    assert code == 400 and answer["code"] == "VALIDATION_ERROR" and len(answer["message"]) <= 210


@pytest.mark.parametrize("key", ["x", "tiny:1:2", "a:b:c:d", "tiny-r1-6867148135f6:1:2:c", "../../etc:1:2:a",
                                 "tiny:1:2:a", "other-r1-6867148135f6:1:2:a"])
def test_a_wrong_route_key_is_refused(data, gate, key):
    """AT-20 (review AP-21): a key that isn't one is a 400. Only a real but older version is CONTEXT_CHANGED (AT-07)."""
    code, answer = context(data, key)
    assert (code, answer["code"]) == (400, "VALIDATION_ERROR")


def test_with_the_gate_closed_other_roads_are_unavailable(data, monkeypatch):
    """AT-21: closing any_route_public switches off other roads and only them."""
    open_area_gate(monkeypatch, False)
    area_context._contexts.clear()
    code, answer = routes(data, AVALON, CEDAR)
    assert code == 503 and answer["code"] == "AREA_UNAVAILABLE"
    assert "Shimla–Narkanda still works" in answer["message"]
    assert context(data, "tiny-r1-6867148135f6:1:121:a")[1]["code"] == "AREA_UNAVAILABLE"
    stored = handle("GET", "/v1/context", {"mode": "LIVE"}, b"", data)[1]
    assert "any_route" not in stored["capabilities"]


def test_with_the_gate_open_the_stored_trip_only_gains_the_capability(data, gate, not_assessed_release, earlier_window):
    """AT-01 with the gate open: the stored answers are the same, apart from capabilities.any_route.

    The reference answers were recorded under the rule-free release, so they are compared under it (as in
    tests/test_pilot_unchanged.py): E7 changes the grades on purpose, and E6 must not.
    """
    from tests.pilot_cases import run

    for name, (status, body) in run(data, handle).items():
        reference = json.loads((__import__("tests.pilot_cases", fromlist=["FIXTURES"]).FIXTURES / f"{name}.json").read_text(encoding="utf-8"))
        kind = "context" if name == "context" else "assess"
        assert (status, comparable(kind, body)) == (reference["status"], comparable(kind, reference["body"])), name
    stored = handle("GET", "/v1/context", {"mode": "LIVE"}, b"", data)[1]
    assert stored["capabilities"]["any_route"]["area_id"] == "tiny"


def test_damaged_area_data_is_unavailable_and_the_stored_trip_still_works(tmp_path, gate):
    data = area_data(tmp_path, forecast=False)
    version = json.loads((data / "areas" / "current.json").read_text())["area_version"]
    (data / "areas" / version / "terrain.bin.gz").write_bytes(b"broken")
    area_context._index.cache_clear()
    assert routes(data, AVALON, CEDAR)[1]["code"] == "AREA_UNAVAILABLE"
    assert handle("GET", "/v1/context", {"mode": "LIVE"}, b"", data)[0] == 200
    shutil.rmtree(data / "areas")
    assert routes(data, AVALON, CEDAR)[1]["code"] == "AREA_UNAVAILABLE"
    area_context._index.cache_clear()


def test_an_area_built_with_other_limits_is_unavailable(data, gate, monkeypatch):
    """Review AP-21: a config/areas.json changed after the build makes the area unavailable, so the server
    and the website never use different limits and a road key always names the same road (AT-07)."""
    from backend.io import area_asset, area_route

    real = area_asset.load_settings()
    changed = {**real, "limits": {**real["limits"], "high_road_m": 2500}}
    monkeypatch.setattr(area_route, "load_settings", lambda: changed)
    area_context._index.cache_clear()
    assert routes(data, AVALON, CEDAR)[1]["code"] == "AREA_UNAVAILABLE"
    assert area_context.light_capability(data) is None  # Nor is the area offered to the website.
    monkeypatch.setattr(area_route, "load_settings", area_asset.load_settings)  # undo() would close the gate too
    area_context._index.cache_clear()
    assert routes(data, AVALON, CEDAR)[0] == 200
    assert area_context.light_capability(data) is not None


def test_no_area_forecast_is_weather_unavailable(tmp_path, gate):
    data = area_data(tmp_path, forecast=False)
    area_context._index.cache_clear()
    _, found = routes(data, AVALON, CEDAR)
    code, answer = context(data, found["options"][0]["route_key"])
    assert code == 503 and answer["code"] == "WEATHER_UNAVAILABLE"
    area_context._index.cache_clear()


def test_the_area_context_id_has_the_route_key_and_the_stored_one_is_unchanged(data, gate, not_assessed_release):
    _, found = routes(data, CEDAR, DELTA)
    ids = {context(data, o["route_key"])[1]["context_id"] for o in found["options"]}
    assert len(ids) == 2
    stored = handle("GET", "/v1/context", {"mode": "LIVE"}, b"", data)[1]["context_id"]
    reference = json.loads((__import__("tests.pilot_cases", fromlist=["FIXTURES"]).FIXTURES / "context.json").read_text(encoding="utf-8"))
    assert stored == reference["body"]["context_id"]


def test_at_most_eight_area_contexts_are_kept(data, gate):
    places = [AVALON, BROOK, CEDAR, DELTA, (76.58, 32.03), (76.55, 32.0), (76.65, 32.0), (76.75, 32.0), (76.7, 32.05)]
    for there in places:
        for back in places[:3]:
            code, found = routes(data, there, back)
            if code == 200:
                context(data, found["options"][0]["route_key"])
    assert len(area_context._contexts) <= area_context.KEPT_CONTEXTS


def test_a_second_request_for_the_same_road_is_served_from_the_kept_context(data, gate, monkeypatch):
    """Review AP-21: the kept contexts are found again, although every request loads the rules anew."""
    area_context._contexts.clear()
    _, found = routes(data, AVALON, CEDAR)
    key = found["options"][0]["route_key"]
    built = []
    real = area_context._build
    monkeypatch.setattr(area_context, "_build", lambda *a, **k: built.append(1) or real(*a, **k))
    first, second = context(data, key), context(data, key)
    assert first == second and len(built) == 1


def test_logs_hold_no_position_place_or_route_key(data, gate, caplog):
    """AT-19: after 20 trips, no log line holds a position, a place name or a route key."""
    caplog.set_level(logging.DEBUG)
    keys, names = set(), set()
    places = [AVALON, BROOK, CEDAR, DELTA, (76.58, 32.03)]
    trips = 0
    for there in places:
        for back in places:
            if there == back or trips >= 20:
                continue
            code, found = routes(data, there, back)
            trips += 1
            if code != 200:
                continue
            for option in found["options"]:
                keys.add(option["route_key"])
                names.update(n for n in (found["origin"]["near_place"], found["destination"]["near_place"]) if n)
                status, ctx = context(data, option["route_key"])
                if status == 200:
                    call(data, "POST", "/v1/assess", trip(ctx, option["route_key"]))
    routes(data, (76.79, 32.05), CEDAR)  # a refusal, which is logged
    text = caplog.text
    assert trips == 20 and keys
    for secret in keys | names | {"76.5005", "32.0008", "76.79", "76.7004"}:
        assert secret not in text


def test_an_unexpected_error_is_logged_without_its_text(data, gate, caplog, monkeypatch):
    """AT-19 (review AP-21): an error whose text holds a position is logged by its type and place only."""
    def broken(*_):
        raise RuntimeError(f"stuck at {AVALON[0]} {AVALON[1]}")

    monkeypatch.setattr(area_context, "area_index", broken)
    caplog.set_level(logging.DEBUG)
    code, answer = routes(data, AVALON, CEDAR)
    assert code == 500 and "RuntimeError" in caplog.text and answer["correlation_id"] in caplog.text
    assert str(AVALON[0]) not in caplog.text and str(AVALON[0]) not in json.dumps(answer)


def test_a_notice_on_a_shared_road_blocks_both_trips_and_no_other(tmp_path, gate):
    """AT-16 with the tiny area: a made-up closure names a stored stretch and the made-up way 104 (TR-1),
    as if they were the same road. It blocks the stored trip over that stretch and the area trip over
    way 104, and not an area trip that avoids it."""
    from backend.io.area_asset import current_area, load_settings
    from scripts.publish_records import publish
    from tests.test_context_build import encode, notice, segment_ids

    data = area_data(tmp_path)
    area = current_area(data / "areas", tuple(load_settings()["road"]["classes"]))
    closure = notice(data) | {"start_utc": "2026-12-18T00:00:00Z", "end_utc": "2026-12-22T00:00:00Z", "osm_way_ids": [104]}
    publish(encode(closure), data / "evidence", segment_ids(data), area)
    area_context._contexts.clear()

    def blocked(answer):
        return any(t["accessibility"] == "CLOSED" and t["restrictions"] for t in answer["outbound"]["traversals"])

    _, _, _, over = planned(data, AVALON, CEDAR)
    _, _, _, around = planned(data, CEDAR, DELTA)
    stored_ctx = handle("GET", "/v1/context", {"mode": "LIVE"}, b"", data)[1]
    stored = handle("POST", "/v1/assess", {}, json.dumps({**CASES["outbound-full"], "context_id": stored_ctx["context_id"]}).encode(), data, now=CLOCK)[1]
    assert blocked(over) and not blocked(around) and blocked(stored)


def test_a_set_with_notices_but_no_match_for_the_area_is_refused(tmp_path, gate):
    from scripts.publish_records import publish
    from tests.test_context_build import encode, notice, segment_ids

    data = area_data(tmp_path)
    publish(encode(notice(data)), data / "evidence", segment_ids(data))  # published without the area
    area_context._contexts.clear()
    _, found = routes(data, AVALON, CEDAR)
    code, answer = context(data, found["options"][0]["route_key"])
    assert code == 503 and answer["code"] == "ROUTE_UNAVAILABLE"


def test_a_notice_naming_no_osm_way_is_never_skipped_on_an_area_road(tmp_path, gate):
    """AT-16 (review AP-21): a notice that names only stored stretches can't be placed on area roads, so it
    can't be published while an area exists, and a set holding one gives no area trip at all."""
    from backend.io.area_asset import current_area, load_settings
    from scripts.publish_records import publish
    from tests.test_context_build import encode, notice, segment_ids

    data = area_data(tmp_path)
    area = current_area(data / "areas", tuple(load_settings()["road"]["classes"]))
    with pytest.raises(SystemExit, match="osm_way_ids"):
        publish(encode(notice(data)), data / "evidence", segment_ids(data), area)
    before = sorted(p.name for p in (data / "evidence").iterdir())
    with pytest.raises(SystemExit, match="on no road"):  # A way number the area doesn't have
        publish(encode(notice(data) | {"osm_way_ids": [999_999_999]}), data / "evidence", segment_ids(data), area)
    assert sorted(p.name for p in (data / "evidence").iterdir()) == before  # Nothing was written
    # Written another way (a match listing it with no ways): still refused at answer time.
    version = publish(encode(notice(data) | {"osm_way_ids": [104]}), data / "evidence", segment_ids(data), area)
    match = data / "evidence" / version / "areas" / f"{area.version}.json"
    content = json.loads(match.read_text(encoding="utf-8"))
    for entry in content["matches"].values():
        entry["osm_way_ids"] = []
    match.write_text(json.dumps(content), encoding="utf-8")
    area_context._contexts.clear()
    _, found = routes(data, CEDAR, DELTA)
    code, answer = context(data, found["options"][0]["route_key"])
    assert code == 503 and answer["code"] == "ROUTE_UNAVAILABLE"


def test_the_local_preview_serves_other_roads_with_the_gate_closed_and_the_public_api_does_not(data, monkeypatch):
    """scripts/local_api.py, for building the website: the any-route gate in config stays closed."""
    open_area_gate(monkeypatch, False)
    from fastapi.testclient import TestClient

    from scripts.local_api import create_app

    area_context._contexts.clear()
    local = {"base_url": "http://127.0.0.1:8000", "client": ("127.0.0.1", 50000)}
    body = {"schema_version": "ww.v1", "mode": "LIVE", "origin": {"lon": AVALON[0], "lat": AVALON[1]},
            "destination": {"lon": CEDAR[0], "lat": CEDAR[1]}}
    preview = TestClient(create_app(data, True, clock=lambda: CLOCK), **local)
    found = preview.post("/v1/routes", json=body)
    assert found.status_code == 200
    key = found.json()["options"][0]["route_key"]
    ctx = preview.post("/v1/context", json={"schema_version": "ww.v1", "mode": "LIVE", "route_key": key})
    assert ctx.status_code == 200
    assert preview.get("/v1/context?mode=LIVE").json()["capabilities"]["any_route"]["area_id"] == "tiny"
    public = TestClient(create_app(data, False, clock=lambda: CLOCK), **local)
    assert public.post("/v1/routes", json=body).json()["code"] == "AREA_UNAVAILABLE"
    assert "any_route" not in public.get("/v1/context?mode=LIVE").json().get("capabilities", {})
    area_context._contexts.clear()
