"""Official alerts beside a trip (E9), on a real feed, record and outline saved on 20 December 2026."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from backend.api.alerts import alerts_public
from backend.api.contract import validator
from backend.io import cap_alerts
from backend.io.cap_alerts import Alerts, AlertsError, entries, inside, on_road, outlines, read, record

FILES = Path(__file__).parent / "fixtures" / "alerts"
REAL = "1797662056441014"
NOW = datetime(2026, 12, 20, 9, tzinfo=UTC)
LAHAUL, SHIMLA = (77.03, 32.57), (77.17, 31.10)


def saved(url):
    if url.endswith("rss_himachal.xml"):
        return (FILES / "feed.html").read_bytes()
    if "Polygon" in url:
        return (FILES / "outline.xml").read_bytes()
    text = (FILES / "cap.xml").read_text(encoding="utf-8")
    # The other entries of the saved feed were all over by then.
    return (text if REAL in url else text.replace("2026-12-20T17:30:00", "2026-12-18T17:30:00")).encode()


def test_the_real_alert_is_read_in_full():
    (alert,) = read(NOW, saved)
    assert (alert["alert_id"], alert["event"], alert["severity"], alert["above_m"]) == (REAL, "Avalanche", "Minor", 3000.0)
    assert alert["expires"] == datetime(2026, 12, 20, 12, tzinfo=UTC) and alert["issuer"] == "DGRE-Chandigarh"


def test_it_covers_its_districts_above_its_height_only():
    (alert,) = read(NOW, saved)
    assert on_road(alert, [(*LAHAUL, 3100.0)]) and on_road(alert, [(*LAHAUL, None)])
    assert not on_road(alert, [(*LAHAUL, 2900.0)]) and not on_road(alert, [(*SHIMLA, 3100.0)])
    assert on_road({**alert, "rings": None}, [(*SHIMLA, 3100.0)])  # No outline: shown, never hidden


def test_an_alert_that_is_over_is_not_listed():
    assert read(datetime(2026, 12, 20, 12, tzinfo=UTC), saved) == []


@pytest.mark.parametrize("change", [("Actual", "Test"), (">Alert<", ">Cancel<")])
def test_tests_and_cancellations_are_left_out(change):
    assert record((FILES / "cap.xml").read_text(encoding="utf-8").replace(*change).encode(), REAL) is None


@pytest.mark.parametrize("body", [b"<html>Service down</html>", b"", b"<html>CAP <a href='x/FetchXMLFile?id=1'>new layout</a></html>"])
def test_an_answer_that_is_not_the_feed_is_refused(body):
    with pytest.raises(AlertsError):
        entries(body)


@pytest.mark.parametrize("body", [b"<a", b"<!DOCTYPE a [<!ENTITY b 'c'>]><a>&b;</a>"])
def test_broken_or_unsafe_records_are_refused(body):
    with pytest.raises(AlertsError):
        record(body, REAL)


def test_a_source_that_fails_is_never_no_alerts():
    working, calls = [True], []

    def get(url):
        calls.append(url)
        if not working[0]:
            raise AlertsError("down")
        return saved(url)

    alerts = Alerts(get)
    assert len(alerts.current(NOW)[1]) == 1
    asked = len(calls)
    alerts.current(NOW + timedelta(minutes=9))
    assert len(calls) == asked  # Kept for ten minutes
    working[0] = False
    assert alerts.current(NOW + timedelta(minutes=30))[0] == NOW  # The last answer, with its own time
    assert alerts.current(NOW + timedelta(hours=2, minutes=1)) is None


class _Loaded:
    heights = {"a": 3100.0}
    response = {"segments": [{"segment_id": "a", "geometry_coordinates_lon_lat": [list(LAHAUL), list(LAHAUL), list(LAHAUL)]}]}


def ask(alerts, start="2026-12-20T10:00:00Z", end="2026-12-20T15:00:00Z"):
    request = {"schema_version": "ww.v1", "mode": "LIVE", "trip_start_utc": start, "trip_end_utc": end}
    answer = alerts_public(request, lambda r: _Loaded, NOW, alerts)
    validator("AlertsResponse").validate(json.loads(json.dumps(answer)))
    return answer


def test_the_answer_says_road_and_time_apart():
    (row,) = ask(Alerts(saved))["alerts"]
    assert row["on_road"] and row["during_trip"]
    (later,) = ask(Alerts(saved), "2026-12-21T02:00:00Z", "2026-12-21T09:00:00Z")["alerts"]
    assert later["on_road"] and not later["during_trip"]


def test_the_answer_says_when_it_could_not_check():
    def down(url):
        raise AlertsError("down")

    answer = ask(Alerts(down))
    assert (answer["state"], answer["checked_utc"], answer["alerts"]) == ("UNAVAILABLE", None, [])


def test_outlines_and_the_inside_check():
    assert all(len(r) >= 3 for r in outlines((FILES / "outline.xml").read_bytes()))
    square = [(0.0, 0.0), (2.0, 0.0), (2.0, 2.0), (0.0, 2.0)]
    assert inside(1, 1, square) and not inside(3, 1, square)


def test_only_the_fixed_government_host_is_asked():
    asked = []
    read(NOW, lambda url: (asked.append(url), saved(url))[1])
    assert asked and all(u.startswith(cap_alerts.HOST) for u in asked)
