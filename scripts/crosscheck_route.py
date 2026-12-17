"""Compare our route with an outside router: python -m scripts.crosscheck_route

Asks the public OSRM server for its own fastest car route between the same two
ends, with no hint about the towns between. OSRM also uses OpenStreetMap, so
this checks our path-finding and measuring, not the map data itself.
"""

import json

import numpy as np
from pyproj import Geod

from backend.io.route_asset import current_route
from scripts.common import EVIDENCE, ROUTES, fetch, now_utc, write_json

WGS84 = Geod(ellps="WGS84")


def metres_from_line(points: np.ndarray, line: np.ndarray) -> np.ndarray:
    """Distance from each point to the nearest place on a line, in local metres."""
    scale = np.array([111_320 * np.cos(np.radians(line[:, 1].mean())), 110_850])
    p, a, b = points * scale, line[:-1] * scale, line[1:] * scale
    step = b - a
    length = (step**2).sum(axis=1)
    nearest = []
    for point in p:
        share = np.clip(((point - a) * step).sum(axis=1) / length, 0, 1)
        nearest.append(np.sqrt(((a + step * share[:, None] - point) ** 2).sum(axis=1)).min())
    return np.array(nearest)


def main() -> None:
    asset = current_route(ROUTES)
    ours = np.array([p for s in asset.route.segments for p in asset.geometry[s.segment_id]])
    _, first = np.unique(ours, axis=0, return_index=True)
    ours = ours[np.sort(first)]
    length = asset.route.segments[-1].end_mm / 1000

    def ask(start, end):
        url = (
            f"https://router.project-osrm.org/route/v1/driving/{start[0]},{start[1]};{end[0]},{end[1]}"
            "?overview=full&geometries=geojson"
        )
        route = json.loads(fetch(url))["routes"][0]
        theirs = np.array(route["geometry"]["coordinates"])
        theirs = theirs[np.r_[True, (np.diff(theirs, axis=0) != 0).any(axis=1)]]
        return {
            "osrm_length_m": route["distance"],
            "difference_m": round(route["distance"] - length, 1),
            "farthest_osrm_point_from_our_line_m": round(float(metres_from_line(theirs, ours).max()), 1),
            "farthest_point_of_ours_from_osrm_line_m": round(float(metres_from_line(ours, theirs).max()), 1),
        }

    write_json(
        EVIDENCE / "m2-route-crosscheck.json",
        {
            "checked_utc": now_utc(),
            "route_version": asset.version,
            "our_length_m": length,
            "router": "router.project-osrm.org, car profile, fastest route, no intermediate stops given",
            "shimla_to_narkanda": ask(ours[0], ours[-1]),
            "narkanda_to_shimla": ask(ours[-1], ours[0]),
            "note": "Both sides use OpenStreetMap, so this does not independently prove the map data.",
        },
    )


if __name__ == "__main__":
    main()
