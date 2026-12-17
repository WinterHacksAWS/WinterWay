"""Download the corridor's main roads from OpenStreetMap: python -m scripts.fetch_osm

Writes data/raw/osm-corridor.json, which is not committed. build_route.py keeps
only the ways it uses and commits those.
"""

import json

from scripts.common import CORRIDOR, RAW, fetch

OVERPASS = "https://overpass-api.de/api/interpreter"
BOX = "31.05,77.12,31.28,77.48"  # south, west, north, east


def main() -> None:
    classes = "|".join(CORRIDOR["road_classes"])
    places = ",".join(str(w["osm_place_node"]) for w in CORRIDOR["waypoints"])
    query = (
        "[out:json][timeout:170];"
        f'way["highway"~"^({classes})$"]({BOX});out meta geom;'
        f"node(id:{places});out meta;"
    )
    body = fetch(OVERPASS, {"data": query})
    content = json.loads(body)
    if "remark" in content or not content["elements"]:
        raise SystemExit(f"incomplete answer: {content.get('remark')}")
    RAW.mkdir(parents=True, exist_ok=True)
    (RAW / "osm-corridor.json").write_bytes(body)
    print(len(content["elements"]), "elements, OSM data as of", content["osm3s"]["timestamp_osm_base"])


if __name__ == "__main__":
    main()
