import type { Map as MapView, LayerSpecification } from "maplibre-gl";

export const demCredit = "Mapzen Terrarium via AWS Open Data";
export const demUrl = "https://registry.opendata.aws/terrain-tiles/";
export const demSources = "https://github.com/tilezen/joerd/blob/master/docs/data-sources.md";
const elevation = {
  type: "raster-dem",
  tileSize: 256,
  encoding: "terrarium",
  maxzoom: 14,
  tiles: ["https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"],
} as const;
const base: LayerSpecification[] = [
  {
    id: "forest",
    source: "base",
    "source-layer": "landcover",
    type: "fill",
    filter: ["in", "class", "wood", "forest"],
    paint: { "fill-color": "#6e956d", "fill-opacity": 0.36 },
  },
  {
    id: "valley",
    source: "base",
    "source-layer": "landcover",
    type: "fill",
    filter: ["in", "class", "farmland", "grass"],
    paint: { "fill-color": "#ebe4bf", "fill-opacity": 0.42 },
  },
  {
    id: "village",
    source: "base",
    "source-layer": "landuse",
    type: "fill",
    filter: ["in", "class", "residential", "commercial", "industrial"],
    paint: { "fill-color": "#f2eada", "fill-opacity": 0.65 },
  },
  {
    id: "atmosphere",
    type: "background",
    paint: { "background-color": "#061831", "background-opacity": 0 },
  },
  {
    id: "light",
    type: "hillshade",
    source: "shade",
    paint: {
      "hillshade-illumination-direction": 310,
      "hillshade-illumination-anchor": "map",
      "hillshade-shadow-color": "#233a42",
      "hillshade-highlight-color": "#fffbe2",
      "hillshade-accent-color": "#405c57",
      "hillshade-exaggeration": 0.45,
    },
  },
  {
    id: "lakes",
    source: "base",
    "source-layer": "water",
    type: "fill",
    paint: { "fill-color": "#70b7d5" },
  },
  {
    id: "rivers",
    source: "base",
    "source-layer": "waterway",
    type: "line",
    paint: {
      "line-color": "#83c6e6",
      "line-width": ["interpolate", ["linear"], ["zoom"], 8, 0.55, 14, 2.5],
    },
  },
  {
    id: "minor",
    source: "base",
    "source-layer": "transportation",
    type: "line",
    minzoom: 11,
    filter: ["in", "class", "minor", "tertiary", "service", "residential"],
    paint: {
      "line-color": "#fffefa",
      "line-width": ["interpolate", ["linear"], ["zoom"], 11, 0.5, 17, 6],
    },
  },
  {
    id: "edge",
    source: "base",
    "source-layer": "transportation",
    type: "line",
    filter: ["in", "class", "primary", "secondary", "trunk", "motorway"],
    paint: {
      "line-color": "#394637",
      "line-opacity": 0.42,
      "line-width": ["interpolate", ["linear"], ["zoom"], 8, 1.4, 12, 3.5, 16, 10],
    },
  },
  {
    id: "road",
    source: "base",
    "source-layer": "transportation",
    type: "line",
    filter: ["in", "class", "primary", "secondary", "trunk", "motorway"],
    paint: {
      "line-color": "#fff9da",
      "line-width": ["interpolate", ["linear"], ["zoom"], 8, 0.8, 12, 2.2, 16, 8],
    },
  },
  {
    id: "footprints",
    source: "base",
    "source-layer": "building",
    type: "fill",
    minzoom: 14,
    paint: { "fill-color": "#b7b4a8", "fill-outline-color": "#a39f92" },
  },
  {
    id: "structures",
    source: "base",
    "source-layer": "building",
    type: "fill-extrusion",
    minzoom: 15,
    filter: [
      "all",
      ["has", "render_height"],
      [">", ["get", "render_height"], 5],
      ["!=", ["get", "hide_3d"], true],
    ],
    paint: {
      "fill-extrusion-color": "#fff9ec",
      "fill-extrusion-height": ["get", "render_height"],
      "fill-extrusion-base": ["coalesce", ["get", "render_min_height"], 0],
      "fill-extrusion-opacity": 0.88,
    },
  },
];

// Attach cartography only once the independent route has loaded. Neither source
// may change the API geometry or the evidence shown for a passage.
/** The background and terrain, under the layer `before` (the result map's road casing by default). */
export function relief(view: MapView, unavailable: () => void, before = "casing") {
  let failed = false;
  view.on("error", (event) => {
    const id = "sourceId" in event ? event.sourceId : null;
    if (id !== "height" && id !== "shade") {
      if (id !== "base") console.warn(event.error.message);
      return;
    }
    if (failed) return;
    failed = true;
    view.setTerrain(null);
    view.setLayoutProperty("light", "visibility", "none");
    view.jumpTo({ pitch: 0 });
    unavailable();
  });
  view.addSource("base", { type: "vector", url: "https://tiles.openfreemap.org/planet" });
  for (const id of ["shade", "height"])
    view.addSource(id, { ...elevation, tiles: [...elevation.tiles] });
  for (const layer of base) view.addLayer(layer, before);
  view.setTerrain({ source: "height", exaggeration: 1 });
}
