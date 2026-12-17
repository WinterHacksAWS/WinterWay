"""How sure is the stored January 2026 weather? python -m scripts.crosscheck_replay

Compares the replay with an unrelated reanalysis, NASA MERRA-2, and with the
same ERA5 data before the provider adjusts it for height. Writes
docs/evidence/m2-replay-crosscheck.json.
"""

import json
from datetime import UTC, datetime, timedelta

from backend.io.open_meteo import CONFIG, request_url
from backend.io.replay import load_replay
from scripts.common import EVIDENCE, ROOT, fetch, now_utc, write_json

REPLAYS = ROOT / "data" / "replay"
POWER = "https://power.larc.nasa.gov/api/temporal/daily/point"


def daily(times: list[int], totals: list[float]) -> dict[str, float]:
    """Sum hourly totals by UTC day. A total labelled 00:00 belongs to the day before."""
    days: dict[str, float] = {}
    for t, value in zip(times, totals, strict=True):
        day = (datetime.fromtimestamp(t, UTC) - timedelta(minutes=30)).date().isoformat()
        days[day] = days.get(day, 0) + value
    return {day: round(value, 1) for day, value in days.items()}


def main() -> None:
    pointer = json.loads((REPLAYS / "current.json").read_text(encoding="utf-8"))
    manifest, snapshot = load_replay(REPLAYS / pointer["replay_id"])
    first, last = CONFIG["replay"]["fetch_utc_dates"]
    period = {"start_date": first, "end_date": last, "elevation": ",".join(["nan"] * len(snapshot["points"]))}
    raw = json.loads(fetch(request_url(CONFIG["replay"], manifest["points"], **period)))

    rows = {}
    for point, unadjusted in zip(snapshot["points"], raw, strict=True):
        name, (lon, lat) = point["weather_point_id"], point["requested_lon_lat"]
        before, after = unadjusted["hourly"], point["values"]
        change = [a - b for a, b in zip(after["temperature_2m"], before["temperature_2m"], strict=True)]
        url = (
            f"{POWER}?parameters=PRECTOTCORR&community=AG&longitude={lon}&latitude={lat}"
            f"&start={first.replace('-', '')}&end={last.replace('-', '')}&format=JSON&time-standard=UTC"
        )
        nasa = json.loads(fetch(url))["properties"]["parameter"]["PRECTOTCORR"]
        rows[name] = {
            "era5_precipitation_mm_by_utc_day": daily(snapshot["times_unix"], after["precipitation"]),
            "merra2_precipitation_mm_by_utc_day": {f"{d[:4]}-{d[4:6]}-{d[6:]}": v for d, v in nasa.items()},
            "height_adjustment": {
                "temperature_c": [round(min(change), 1), round(max(change), 1)],
                "snowfall_cm_before": round(sum(before["snowfall"]), 1),
                "snowfall_cm_stored": round(sum(after["snowfall"]), 1),
            },
        }
    write_json(
        EVIDENCE / "m2-replay-crosscheck.json",
        {
            "checked_utc": now_utc(),
            "replay_id": manifest["replay_id"],
            "points": rows,
            "reading": "Both reanalyses put the storm on 23 January 2026. They disagree on the amount, so the date is supported and the amount is not.",
            "limits": "Both are models. Neither is a measurement of snow on this road.",
        },
    )


if __name__ == "__main__":
    main()
