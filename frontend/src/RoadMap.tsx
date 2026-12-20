import { useEffect, useRef, useState } from "react";
import {
  Map as MapLibre,
  Marker,
  LngLatBounds,
  setWorkerUrl,
  type GeoJSONSource,
} from "maplibre-gl";
import worker from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import "maplibre-gl/dist/maplibre-gl.css";
import type { Accessibility, ContextResponse, ExposureTier } from "./contract/ww.v1.ts";
import type { PickProps } from "./Stretch.tsx";

import { demCredit, demSources, demUrl, relief } from "./relief.ts";
import { RouteOutline } from "./RouteOutline.tsx";
import { paintSun } from "./lighting.ts";
import type { Frame } from "./drive.ts";
setWorkerUrl(worker);
function duration() {
  return matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 480;
}
function frame(view: MapLibre, bounds: LngLatBounds, pitch: number, animate = false) {
  const { clientWidth: w, clientHeight: h } = view.getContainer();
  const small = w < 570;
  const bearing = small ? 12 : -12;
  // On a phone the colour key is as wide as the map, so the road is drawn below it.
  const key = small ? document.querySelector<HTMLElement>(".mapLeg") : null;
  const pad = {
    left: small ? 34 : 62,
    right: small ? 62 : 94,
    top: key ? Math.min(key.offsetTop + key.offsetHeight + 26, h * 0.4) : Math.min(60, h * 0.12),
    bottom: Math.min(small ? 104 : 82, h * 0.26),
  };
  const camera = view.cameraForBounds(bounds, { bearing, padding: pad, maxZoom: 15 });
  if (camera?.zoom === undefined) return;
  view.easeTo({
    center: bounds.getCenter(),
    zoom: camera.zoom - (small ? 0.04 : 0.09),
    bearing,
    pitch,
    offset: [(pad.left - pad.right) / 2, (pad.top - pad.bottom) / 2],
    duration: animate ? duration() : 0,
  });
}

type Props = PickProps & {
  context: ContextResponse;
  frame?: Frame;
  /** Official access of each stretch, in the direction picked above the map. */
  access?: Record<string, Accessibility>;
  /** The API's winter exposure grade of each stretch, in the same direction. */
  tiers?: Record<string, ExposureTier>;
  /** What the road's colours show. Exposure and official access are never mixed in one colour (PRD 13). */
  colourBy?: "access" | "exposure";
};
function geometry({ context, ids, selected, access, tiers, colourBy }: Props) {
  return {
    type: "FeatureCollection" as const,
    features: context.segments.map((s) => ({
      type: "Feature" as const,
      properties: {
        id: s.segment_id,
        used: ids.includes(s.segment_id),
        picked: selected === s.segment_id,
        access: access?.[s.segment_id] ?? "UNKNOWN",
        shade: colourBy === "exposure" ? `t-${tiers?.[s.segment_id] ?? "UNKNOWN"}` : access?.[s.segment_id] ?? "UNKNOWN",
      },
      geometry: { type: "LineString" as const, coordinates: s.geometry_coordinates_lon_lat },
    })),
  };
}

function towns(view: MapLibre, c: ContextResponse) {
  const last = c.waypoints.reduce((a, w) => (w.chainage_m > a.chainage_m ? w : a), c.waypoints[0]!);
  const labels: HTMLElement[] = [];
  for (const w of c.waypoints) {
    const start = c.segments.find((s) => s.start_chainage_m === w.chainage_m);
    const point =
      start?.geometry_coordinates_lon_lat[0] ??
      c.segments.at(-1)!.geometry_coordinates_lon_lat.at(-1)!;
    const element = document.createElement("span");
    element.className = "town";
    element.textContent = w.name;
    // The road's last place is labelled to its left, so the label stays on the map. Dhalli sits above the stored road.
    const end = w === last,
      north = w.waypoint_id === "DHALLI";
    new Marker({
      element,
      anchor: end ? "bottom-right" : north ? "bottom" : "top-left",
      offset: end ? [-9, -5] : north ? [0, -9] : [9, 5],
    })
      .setLngLat(point)
      .addTo(view);
    if (end) labels.unshift(element);
    else labels.push(element);
  }
  // On a long trip the names would cover each other. Both ends keep theirs; another shows where there is room.
  function declutter() {
    const taken: DOMRect[] = [];
    const ends = [labels[0], labels[1]];
    for (const label of labels) {
      const box = label.getBoundingClientRect();
      const free = !taken.some((t) => box.left < t.right && box.right > t.left && box.top < t.bottom && box.bottom > t.top);
      const shown = free || ends.includes(label);
      label.style.visibility = shown ? "" : "hidden";
      if (shown) taken.push(box);
    }
  }
  view.on("moveend", declutter);
  view.once("idle", declutter);
}

/** An official closure is drawn as wide as the stretch picked, so it is never missed on a small map. */
const CLOSURE: ["==", ["get", string], string] = ["==", ["get", "shade"], "CLOSED"];

export default function RoadMap(props: Props) {
  const dot = useRef<Marker | null>(null);
  const root = useRef<HTMLDivElement>(null),
    map = useRef<MapLibre | null>(null);
  const current = useRef(props);
  current.current = props;
  const [broken, setBroken] = useState(false);
  const [bare, setBare] = useState(false); // No background map.
  const [flat, setFlat] = useState(false),
    [angled, setAngled] = useState(true);
  const refit = useRef(() => {}),
    needle = useRef<SVGSVGElement>(null);
  const move = (action: (v: MapLibre) => void) => {
    if (map.current) action(map.current);
  };
  useEffect(() => {
    const box = root.current!;
    const ink = getComputedStyle(box).getPropertyValue("--ink").trim(),
      accent = getComputedStyle(box).getPropertyValue("--accent").trim();
    const bounds = new LngLatBounds();
    for (const s of props.context.segments)
      for (const p of s.geometry_coordinates_lon_lat) bounds.extend(p);
    let view: MapLibre;
    try {
      view = new MapLibre({
        container: box,
        minZoom: 7,
        maxZoom: 17,
        maxPitch: 65,
        attributionControl: false,
        cooperativeGestures: box.clientWidth < 570,
        style: {
          version: 8,
          transition: { duration: 0, delay: 0 },
          sources: {},
          layers: [{ id: "paper", type: "background", paint: { "background-color": "#e4e7d7" } }],
        },
      });
    } catch {
      setBroken(true);
      return;
    }
    map.current = view;
    setBare(false);
    // One lost tile leaves a background on screen, so errors count only while no background tile has arrived.
    let tiled = false;
    const own = (id: unknown) => id === "road" || id === "towns";
    view.on("error", (event) => {
      if (!tiled && "sourceId" in event && !own(event.sourceId)) setBare(true);
    });
    view.on("sourcedata", (event) => {
      if (!event.tile || own(event.sourceId)) return;
      tiled = true;
      setBare(false);
    });
    frame(view, bounds, box.clientWidth < 570 ? 42 : 49);
    refit.current = () => frame(view, bounds, view.getPitch(), true);
    view.on("rotate", () => {
      if (needle.current) needle.current.style.transform = "rotate(" + -view.getBearing() + "deg)";
    });
    view.on("pitchend", () => setAngled(view.getPitch() > 1));
    const resize = new ResizeObserver(() => view.resize());
    resize.observe(box);
    towns(view, props.context);
    view.once("load", () => {
      view.addSource("road", { type: "geojson", tolerance: 0, data: geometry(current.current) });
      const line = {
        source: "road",
        type: "line",
        layout: { "line-join": "round", "line-cap": "round" },
      } as const;
      view.addLayer({
        ...line,
        id: "casing",
        paint: { "line-width": ["case", ["any", ["get", "picked"], CLOSURE], 13, 7], "line-color": "#07152e" }, // Dark, so that yellow shows on a pale map
      });
      // The same colours as the key above the map. Showing access, a stretch with official evidence takes its access
      // colour and unverified ones keep the route colour. Showing exposure, every stretch takes its grade's colour.
      const colour = (name: string) => getComputedStyle(box).getPropertyValue(name).trim();
      view.addLayer({
        ...line,
        id: "drive",
        paint: {
          "line-width": ["case", ["any", ["get", "picked"], CLOSURE], 9, 4],
          "line-color": [
            "case",
            ["!", ["get", "used"]],
            ink,
            [
              "match",
              ["get", "shade"],
              "OPEN",
              colour("--open"),
              "RESTRICTED",
              colour("--restricted"),
              "CLOSED",
              colour("--closed"),
              "t-LOW",
              colour("--tier-low"),
              "t-MODERATE",
              colour("--tier-moderate"),
              "t-ELEVATED",
              colour("--tier-elevated"),
              "t-HIGH",
              colour("--tier-high"),
              "t-UNKNOWN",
              colour("--tier-unknown"),
              colour("--unverified"),
            ],
          ],
          "line-opacity": ["case", ["get", "used"], 1, 0.35],
        },
      });
      view.addSource("towns", {
        type: "geojson",
        data: {
          type: "FeatureCollection",
          features: props.context.waypoints.map((w) => {
            const adjacent = props.context.segments.find(
              (s) => s.start_chainage_m === w.chainage_m,
            );
            const coordinates =
              adjacent?.geometry_coordinates_lon_lat[0] ??
              props.context.segments.at(-1)!.geometry_coordinates_lon_lat.at(-1)!;
            return { type: "Feature", properties: {}, geometry: { type: "Point", coordinates } };
          }),
        },
      });
      view.addLayer({
        id: "via",
        type: "circle",
        source: "towns",
        paint: {
          "circle-radius": 4,
          "circle-color": "#fff",
          "circle-stroke-width": 2,
          "circle-stroke-color": accent,
        },
      });
      relief(view, () => {
        setFlat(true);
        setAngled(false);
      });
      const now = current.current.frame;
      if (now) {
        const element = document.createElement("div");
        element.className = "position";
        element.setAttribute("aria-hidden", "true");
        dot.current = new Marker({ element }).setLngLat(now.position).addTo(view);
        paintSun(view, now.solar);
      }
      view.on("click", ({ point: { x, y } }) => {
        const closest = view
          .queryRenderedFeatures(
            [
              [x - 12, y - 12],
              [x + 12, y + 12],
            ],
            { layers: ["drive"] },
          )
          .find((f) => f.properties.used);
        if (closest) current.current.onSelect(closest.properties.id);
      });
    });
    return () => {
      dot.current?.remove();
      dot.current = null;
      resize.disconnect();
      map.current = null;
      view.remove();
    };
  }, [props.context]);
  useEffect(() => {
    map.current?.getSource<GeoJSONSource>("road")?.setData(geometry(props));
  }, [props.selected, props.ids, props.access, props.tiers, props.colourBy]);
  useEffect(() => {
    if (!props.frame || !dot.current || !map.current) return;
    dot.current.setLngLat(props.frame.position);
    paintSun(map.current, props.frame.solar);
  }, [props.frame]);
  return broken ? (
    <RouteOutline {...props} />
  ) : (
    <>
      <div className="map">
        <div className="canvasHost" ref={root} />
        {bare && (
          <p className="mapNote" role="status">
            Map background unavailable. The road is still drawn.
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
      <div className="mapTools" role="group" aria-label="Map controls">
        <div>
        <button
          aria-label="Face north"
          onClick={() => move((v) => v.resetNorth({ duration: duration() }))}
        >
          <svg viewBox="0 0 20 20" ref={needle} aria-hidden="true">
            <path d="M10 2L4 18l6-3 6 3Z" />
            <path fill="currentColor" d="M10 2v13l6 3Z" />
          </svg>
        </button>
        </div>
        <div className="zoomGroup">
        {[1, -1].map((n) => (
          <button
            className="zoom"
            key={n}
            aria-label={n === 1 ? "Zoom in" : "Zoom out"}
            onClick={() => move((v) => v.zoomTo(v.getZoom() + n, { duration: duration() }))}
          >
            <svg viewBox="0 0 20 20" aria-hidden="true">
              <path d={n === 1 ? "M3 10h14M10 3v14" : "M3 10h14"} />
            </svg>
          </button>
        ))}
        </div>
        <div>
        {!flat && (
          <button
            aria-label={angled ? "Switch to 2D" : "Switch to 3D"}
            onClick={() => move((v) => v.easeTo({ pitch: angled ? 0 : 48, duration: duration() }))}
          >
            {angled ? "2D" : "3D"}
          </button>
        )}
        <button aria-label="Fit the road" onClick={() => refit.current()}>
          <svg viewBox="0 0 20 20" aria-hidden="true">
            <path d="M3 8V3h5m4 0h5v5m0 4v5h-5m-4 0H3v-5" />
          </svg>
        </button>
        </div>
      </div>
    </>
  );
}
