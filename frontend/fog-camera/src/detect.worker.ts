// Runs YOLOX away from the page, so the camera picture stays smooth.
import * as ort from "onnxruntime-web/wasm";
import mjs from "onnxruntime-web/ort-wasm-simd-threaded.mjs?url";
import wasm from "onnxruntime-web/ort-wasm-simd-threaded.wasm?url";
import { type Box, merge, SIZE, toBoxes, toInput } from "./boxes.ts";

export type Model = "nano" | "tiny";
export interface Ask { id: number; model: Model; picture: ImageBitmap; closely?: boolean; single: boolean }
export type Answer = { id: number; boxes: Box[]; ms: number } | { id: number; error: string } | { started: true };

// Both files on their own: its extra threads load the .mjs, and would otherwise load this worker again and hang.
ort.env.wasm.wasmPaths = { wasm, mjs };

/** Downloads first, so that the page can tell a slow connection from an engine that never starts. */
async function download(address: string): Promise<Uint8Array> {
  const response = await fetch(address);
  if (!response.ok) throw new Error(`${address}: ${response.status}`);
  return new Uint8Array(await response.arrayBuffer());
}

const LEAST_SURE = 0.3; // YOLOX's own demo setting.
const models = new Map<Model, Promise<ort.InferenceSession>>();

function load(model: Model, single: boolean) {
  let session = models.get(model);
  if (!session) {
    session = Promise.all([download(`/fog-camera/models/yolox_${model}.onnx`), ort.env.wasm.wasmBinary ?? download(wasm)]).then(([network, engine]) => {
      // Browsers allow several threads only with the two headers in vite.config.ts and customHttp.yml. Without them it still works, slower.
      ort.env.wasm.numThreads = self.crossOriginIsolated && !single ? Math.min(4, Math.ceil(navigator.hardwareConcurrency / 2)) : 1;
      ort.env.wasm.wasmBinary = engine;
      self.postMessage({ started: true } satisfies Answer);
      return ort.InferenceSession.create(network, { executionProviders: ["wasm"] });
    });
    session.catch(() => models.delete(model)); // So the next try downloads it again.
    models.set(model, session);
  }
  return session;
}

const square = new OffscreenCanvas(SIZE, SIZE).getContext("2d", { willReadFrequently: true })!;

/** The whole picture, or with `closely` also four overlapping parts, where small things look larger. */
function parts({ width, height }: ImageBitmap, closely: boolean) {
  const whole = { x: 0, y: 0, width, height };
  if (!closely) return [whole];
  const w = Math.ceil(width * 0.6), h = Math.ceil(height * 0.6);
  return [whole, ...[0, width - w].flatMap((x) => [0, height - h].map((y) => ({ x, y, width: w, height: h })))];
}

/** A part's edge may cut an object in two. Another part, or the whole picture, shows it better. */
function cutOff(box: Box, part: ReturnType<typeof parts>[number], picture: ImageBitmap): boolean {
  const near = 4;
  return (part.x > 0 && box.x < part.x + near) || (part.y > 0 && box.y < part.y + near)
    || (part.x + part.width < picture.width && box.x + box.width > part.x + part.width - near)
    || (part.y + part.height < picture.height && box.y + box.height > part.y + part.height - near);
}

async function detect(session: ort.InferenceSession, picture: ImageBitmap, part: ReturnType<typeof parts>[number]): Promise<Box[]> {
  const scale = Math.min(SIZE / part.width, SIZE / part.height);
  square.fillStyle = "rgb(114 114 114)";
  square.fillRect(0, 0, SIZE, SIZE);
  square.drawImage(picture, part.x, part.y, part.width, part.height, 0, 0, part.width * scale, part.height * scale);
  const input = new ort.Tensor("float32", toInput(square.getImageData(0, 0, SIZE, SIZE).data), [1, 3, SIZE, SIZE]);
  const output = await session.run({ [session.inputNames[0]!]: input });
  const boxes = toBoxes(output[session.outputNames[0]!]!.data as Float32Array, scale, LEAST_SURE);
  return boxes.map((box) => ({ ...box, x: box.x + part.x, y: box.y + part.y })).filter((box) => !cutOff(box, part, picture));
}

self.onmessage = async ({ data: { id, model, picture, closely = false, single } }: MessageEvent<Ask>) => {
  let answer: Answer;
  try {
    const session = await load(model, single);
    const start = performance.now();
    const boxes: Box[] = [];
    for (const part of parts(picture, closely)) boxes.push(...await detect(session, picture, part));
    answer = { id, boxes: merge(boxes), ms: performance.now() - start };
  } catch (error) {
    answer = { id, error: String(error) };
  } finally {
    picture.close();
  }
  self.postMessage(answer);
};
