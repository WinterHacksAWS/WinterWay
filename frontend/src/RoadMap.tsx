// The road as served by the API, over an OpenFreeMap background (owner decision,
// 18 December 2026). Without the background the road is still drawn.
import { type GeoJSONSource, LngLatBounds, type PositionAnchor, Map as MapView, Marker, NavigationControl, setWorkerUrl, type StyleSpecification } from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import "maplibre-gl/dist/maplibre-gl.css";
import { useEffect, useRef, useState } from "react";
import type { Accessibility, ContextResponse } from "./contract/ww.v1.ts";

setWorkerUrl(workerUrl);

const BACKGROUND = "https://tiles.openfreemap.org/styles/positron";

export interface RoadMapProps {
  context: ContextResponse;
  /** Official access per stretch. Stretches this trip does not use are missing. */
  access: Record<string, Accessibility>;
  selected: string;
  onSelect: (segmentId: string) => void;
}

const LABELS: Record<string, [PositionAnchor, [number, number]]> = { DHALLI: ["bottom", [0, -9]], NARKANDA: ["bottom-right", [-9, -5]] };
const COLOUR = ["match", ["get", "access"], "CLOSED", "#b3201f", "RESTRICTED", "#c25a00", "OPEN", "#1667b0", "UNKNOWN", "#47545e", "#a9b8c2"];

const road = ({ context, access, selected }: RoadMapProps) => ({
  type: "FeatureCollection" as const,
  features: context.segments.map((s) => ({
    type: "Feature" as const,
    properties: { id: s.segment_id, access: access[s.segment_id] ?? "NOT_TRAVELLED", selected: s.segment_id === selected },
    geometry: { type: "LineString" as const, coordinates: s.geometry_coordinates_lon_lat },
  })),
});

/** Puts the background under the road. Any failure leaves the plain ground, and is reported. */
async function addBackground(view: MapView, towns: string[], signal: AbortSignal, failed: () => void) {
  try {
    const answer = await fetch(BACKGROUND, { signal: AbortSignal.any([signal, AbortSignal.timeout(10_000)]) });
    if (!answer.ok) return failed();
    const style = await answer.json() as StyleSpecification;
    if (signal.aborted) return;
    const layers = style.layers.filter((l) => !("source-layer" in l && l["source-layer"] === "boundary")).map((l) =>
      // The trip's towns have their own labels.
      "source-layer" in l && l["source-layer"] === "place" && l.filter
        ? { ...l, filter: ["all", l.filter, ["!", ["in", ["get", "name:latin"], ["literal", towns]]]] as never } : l);
    view.setStyle({ ...style, layers }, {
      transformStyle: (plain, next) => ({
        ...next, sources: { ...next.sources, road: plain!.sources.road! },
        layers: [...next.layers, ...plain!.layers.filter((l) => "source" in l && l.source === "road")],
      }),
    });
  } catch { // Offline or blocked.
    if (!signal.aborted) failed();
  }
}

export default function RoadMap(props: RoadMapProps) {
  const { context, access, selected } = props;
  const box = useRef<HTMLDivElement>(null);
  const map = useRef<MapView | null>(null);
  const latest = useRef(props);
  latest.current = props;
  const [broken, setBroken] = useState(false);
  const [bare, setBare] = useState(false); // No background map.

  useEffect(() => {
    const bounds = new LngLatBounds();
    for (const s of context.segments) for (const point of s.geometry_coordinates_lon_lat) bounds.extend(point);
    const { _sw: sw, _ne: ne } = bounds;
    const gone = new AbortController();
    let view: MapView;
    try {
      view = new MapView({
        container: box.current!, bounds, maxBounds: [[sw.lng - 0.5, sw.lat - 0.5], [ne.lng + 0.5, ne.lat + 0.5]], fitBoundsOptions: { padding: { top: 40, bottom: 75, left: 40, right: 40 } },
        cooperativeGestures: true, dragRotate: false, attributionControl: {
          compact: false, customAttribution: 'Road © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>',
        },
        style: { version: 8, sources: {}, layers: [{ id: "ground", type: "background", paint: { "background-color": "#dfe8ee" } }] },
      });
    } catch { // No WebGL. The times do not depend on the map.
      setBroken(true);
      return;
    }
    map.current = view;
    setBare(false);
    // One lost tile leaves a background on screen, so tiles count only while none has arrived.
    let tiled = false;
    view.on("error", (event) => {
      if (!tiled && "sourceId" in event && event.sourceId !== "road") setBare(true);
    });
    view.on("sourcedata", (event) => {
      if (!event.tile || event.sourceId === "road") return;
      tiled = true;
      setBare(false);
    });
    view.addControl(new NavigationControl({ showCompass: false }), "top-left");
    for (const w of context.waypoints) {
      const starts = context.segments.find((s) => s.start_chainage_m === w.chainage_m);
      const place = starts?.geometry_coordinates_lon_lat[0] ?? context.segments.at(-1)!.geometry_coordinates_lon_lat.at(-1)!;
      const label = document.createElement("span");
      label.className = "town";
      label.textContent = w.name;
      // Below the road, except where that would be cut off or run into another name on a phone.
      const [anchor, offset] = LABELS[w.waypoint_id] ?? ["top-left", [9, 5]];
      new Marker({ element: label, anchor, offset }).setLngLat(place).addTo(view);
    }
    view.on("load", () => {
      view.addSource("road", { type: "geojson", data: road(latest.current) });
      const layout = { "line-cap": "round", "line-join": "round" } as const;
      view.addLayer({ id: "selected", type: "line", source: "road", filter: ["==", ["get", "selected"], true], layout, paint: { "line-color": "#ffd21f", "line-width": 18 } });
      view.addLayer({ id: "edge", type: "line", source: "road", layout, paint: { "line-color": "#fff", "line-width": 9 } });
      view.addLayer({ id: "road", type: "line", source: "road", layout, paint: { "line-color": COLOUR as never, "line-width": 5 } });
      void addBackground(view, context.waypoints.map((w) => w.name), gone.signal, () => setBare(true));
      view.on("click", ({ point: { x, y } }) => {
        const near = view.queryRenderedFeatures([[x - 12, y - 12], [x + 12, y + 12]], { layers: ["road"] })[0];
        const id = near?.properties.id as string | undefined;
        if (id && latest.current.access[id]) latest.current.onSelect(id);
      });
    });
    return () => { gone.abort(); map.current = null; view.remove(); };
  }, [context]);

  useEffect(() => {
    map.current?.getSource<GeoJSONSource>("road")?.setData(road(latest.current));
  }, [access, selected]);

  return broken
    ? <p className="map-missing">The map can't be drawn in this browser. The times still work.</p>
    : (
      <div>
        <div ref={box} className="map" role="region" aria-label="Map of the road" />
        {bare && <p className="fine map-note" role="status">Map background unavailable. The road is still drawn.</p>}
      </div>
    );
}
