"""Store one new live forecast and switch the app to it: python -m scripts.refresh_forecast

Three free Open-Meteo requests: one batch forecast for the five weather points
and the two model-run metadata files. Earlier forecasts are kept, and if the
new answer is refused the app stays on the one it has. Needs the owner's
approval each time. This is not the scheduled AWS ingestion (R12).

Unlike scripts.live_check, it leaves the M3 evidence reports alone.
"""

from datetime import datetime

from backend.api.context import load_context, packaged_rules
from backend.domain.timing import IST
from backend.io.open_meteo import WeatherError
from scripts.common import ROOT
from scripts.live_check import fetch_once


def main() -> None:
    stored = fetch_once()
    context = load_context(ROOT / "data", "LIVE", packaged_rules()).response  # Proves the app can use it.
    end = datetime.fromisoformat(context["data_end_utc"].replace("Z", "+00:00")).astimezone(IST)
    print(f"stored {stored['snapshot_folder']}; departures until {end:%d %B %Y, %H:%M} India time")


if __name__ == "__main__":
    try:
        main()
    except WeatherError as error:
        raise SystemExit(f"weather source rejected, the old forecast is still in use: {error}") from None
