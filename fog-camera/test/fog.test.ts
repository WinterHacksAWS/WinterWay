import { expect, test } from "vitest";
import { average, blend, findFog, level, lowest } from "../src/fog.ts";

const W = 40, H = 30;
/** Dark and light stripes seen through fog. `through` is how much of them gets to the camera. */
function scene(through: number, light = 0.85): Uint8ClampedArray {
  const rgba = new Uint8ClampedArray(W * H * 4).fill(255);
  for (let i = 0; i < W * H; i++) for (let c = 0; c < 3; c++) {
    const real = i % W === 0 ? light : i % 4 < 2 ? 0.05 : 0.5 + c * 0.1;
    rgba[i * 4 + c] = 255 * (real * through + light * (1 - through));
  }
  return rgba;
}

test("thicker fog always reads higher", () => {
  const haze = [1, 0.7, 0.4, 0.15, 0.05].map((t) => findFog(scene(t), W, H).haze);
  expect(haze).toEqual([...haze].sort((a, b) => a - b));
  expect(level(findFog(scene(1), W, H))).toBe("little");
  expect(level(findFog(scene(0.05), W, H))).toBe("thick");
});

test("the estimate brings the scene back", () => {
  const fog = findFog(scene(0.4), W, H), middle = 15 * W + 20;
  const seen = scene(0.4)[middle * 4]! / 255;
  const through = fog.a[middle]! * seen + fog.b[middle]!;
  expect(through).toBeGreaterThan(0.3);
  expect(through).toBeLessThan(0.6);
});

test("a dark picture is called unknown, never fog-free", () => {
  expect(level(findFog(new Uint8ClampedArray(W * H * 4), W, H))).toBe("unknown");
  expect(level(findFog(scene(0.5).map((v) => v * 0.3), W, H))).toBe("unknown");
});

test("every number stays usable for plain black, plain white and a single pixel", () => {
  for (const [data, w, h] of [[new Uint8ClampedArray(W * H * 4), W, H], [new Uint8ClampedArray(W * H * 4).fill(255), W, H], [new Uint8ClampedArray(4).fill(9), 1, 1]] as const) {
    const fog = findFog(data, w, h);
    for (const v of [...fog.a, ...fog.b, ...fog.light, fog.haze]) expect(Number.isFinite(v)).toBe(true);
  }
});

test("the window helpers match a plain calculation", () => {
  const values = Float32Array.from({ length: 5 * 4 }, (_, i) => (i * 7) % 11);
  const around = (x: number, y: number) => [...values].filter((_, i) => Math.abs(i % 5 - x) <= 1 && Math.abs(Math.floor(i / 5) - y) <= 1);
  const low = lowest(values, 5, 4, 1), mean = average(values, 5, 4, 1);
  for (let y = 0; y < 4; y++) for (let x = 0; x < 5; x++) {
    const near = around(x, y);
    expect(low[y * 5 + x]).toBe(Math.min(...near));
    expect(mean[y * 5 + x]).toBeCloseTo(near.reduce((s, v) => s + v) / near.length, 4);
  }
});

test("video moves part of the way, but a new picture size starts again", () => {
  const thin = findFog(scene(1), W, H), thick = findFog(scene(0.1), W, H);
  const between = blend(thin, thick, 0.5).haze;
  expect(between).toBeGreaterThan(thin.haze);
  expect(between).toBeLessThan(thick.haze);
  const other = findFog(new Uint8ClampedArray(4 * 4 * 4), 4, 4);
  expect(blend(thin, other, 0.5)).toBe(other);
});
