// Finds the fog in a small copy of a picture. No machine learning.
//
// Method: the dark channel prior (He, Sun and Tang, 2009) with a fast guided
// filter (He and Sun, 2015) so the correction follows the edges of objects and
// leaves no halos. Pure functions: src/clear.ts applies the result on the GPU.

export interface Fog {
  width: number;
  height: number;
  /** Colour of the fog itself, 0 to 1. */
  light: [number, number, number];
  /** At each pixel, how much of the scene gets through is a * brightness + b. */
  a: Float32Array;
  b: Float32Array;
  /** 0 (no haze) to 1 (nothing but haze). 70% of the picture has less, because a dark road nearby hides fog from an average. */
  haze: number;
  /** Too dark to tell fog from night. */
  dark: boolean;
}

export type Level = "little" | "some" | "thick" | "unknown";

// Chosen by eye on 28 photos (README.md). Not checked against measured visibility, so the page calls the result rough.
const SOME = 0.45, THICK = 0.75;
const DARKEST_FOG = 0.35;
const KEEP = 0.95; // Leaves a trace of haze, as the method advises, so distance still looks natural.

export function level(fog: Pick<Fog, "haze" | "dark">): Level {
  if (fog.dark) return "unknown";
  return fog.haze >= THICK ? "thick" : fog.haze >= SOME ? "some" : "little";
}

/** @param rgba pixels as a canvas gives them, at most a few hundred wide */
export function findFog(rgba: Uint8ClampedArray, width: number, height: number): Fog {
  const n = width * height;
  const bright = new Float32Array(n), least = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    const r = rgba[i * 4]! / 255, g = rgba[i * 4 + 1]! / 255, b = rgba[i * 4 + 2]! / 255;
    bright[i] = 0.299 * r + 0.587 * g + 0.114 * b;
    least[i] = Math.min(r, g, b);
  }
  const patch = Math.max(1, Math.round(Math.max(width, height) / 50));
  const light = fogLight(rgba, lowest(least, width, height, patch));

  for (let i = 0; i < n; i++) {
    least[i] = Math.min(1, rgba[i * 4]! / 255 / light[0], rgba[i * 4 + 1]! / 255 / light[1], rgba[i * 4 + 2]! / 255 / light[2]);
  }
  const veil = lowest(least, width, height, patch);
  const haze = Float32Array.from(veil).sort()[Math.floor(n * 0.7)]!;
  const through = veil.map((v) => 1 - KEEP * v);
  const { a, b } = followEdges(bright, through, width, height, patch * 4);
  return { width, height, light, a, b, haze, dark: Math.max(...light) < DARKEST_FOG };
}

/** Moves gently from the last frame to this one, so a video doesn't flicker. */
export function blend(last: Fog | null, next: Fog, share: number): Fog {
  if (!last || last.width !== next.width || last.height !== next.height) return next;
  const mix = (x: number, y: number) => x + (y - x) * share;
  return {
    ...next,
    light: next.light.map((v, i) => mix(last.light[i]!, v)) as Fog["light"],
    a: next.a.map((v, i) => mix(last.a[i]!, v)),
    b: next.b.map((v, i) => mix(last.b[i]!, v)),
    haze: mix(last.haze, next.haze),
  };
}

/** The average colour where the haze is strongest. */
function fogLight(rgba: Uint8ClampedArray, veil: Float32Array): [number, number, number] {
  const count = Math.max(10, Math.round(veil.length / 1000));
  const cut = Float32Array.from(veil).sort()[Math.max(0, veil.length - count)]!;
  const sum = [0, 0, 0];
  let used = 0;
  for (let i = 0; i < veil.length; i++) {
    if (veil[i]! < cut) continue;
    for (let c = 0; c < 3; c++) sum[c]! += rgba[i * 4 + c]! / 255;
    used++;
  }
  return sum.map((v) => Math.max(0.05, v / used)) as [number, number, number];
}

/** The smallest value within `radius` of each pixel. */
export function lowest(values: Float32Array, width: number, height: number, radius: number): Float32Array {
  const rows = new Float32Array(values.length), out = new Float32Array(values.length);
  for (let y = 0; y < height; y++) for (let x = 0; x < width; x++) {
    let low = Infinity;
    for (let k = Math.max(0, x - radius); k <= Math.min(width - 1, x + radius); k++) low = Math.min(low, values[y * width + k]!);
    rows[y * width + x] = low;
  }
  for (let y = 0; y < height; y++) for (let x = 0; x < width; x++) {
    let low = Infinity;
    for (let k = Math.max(0, y - radius); k <= Math.min(height - 1, y + radius); k++) low = Math.min(low, rows[k * width + x]!);
    out[y * width + x] = low;
  }
  return out;
}

/** The average within `radius` of each pixel, whatever the radius costs. */
export function average(values: Float32Array, width: number, height: number, radius: number): Float32Array {
  const w = width + 1, sums = new Float64Array(w * (height + 1));
  for (let y = 0; y < height; y++) {
    let row = 0;
    for (let x = 0; x < width; x++) {
      row += values[y * width + x]!;
      sums[(y + 1) * w + x + 1] = sums[y * w + x + 1]! + row;
    }
  }
  const out = new Float32Array(values.length);
  for (let y = 0; y < height; y++) for (let x = 0; x < width; x++) {
    const left = Math.max(0, x - radius), right = Math.min(width, x + radius + 1);
    const top = Math.max(0, y - radius), bottom = Math.min(height, y + radius + 1);
    out[y * width + x] = (sums[bottom * w + right]! - sums[top * w + right]! - sums[bottom * w + left]! + sums[top * w + left]!) / ((right - left) * (bottom - top));
  }
  return out;
}

/** Guided filter: rewrites `wanted` as a * guide + b, smooth except at the guide's edges. */
function followEdges(guide: Float32Array, wanted: Float32Array, width: number, height: number, radius: number) {
  const mean = (v: Float32Array) => average(v, width, height, radius);
  const g = mean(guide), p = mean(wanted);
  const gg = mean(guide.map((v) => v * v)), gp = mean(guide.map((v, i) => v * wanted[i]!));
  const a = guide.map((_, i) => (gp[i]! - g[i]! * p[i]!) / (gg[i]! - g[i]! * g[i]! + 0.001));
  const b = guide.map((_, i) => p[i]! - a[i]! * g[i]!);
  return { a: mean(a), b: mean(b) };
}
