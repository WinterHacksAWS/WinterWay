"""Official alerts beside one trip (E9): POST /v1/alerts. Kept apart from levels and road access, which they never change."""

from collections.abc import Callable
from datetime import UTC, datetime

from backend.domain.timing import iso_utc
from backend.io.cap_alerts import SOURCE, Alerts, on_road

from .boundary import parse_errors
from .context import Loaded
from .contract import validator

_source = Alerts()


def alerts_public(
    request: dict, load: Callable[[dict], Loaded], now: datetime | None = None, source: Alerts | None = None,
) -> dict:
    parse_errors(request, validator("AlertsRequest"))
    now = (now or datetime.now(UTC)).replace(microsecond=0)
    loaded = load(request)
    start, end = (datetime.fromisoformat(request[k].replace("Z", "+00:00")) for k in ("trip_start_utc", "trip_end_utc"))
    answer = (source or _source).current(now)
    if answer is None:  # Said as such, and never shown as "no alerts".
        return {"schema_version": "ww.v1", "state": "UNAVAILABLE", "checked_utc": None, "source": SOURCE, "alerts": []}
    checked, alerts = answer
    places = [(*line[len(line) // 2], loaded.heights.get(s["segment_id"]))
              for s in loaded.response["segments"] for line in (s["geometry_coordinates_lon_lat"],)]
    rows = [
        {
            **{k: a[k] for k in ("alert_id", "event", "severity", "headline", "instruction", "area", "issuer", "above_m", "url")},
            "starts_utc": iso_utc(a["starts"]), "expires_utc": iso_utc(a["expires"]),
            "on_road": on_road(a, places), "during_trip": a["starts"] < end and a["expires"] > start,
        }
        for a in alerts if a["expires"] > now
    ]
    rows.sort(key=lambda r: (not (r["on_road"] and r["during_trip"]), not r["on_road"], r["starts_utc"]))
    return {"schema_version": "ww.v1", "state": "CHECKED", "checked_utc": iso_utc(checked), "source": SOURCE, "alerts": rows}
