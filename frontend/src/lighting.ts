import type { Map as MapView } from "maplibre-gl";
import type { sun } from "./sunlight.ts";
// These stops describe the appearance of the map at solar elevations, never
// local clock hours. Night relief provides orientation, not simulated moonlight.
const keyframes: [number, number, number, number, number, number, number, number, number, number][] = [
  // elevation, air tint, opacity, shadow, highlight, relief, road, water, band, brightness
  [-18, 0x061831, 0.76, 0x041127, 0x678cb4, 0.39, 0xb1b7b9, 0x235584, 0x31517d, 0.64],
  [-9, 0x102544, 0.69, 0x111936, 0x91acd3, 0.37, 0xc5c8ca, 0x336796, 0x5076a3, 0.71],
  [-5, 0x282847, 0.56, 0x202044, 0xe3abad, 0.39, 0xe0d5c6, 0x5381a7, 0x917fa3, 0.84],
  [-0.833333, 0x614057, 0.24, 0x282642, 0xffb477, 0.45, 0xffe0b2, 0x7094b2, 0xe48e63, 0.94],
  [4, 0x9b5528, 0.12, 0x303147, 0xffc97c, 0.46, 0xffe6bd, 0x7daacf, 0xf1b054, 1],
  [12, 0xe7a657, 0.056, 0x293744, 0xffdf9e, 0.405, 0xfff0d2, 0x86bed8, 0xf6c878, 1],
  [22, 0xffdc91, 0, 0x233a42, 0xfff8d8, 0.35, 0xfff9da, 0x83c6e6, 0xe1c689, 1],
  [55, 0xffdc91, 0, 0x223e40, 0xfffcee, 0.28, 0xfff9da, 0x83c6e6, 0x97c6d8, 1],
  [90, 0xffdc91, 0, 0x223e40, 0xfffcee, 0.06, 0xfff9da, 0x83c6e6, 0x87b9d0, 1],
];
const mix = (a: number, b: number, t: number) => a + (b - a) * t;
function rgb(a: number, b: number, t: number) {
  return (
    "rgb(" + [16, 8, 0].map((k) => Math.round(mix((a >> k) & 255, (b >> k) & 255, t))).join(",") + ")"
  );
}
export function palette({ altitude, morning }: { altitude: number; morning: boolean }) {
  const h = Math.min(90, Math.max(-18, altitude));
  const i = keyframes.findIndex((row, j) => j > 0 && row[0] >= h);
  const a = keyframes[i - 1]!,
    b = keyframes[i]!;
  const t = (h - a[0]) / (b[0] - a[0]);
  const num = (j: number) => Number(mix(a[j]!, b[j]!, t).toFixed(3));
  function color(j: number) {
    function value(k: number) {
      if (morning && j === 4 && k >= 2 && k <= 5)
        return [0xf9b7ba, 0xffc29f, 0xffdaa5, 0xffefd5][k - 2]!;
      return keyframes[k]![j]!;
    }
    return rgb(value(i - 1), value(i), t);
  }
  return {
    air: color(1),
    alpha: num(2),
    shadow: color(3),
    lit: color(4),
    strength: num(5),
    road: color(6),
    water: color(7),
    band: color(8),
    brightness: num(9),
  };
}

const applied = new WeakMap<MapView, Map<string, unknown>>();
export function paintSun(map: MapView, solar: ReturnType<typeof sun>) {
  if (!map?.getLayer("light")) return;
  const h = solar.altitude,
    az = solar.azimuth;
  const theme = palette(solar);
  const dark = h < -3;
  const night = Math.max(0, Math.min(1, (-h - 1) / 12));
  const bearing = (az + (((315 - az + 540) % 360) - 180) * night + 360) % 360;
  const previous = applied.get(map) ?? new Map<string, unknown>();
  applied.set(map, previous);
  function set(
    layer: string,
    prop: Parameters<MapView["setPaintProperty"]>[1],
    value: Parameters<MapView["setPaintProperty"]>[2],
  ) {
    const id = layer + "." + prop;
    if (previous.get(id) === value) return;
    map.setPaintProperty(layer, prop, value);
    previous.set(id, value);
  }
  set("light", "hillshade-illumination-direction", Math.round(bearing * 4) / 4);
  set("light", "hillshade-highlight-color", theme.lit);
  set("light", "hillshade-shadow-color", theme.shadow);
  set("light", "hillshade-accent-color", theme.shadow);
  set("light", "hillshade-exaggeration", theme.strength);
  set("atmosphere", "background-color", theme.air);
  set("atmosphere", "background-opacity", theme.alpha);
  set("road", "line-color", theme.road);
  set("minor", "line-color", theme.road);
  set("edge", "line-color", dark ? "#14263d" : "#394637");
  set("lakes", "fill-color", theme.water);
  set("rivers", "line-color", theme.water);
  set("footprints", "fill-color", dark ? "#435774" : "#b7b4a8");
  set("footprints", "fill-outline-color", dark ? "#283d55" : "#a39f92");
  set("structures", "fill-extrusion-color", dark ? "#637897" : "#fff9ec");
  // Never the road of the trip ("drive"): its colours are the API's grades and official access, day and night alike.
  set("via", "circle-stroke-color", dark ? "#f2f4f4" : "#07152e");
  set("via", "circle-color", dark ? "#0f1d33" : "#fff");
  const light = [Math.round(bearing), Math.round(Math.max(0, h)), dark].join("/");
  if (previous.get("3d") !== light) {
    map.setLight({
      anchor: "map",
      position: [1.2, Math.round(bearing), dark ? 52 : 90 - Math.round(Math.max(0, h))],
      color: dark ? "#b4d7ff" : theme.lit,
      intensity: dark ? 0.28 : 0.52,
    });
    previous.set("3d", light);
  }
}
