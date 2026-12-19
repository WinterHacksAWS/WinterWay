import { expect, test } from "vitest";
import { type Box, merge, shared, SIZE, toBoxes, toInput } from "../src/boxes.ts";
import { found } from "../src/words.ts";

const ROWS = 52 * 52 + 26 * 26 + 13 * 13;
function output(row: number, values: number[], kind: number, score = 1): Float32Array {
  const out = new Float32Array(ROWS * 85);
  out.set(values, row * 85);
  out[row * 85 + 5 + kind] = score;
  return out;
}

test("a raw row becomes a box in the picture's own pixels", () => {
  // Second grid (16 px cells), column 3, row 2; half-size picture.
  const [box] = toBoxes(output(52 * 52 + 2 * 26 + 3, [0.5, 0.5, Math.log(2), 0, 0.9], 2), 0.5, 0.3);
  expect(box).toMatchObject({ name: "car", y: (2.5 * 16 - 8) * 2 });
  expect(box!.x).toBeCloseTo((3.5 * 16 - 16) * 2, 3);
  expect(box!.width).toBeCloseTo(64, 3);
  expect(box!.height).toBeCloseTo(32, 3);
  expect(box!.score).toBeCloseTo(0.9, 3);
});

test("unsure answers and things we don't look for are left out", () => {
  expect(toBoxes(output(0, [0, 0, 0, 0, 0.2], 2), 1, 0.3)).toEqual([]);
  expect(toBoxes(output(0, [0, 0, 0, 0, 0.9], 2, 0.3), 1, 0.3)).toEqual([]);
  expect(toBoxes(output(0, [0, 0, 0, 0, 0.9], 16), 1, 0.3)).toEqual([]); // A dog.
});

test("the model gets blue first", () => {
  const n = SIZE * SIZE, rgba = new Uint8ClampedArray(n * 4);
  rgba.set([10, 20, 30, 255]);
  const input = toInput(rgba);
  expect([input[0], input[n], input[2 * n]]).toEqual([30, 20, 10]);
});

const box = (name: string, x: number, score: number): Box => ({ name, score, x, y: 0, width: 10, height: 10 });
test("one object keeps one box, the surest", () => {
  expect(merge([box("car", 0, 0.5), box("car", 1, 0.8), box("car", 30, 0.4), box("truck", 1, 0.6), box("person", 1, 0.5)]).map((b) => [b.name, b.score])).toEqual([["car", 0.8], ["person", 0.5], ["car", 0.4]]);
  expect(shared(box("car", 0, 1), box("car", 5, 1))).toBeCloseTo(1 / 3);
  expect(shared(box("car", 0, 1), box("car", 10, 1))).toBe(0);
});

test("finding nothing is never worded as nothing being there", () => {
  expect(found([])).toBe("Nothing. Something may still be there.");
  expect(found([box("person", 0, 1), box("person", 20, 1), box("bus", 0, 1), box("car", 0, 1), box("car", 20, 1)])).toBe("2 people, 1 bus, 2 cars");
});
