// Turns YOLOX's raw numbers into named boxes. Pure functions.

export const SIZE = 416; // What both models expect.
export const NAMES: Record<number, string> = { 0: "person", 1: "bicycle", 2: "car", 3: "motorbike", 5: "bus", 7: "truck" };
const CLASSES = 80;

export interface Box { name: string; score: number; x: number; y: number; width: number; height: number }

/** The model wants blue, green, red planes from 0 to 255, with the picture at the top left. */
export function toInput(rgba: Uint8ClampedArray): Float32Array {
  const n = SIZE * SIZE, input = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) {
    input[i] = rgba[i * 4 + 2]!;
    input[n + i] = rgba[i * 4 + 1]!;
    input[2 * n + i] = rgba[i * 4]!;
  }
  return input;
}

/** @param scale how much the picture was shrunk to fit the model */
export function toBoxes(output: Float32Array, scale: number, least: number): Box[] {
  const found: Box[] = [];
  let row = 0;
  for (const stride of [8, 16, 32]) {
    const cells = SIZE / stride;
    for (let gy = 0; gy < cells; gy++) for (let gx = 0; gx < cells; gx++, row++) {
      const at = row * (5 + CLASSES), sure = output[at + 4]!;
      if (sure < least) continue;
      let best = 0;
      for (let c = 1; c < CLASSES; c++) if (output[at + 5 + c]! > output[at + 5 + best]!) best = c;
      const score = sure * output[at + 5 + best]!, name = NAMES[best];
      if (!name || score < least) continue;
      const width = Math.exp(output[at + 2]!) * stride / scale, height = Math.exp(output[at + 3]!) * stride / scale;
      found.push({ name, score, width, height, x: (output[at]! + gx) * stride / scale - width / 2, y: (output[at + 1]! + gy) * stride / scale - height / 2 });
    }
  }
  return found;
}

/** Keeps the surest box for each object. One vehicle may be taken for both a car and a truck; a rider and a motorbike are two things. */
export function merge(boxes: Box[], overlap = 0.5): Box[] {
  const kept: Box[] = [];
  for (const box of [...boxes].sort((p, q) => q.score - p.score)) {
    if (!kept.some((k) => (k.name === "person") === (box.name === "person") && shared(k, box) > overlap)) kept.push(box);
  }
  return kept;
}

/** The area two boxes share, as a part of all they cover. */
export function shared(p: Box, q: Box): number {
  const w = Math.min(p.x + p.width, q.x + q.width) - Math.max(p.x, q.x);
  const h = Math.min(p.y + p.height, q.y + q.height) - Math.max(p.y, q.y);
  if (w <= 0 || h <= 0) return 0;
  return w * h / (p.width * p.height + q.width * q.height - w * h);
}
