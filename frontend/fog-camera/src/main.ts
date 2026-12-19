import "@fontsource-variable/overpass";
import "./styles.css";
import type { Box } from "./boxes.ts";
import { Clearer, type Picture } from "./clear.ts";
import type { Answer, Ask, Model } from "./detect.worker.ts";
import { blend, type Fog, findFog, level } from "./fog.ts";
import { Look } from "./look.ts";
import { load, MODELS, NAMES, PRESETS, save, SETTINGS } from "./settings.ts";
import { FOG, found } from "./words.ts";

const LONGEST = 1280; // Larger pictures are shrunk to this.
const SMALL = 160; // The fog is found in a copy this size.
const STRENGTH = 0.9; // For the picture the detector gets.

const get = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const look = get<HTMLCanvasElement>("look"), original = get<HTMLCanvasElement>("original"), marks = get<HTMLCanvasElement>("marks");
const video = get<HTMLVideoElement>("video"), file = get<HTMLInputElement>("file"), split = get<HTMLInputElement>("split");
const start = get("start"), stage = get("stage"), problem = get("problem"), fogWords = get("fog"), foundWords = get("found");
const plain = original.getContext("2d")!, pen = marks.getContext("2d")!;
const small = document.createElement("canvas").getContext("2d", { willReadFrequently: true })!;

const chosen = load(() => localStorage);
let painter: Look, clearer: Clearer;
let fog: Fog | null = null;
let boxes: Box[] = [];
let stream: MediaStream | null = null;
let awake: WakeLockSentinel | null = null;
let turn = 0; // Goes up with each new source, so late work for an old one is dropped.

const say = (element: HTMLElement, words: string) => { if (element.textContent !== words) element.textContent = words; };

// --- Detection, one picture at a time ---

type Result = Exclude<Answer, { started: true }>;
const AGAIN = "again", ONE = "winterway.fog-camera.one-thread";
const PATIENCE = 10_000; // Starting and looking took about 2 seconds here.
let waiting: ((answer: Result) => void) | null = null;
let asked = 0, works = false, timer = 0;
let single = recall();
let current = hire();

function recall() { try { return sessionStorage.getItem(ONE) === "1"; } catch { return false; } }

function hire(): Worker {
  const worker = new Worker(new URL("./detect.worker.ts", import.meta.url), { type: "module" });
  worker.onmessage = ({ data }: MessageEvent<Answer>) => {
    if ("started" in data) {
      // Some browsers allow several threads but never start them. Then begin again with one, which is slower.
      if (!works && !single) timer = window.setTimeout(() => {
        single = true;
        try { sessionStorage.setItem(ONE, "1"); } catch { /* Then the next page load waits again. */ }
        worker.terminate();
        current = hire();
        waiting?.({ id: asked, error: AGAIN });
      }, PATIENCE);
      return;
    }
    clearTimeout(timer);
    works = "boxes" in data;
    if (data.id === asked) waiting?.(data);
  };
  worker.onerror = (event) => waiting?.({ id: asked, error: event.message });
  return worker;
}


/** The detector always gets the same plain fog removal, whatever look is chosen: that is what we measured (README.md). */
async function detect(usual: Model): Promise<Result> {
  const model = chosen.model === "auto" ? usual : chosen.model, id = ++asked;
  clearer.draw(original, original.width, original.height, fog!, STRENGTH);
  const picture = await createImageBitmap(clearer.canvas);
  const answer = await new Promise<Result>((resolve) => {
    if (id !== asked) return picture.close(); // Something newer was asked meanwhile.
    waiting = resolve;
    current.postMessage({ id, model, picture, closely: model === "tiny", single } satisfies Ask, [picture]);
  });
  return "error" in answer && answer.error === AGAIN ? detect(usual) : answer;
}

function show(answer: Result) {
  if ("error" in answer) {
    console.error(answer.error);
    mark([]);
    say(foundWords, "Not working");
    say(problem, "Vehicles and people can't be marked right now. Only the fog is being cleared.");
    return;
  }
  say(problem, "");
  mark(answer.boxes);
  say(foundWords, found(answer.boxes));
}

function mark(now: Box[]) {
  boxes = now;
  pen.clearRect(0, 0, marks.width, marks.height);
  const unit = Math.max(marks.width / (marks.clientWidth || marks.width), 0.5); // One pixel on screen.
  pen.font = `700 ${15 * unit}px "Overpass Variable", sans-serif`;
  pen.textBaseline = "top";
  for (const { x, y, width, height } of boxes) {
    pen.lineWidth = 5 * unit; pen.strokeStyle = "#14212a"; pen.strokeRect(x, y, width, height);
    pen.lineWidth = 2.5 * unit; pen.strokeStyle = "#ffd21f"; pen.strokeRect(x, y, width, height);
  }
  const tags: { left: number; top: number; w: number }[] = [];
  for (const { name, x, y } of boxes) { // Surest first. A name that would cover another is left out.
    const tag = { w: pen.measureText(name).width + 10 * unit, h: 22 * unit };
    const left = Math.min(Math.max(0, x), marks.width - tag.w), top = Math.max(0, y - tag.h);
    if (tags.some((t) => left < t.left + t.w && t.left < left + tag.w && Math.abs(top - t.top) < tag.h)) continue;
    tags.push({ left, top, w: tag.w });
    pen.fillStyle = "#ffd21f"; pen.fillRect(left, top, tag.w, tag.h);
    pen.fillStyle = "#14212a"; pen.fillText(name, left + 5 * unit, top + 5 * unit);
  }
}

// --- Picture ---

function drawFrame(picture: Picture, width: number, height: number, lookAgain: boolean) {
  const shrink = Math.min(1, LONGEST / Math.max(width, height));
  const w = Math.max(1, Math.round(width * shrink)), h = Math.max(1, Math.round(height * shrink));
  if (original.width !== w || original.height !== h) for (const canvas of [original, marks]) Object.assign(canvas, { width: w, height: h });
  plain.drawImage(picture, 0, 0, w, h);
  if (lookAgain || !fog) {
    const tiny = Math.min(1, SMALL / Math.max(w, h));
    const sw = Math.max(1, Math.round(w * tiny)), sh = Math.max(1, Math.round(h * tiny));
    if (small.canvas.width !== sw || small.canvas.height !== sh) Object.assign(small.canvas, { width: sw, height: sh });
    small.drawImage(original, 0, 0, sw, sh);
    fog = blend(fog, findFog(small.getImageData(0, 0, sw, sh).data, sw, sh), 0.3);
    say(fogWords, FOG[level(fog)]);
  }
  paint();
}

function paint() {
  if (fog) painter.draw(original, original.width, original.height, fog, chosen.settings);
}

/** Makes the picture as large as fits. */
function fit() {
  const scale = Math.min(stage.clientWidth / original.width, stage.clientHeight / original.height);
  const frame = look.parentElement!, tall = `${original.height * scale}px`;
  frame.style.width = `${original.width * scale}px`;
  frame.style.height = tall;
  frame.style.setProperty("--tall", tall);
  stage.style.setProperty("--under", `${document.querySelector<HTMLElement>(".tools")!.offsetHeight + 12}px`);
  mark(boxes);
}

// --- Sources ---

function begin(): number {
  stream?.getTracks().forEach((track) => track.stop());
  stream = null;
  video.srcObject = null;
  get("camera").textContent = "Camera";
  get("speed").hidden = true;
  void awake?.release();
  awake = null;
  fog = null;
  painter.forget();
  say(problem, "");
  return ++turn;
}

function reveal() {
  start.hidden = true;
  stage.hidden = false;
  document.body.classList.remove("quiet");
  mark([]);
  say(foundWords, chosen.marking ? "Looking…" : "Turned off");
  fit();
}

async function lookAtPhoto() {
  if (!chosen.marking) return;
  const mine = turn;
  say(foundWords, "Looking…");
  const answer = await detect("tiny");
  if (mine === turn && chosen.marking) show(answer);
}

async function usePhoto(photo: File) {
  const mine = begin();
  let picture: ImageBitmap;
  try {
    picture = await createImageBitmap(photo);
  } catch {
    if (mine !== turn) return;
    goBack();
    say(problem, "This file can't be opened as a picture. Try a JPEG or PNG.");
    return;
  }
  if (mine !== turn) return;
  drawFrame(picture, picture.width, picture.height, true);
  picture.close();
  reveal();
  await lookAtPhoto();
}

function goBack() {
  stage.hidden = true;
  start.hidden = false;
}

async function useCamera() {
  if (stream) {
    begin();
    goBack();
    start.querySelector("button")!.focus();
    return;
  }
  const mine = begin();
  let opened: MediaStream;
  try {
    opened = await navigator.mediaDevices.getUserMedia({ audio: false, video: { facingMode: { ideal: "environment" }, width: { ideal: LONGEST }, height: { ideal: 720 } } });
  } catch (error) {
    if (mine !== turn) return;
    goBack();
    const refused = error instanceof DOMException && error.name === "NotAllowedError";
    say(problem, refused ? "The camera is blocked. Allow it in your browser's settings, or choose a photo." : "No camera can be opened. Choose a photo instead.");
    return;
  }
  if (mine !== turn) return opened.getTracks().forEach((track) => track.stop());
  stream = opened;
  video.srcObject = opened;
  get("camera").textContent = "Stop camera";
  void stayAwake();
  await video.play();
  let frame = 0, busy = false, shape = 0, counted = 0, since = performance.now();
  const next = () => {
    if (mine !== turn) return;
    if (video.videoWidth) {
      drawFrame(video, video.videoWidth, video.videoHeight, frame % 5 === 0);
      if (frame++ === 0) { reveal(); get("speed").hidden = false; }
      if (original.width !== shape) { shape = original.width; fit(); } // The phone was turned.
      if (!busy && chosen.marking) {
        busy = true;
        void detect("nano").then((answer) => { busy = "error" in answer; if (mine === turn && chosen.marking) show(answer); }); // After an error it stops trying.
      }
      counted++;
      const gone = performance.now() - since;
      if (gone >= 1000) { say(get("fps"), String(Math.round(counted * 1000 / gone))); counted = 0; since += gone; }
    }
    requestAnimationFrame(next);
  };
  next();
}

/** Keeps the screen on while the camera runs, where the browser can. */
async function stayAwake() {
  const mine = turn;
  try {
    const lock = await navigator.wakeLock.request("screen");
    if (mine === turn) awake = lock;
    else void lock.release();
  } catch { /* Not supported, or the battery is low. The screen may dim. */ }
}
document.addEventListener("visibilitychange", () => { if (stream && document.visibilityState === "visible") void stayAwake(); });

// --- Controls ---

const press = (id: string, on: boolean) => get(id).setAttribute("aria-pressed", String(on));

const sliders = NAMES.map((name) => {
  const { label, min, max, step } = SETTINGS[name];
  const row = document.createElement("label"), slider = document.createElement("input"), value = document.createElement("output");
  Object.assign(slider, { type: "range", id: `set-${name}`, min: String(min), max: String(max), step: String(step) });
  slider.oninput = () => {
    chosen.settings = { ...chosen.settings, [name]: Number(slider.value) };
    chosen.preset = "own";
    changed();
  };
  row.htmlFor = slider.id; // Otherwise the label would belong to the number.
  row.append(label, value, slider);
  get("sliders").append(row);
  return () => {
    slider.value = String(chosen.settings[name]);
    value.textContent = step === 1 ? slider.value : chosen.settings[name].toFixed(2);
  };
});
for (const [key, { label, settings }] of Object.entries(PRESETS)) {
  const button = Object.assign(document.createElement("button"), { type: "button", textContent: label });
  button.dataset.preset = key;
  button.onclick = () => { chosen.preset = key; chosen.settings = settings; changed(); };
  get("presets").append(button);
}
for (const [key, label] of Object.entries(MODELS)) get("model").append(new Option(label, key));

function changed() {
  for (const update of sliders) update();
  for (const button of get("presets").querySelectorAll("button")) button.setAttribute("aria-pressed", String(button.dataset.preset === chosen.preset));
  press("marking", chosen.marking);
  get<HTMLSelectElement>("model").value = chosen.model;
  split.value = String(chosen.split);
  original.style.clipPath = `inset(0 ${100 - chosen.split}% 0 0)`;
  save(() => localStorage, chosen);
  if (!stream) { painter.forget(); paint(); } // The camera paints the next frame by itself.
}

split.oninput = () => { chosen.split = Number(split.value); changed(); };
get("compare").onclick = () => { split.hidden = original.hidden = !split.hidden; press("compare", !split.hidden); };
get("tune").onclick = () => { const panel = get("panel"); panel.hidden = !panel.hidden; press("tune", !panel.hidden); };
get("marking").onclick = () => {
  chosen.marking = !chosen.marking;
  changed();
  mark([]);
  say(foundWords, chosen.marking ? "Looking…" : "Turned off");
  if (!stream) void lookAtPhoto();
};
get("model").onchange = () => { chosen.model = get<HTMLSelectElement>("model").value as keyof typeof MODELS; changed(); if (!stream) void lookAtPhoto(); };
get("full").hidden = !document.fullscreenEnabled;
get("full").onclick = async () => {
  if (document.fullscreenElement) return document.exitFullscreen();
  await document.documentElement.requestFullscreen();
  // Phones turn sideways. Computers refuse, which is fine.
  await (screen.orientation as ScreenOrientation & { lock?: (to: string) => Promise<void> }).lock?.("landscape").catch(() => {});
};
document.onfullscreenchange = () => { get("full").textContent = document.fullscreenElement ? "Leave full screen" : "Full screen"; };
marks.onclick = () => document.body.classList.toggle("quiet"); // Tap the picture to hide or show the controls.
new ResizeObserver(() => { if (!stage.hidden) fit(); }).observe(stage);

for (const button of document.querySelectorAll<HTMLButtonElement>("[data-do]")) button.onclick = () => button.dataset.do === "camera" ? void useCamera() : file.click();
file.onchange = () => { const photo = file.files?.[0]; file.value = ""; if (photo) void usePhoto(photo); };

try {
  painter = new Look(look);
  clearer = new Clearer(document.createElement("canvas"));
  changed();
} catch (error) {
  console.error(error);
  say(problem, "This browser can't run the fog filter. Try a newer Chrome, Edge, Safari or Firefox.");
  for (const button of document.querySelectorAll<HTMLButtonElement>("[data-do]")) button.disabled = true;
}
