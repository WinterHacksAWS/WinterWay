// E6. "Pick on map" (AR-03, AR-05): the whole area, moved and zoomed freely, then a click or tap sets From or To.
// Everything away from the supported roads is shaded; no state border is drawn. Loaded only when asked for.
import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Map as MapLibre, Marker, setWorkerUrl, type GeoJSONSource } from "maplibre-gl";
import worker from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import "maplibre-gl/dist/maplibre-gl.css";
import type { AnyRouteCapability } from "./contract/ww.v1.ts";
import type { Choice } from "./PlaceField.tsx";
import { asTown, pointName, type Place, type Town } from "./places.ts";
import { demCredit, demSources, demUrl, relief } from "./relief.ts";
setWorkerUrl(worker);

type End = "origin" | "destination";
const LABEL: Record<End, string> = { origin: "From", destination: "To" };

type Coverage = {
  format: string;
  bounds_e7: [number, number, number, number];
  mask: [number, number, number, number][];
};

/** The shading: every square away from a road, and everything beyond the area's box. */
function shading(coverage: Coverage) {
  const box = ([w, s, e, n]: number[]) => [
    [w! / 1e7, s! / 1e7],
    [e! / 1e7, s! / 1e7],
    [e! / 1e7, n! / 1e7],
    [w! / 1e7, n! / 1e7],
    [w! / 1e7, s! / 1e7],
  ];
  const [w, s, e, n] = coverage.bounds_e7;
  const world = [
    [w / 1e7 - 20, s / 1e7 - 20],
    [e / 1e7 + 20, s / 1e7 - 20],
    [e / 1e7 + 20, n / 1e7 + 20],
    [w / 1e7 - 20, n / 1e7 + 20],
    [w / 1e7 - 20, s / 1e7 - 20],
  ];
  return {
    type: "FeatureCollection" as const,
    features: [
      {
        type: "Feature" as const,
        properties: {},
        geometry: { type: "Polygon" as const, coordinates: [world, box(coverage.bounds_e7).reverse()] },
      },
      ...coverage.mask.map((r) => ({
        type: "Feature" as const,
        properties: {},
        geometry: { type: "Polygon" as const, coordinates: [box(r)] },
      })),
    ],
  };
}

export default function PickMap({
  capability,
  places,
  towns,
  start,
  origin,
  destination,
  done,
  cancel,
}: {
  capability: AnyRouteCapability;
  places: Place[] | null;
  towns: Town[];
  start: End;
  origin: Choice | null;
  destination: Choice | null;
  done: (origin: Choice | null, destination: Choice | null) => void;
  cancel: () => void;
}) {
  const root = useRef<HTMLDivElement>(null);
  const [end, setEnd] = useState<End>(start);
  const [points, setPoints] = useState<Record<End, Choice | null>>({ origin, destination });
  const [broken, setBroken] = useState(false);
  const [bare, setBare] = useState(false);
  const [shaded, setShaded] = useState(true);
  const markers = useRef<Partial<Record<End, Marker>>>({});
  const first = useRef<HTMLInputElement>(null);
  useEffect(() => first.current?.focus(), []); // Into the dialog; the field's button gets the focus back on close.
  const view = useRef<MapLibre | null>(null);
  const state = useRef({ end, places, moved: false });
  state.current.end = end;
  state.current.places = places;

  useEffect(() => {
    const box = root.current!;
    const [w, s, e, n] = capability.bounds_lon_lat;
    let map: MapLibre;
    try {
      map = new MapLibre({
        container: box,
        bounds: [
          [w, s],
          [e, n],
        ],
        fitBoundsOptions: { padding: 16 },
        minZoom: 6,
        maxZoom: 16,
        maxPitch: 0,
        dragRotate: false,
        attributionControl: false,
        style: {
          version: 8,
          transition: { duration: 0, delay: 0 },
          sources: {},
          layers: [{ id: "paper", type: "background", paint: { "background-color": "#e4e7d7" } }],
        },
      });
    } catch {
      setBroken(true); // No WebGL: typing still does everything the map does (AR-16).
      return;
    }
    view.current = map;
    map.touchPitch.disable();
    let tiled = false;
    map.on("error", (event) => {
      if (!tiled && "sourceId" in event && event.sourceId !== "outside") setBare(true);
    });
    map.on("sourcedata", (event) => {
      if (event.tile && event.sourceId !== "outside") {
        tiled = true;
        setBare(false);
      }
    });
    const resize = new ResizeObserver(() => map.resize());
    resize.observe(box);
    map.once("load", () => {
      map.addSource("outside", { type: "geojson", data: { type: "FeatureCollection", features: [] } });
      map.addLayer({
        id: "outside",
        type: "fill",
        source: "outside",
        paint: { "fill-color": "#1d2b33", "fill-opacity": 0.38, "fill-antialias": false }, // It is made of rows, whose edges would show as stripes,
      });
      relief(map, () => {}, "outside");
      fetch(capability.coverage_path)
        .then((r) => (r.ok ? (r.json() as Promise<Coverage>) : Promise.reject(Error(String(r.status)))))
        .then((coverage) => map.getSource<GeoJSONSource>("outside")?.setData(shading(coverage)))
        .catch(() => setShaded(false));
      map.on("click", ({ lngLat }) => {
        const { end: which, places: list } = state.current;
        const town = asTown(towns, { lon: lngLat.lng, lat: lngLat.lat }, capability.limits.stored_town_radius_m);
        const choice: Choice = town
          ? { ...town, town: town.id }
          : { lon: lngLat.lng, lat: lngLat.lat, name: pointName(list ?? [], lngLat.lng, lngLat.lat) };
        setPoints((old) => ({ ...old, [which]: choice }));
        // The first tap sets From, then To (AT-03); later taps move the point chosen above the map.
        if (which === "origin" && !state.current.moved) setEnd("destination");
        state.current.moved = true;
      });
    });
    return () => {
      resize.disconnect();
      for (const m of Object.values(markers.current)) m?.remove();
      markers.current = {};
      view.current = null;
      map.remove();
    };
  }, [capability]);

  useEffect(() => {
    const map = view.current;
    if (!map) return;
    for (const which of ["origin", "destination"] as const) {
      const point = points[which];
      markers.current[which]?.remove();
      delete markers.current[which];
      if (!point) continue;
      const element = document.createElement("span");
      element.className = `pickMarker ${which}`;
      element.textContent = `${LABEL[which]}: ${point.name}`;
      markers.current[which] = new Marker({ element, anchor: "bottom" }).setLngLat([point.lon, point.lat]).addTo(map);
    }
  }, [points]);

  // On <body>, so no transformed parent (the edit sheet) boxes it in or lends it its field styles.
  return createPortal(
    <>
      <div className="scrim pickScrim" aria-hidden="true" onClick={cancel} />
      <section
        className="pickMap"
        role="dialog"
        aria-modal="true"
        aria-labelledby="pick-title"
        onKeyDown={(e) => e.key === "Escape" && cancel()}
      >
        <div className="pickHead">
          <h2 id="pick-title">Pick on the map</h2>
          <fieldset className="pickEnd">
            <legend className="fine">A tap sets</legend>
            {(["origin", "destination"] as const).map((which) => (
              <label key={which}>
                <input
                  ref={which === start ? first : undefined}
                  type="radio"
                  name="pickEnd"
                  checked={end === which}
                  onChange={() => setEnd(which)}
                />
                {LABEL[which]}
                {points[which] && <span className="fine">: {points[which]!.name}</span>}
              </label>
            ))}
          </fieldset>
        </div>
        {broken ? (
          <p className="mapNote" role="status">
            The map can't be shown on this device. Type the place names instead: typing does everything the map does.
          </p>
        ) : (
          <div className="map pick">
            <div className="canvasHost" ref={root} />
            {bare && (
              <p className="mapNote" role="status">
                Map background unavailable. You can still tap a point, or type a place name.
              </p>
            )}
            {!shaded && (
              <p className="mapNote" role="status">
                The supported roads can't be shaded right now. A place too far from them is refused with a message.
              </p>
            )}
            <div className="maplibregl-ctrl-attrib">
              <div className="maplibregl-ctrl-attrib-inner">
                <a href={demUrl}>{demCredit}</a>
                <a href={demSources}>Terrain sources</a>
                <a href="https://openfreemap.org/">OpenFreeMap</a>
                <a href="https://openmaptiles.org/">© OpenMapTiles</a>
                <a href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a>
              </div>
            </div>
          </div>
        )}
        <p className="fine">
          Shaded parts are outside {capability.area_name} or far from its main roads. Move and zoom freely, then tap.
        </p>
        <div className="pickActions">
          <button type="button" onClick={cancel}>
            Cancel
          </button>
          <button type="button" className="primary" onClick={() => done(points.origin, points.destination)}>
            Use these places
          </button>
        </div>
      </section>
    </>,
    document.body,
  );
}
