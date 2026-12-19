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
const THUMB = { width: 208, height: 110 }; // The small pictures on the look buttons.

const get = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const look = get<HTMLCanvasElement>("look"), original = get<HTMLCanvasElement>("original"), marks = get<HTMLCanvasElement>("marks");
const video = get<HTMLVideoElement>("video"), file = get<HTMLInputElement>("file"), split = get("split");
const front = get("front"), stage = get("stage"), well = document.querySelector<HTMLElement>(".well")!, frame = get("picture");
const fogWords = get("fog"), foundWords = get("found"), panel = get<HTMLDialogElement>("panel"), help = get<HTMLDialogElement>("help");
const plain = original.getContext("2d")!, pen = marks.getContext("2d")!;
const small = document.createElement("canvas").getContext("2d", { willReadFrequently: true })!;
const thumb = document.createElement("canvas").getContext("2d", { willReadFrequently: true })!;
Object.assign(thumb.canvas, THUMB);

const chosen = load(() => localStorage);
let painter: Look, clearer: Clearer, thumbs: Look | null = null;
let fog: Fog | null = null;
let boxes: Box[] = [];
let stream: MediaStream | null = null;
let awake: WakeLockSentinel | null = null;
let turn = 0; // Goes up with each new source, so late work for an old one is dropped.

const say = (element: HTMLElement, words: string) => { if (element.textContent !== words) element.textContent = words; };
/** Problems show on the front page, or over the picture in the viewer. */
const tell = (words: string) => { say(get("problem"), words); say(get("feedback"), words); };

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
    tell("Vehicles and people can't be marked right now. Only the fog is being cleared.");
    return;
  }
  tell("");
  mark(answer.boxes);
  say(foundWords, found(answer.boxes));
}

function mark(now: Box[]) {
  boxes = now;
  pen.clearRect(0, 0, marks.width, marks.height);
  const unit = Math.max(marks.width / (marks.clientWidth || marks.width), 0.5); // One pixel on screen.
  pen.font = `700 ${15 * unit}px DM, "Overpass Variable", sans-serif`;
  pen.textBaseline = "top";
  for (const { x, y, width, height } of boxes) {
    pen.lineWidth = 5 * unit; pen.strokeStyle = "#071222"; pen.strokeRect(x, y, width, height);
    pen.lineWidth = 2.5 * unit; pen.strokeStyle = "#ffb630"; pen.strokeRect(x, y, width, height);
  }
  const tags: { left: number; top: number; w: number }[] = [];
  for (const { name, x, y } of boxes) { // Surest first. A name that would cover another is left out.
    const tag = { w: pen.measureText(name).width + 10 * unit, h: 22 * unit };
    const left = Math.min(Math.max(0, x), marks.width - tag.w), top = Math.max(0, y - tag.h);
    if (tags.some((t) => left < t.left + t.w && t.left < left + tag.w && Math.abs(top - t.top) < tag.h)) continue;
    tags.push({ left, top, w: tag.w });
    pen.fillStyle = "#ffb630"; pen.fillRect(left, top, tag.w, tag.h);
    pen.fillStyle = "#071222"; pen.fillText(name, left + 5 * unit, top + 5 * unit);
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

/** Each look button shows the middle of the picture in that look. */
function drawThumbs() {
  try {
    thumbs ??= new Look(document.createElement("canvas"));
  } catch {
    return; // The big picture still works. The buttons keep their names.
  }
  const { width, height } = THUMB, scale = Math.min(original.width / width, original.height / height);
  thumb.drawImage(original, (original.width - width * scale) / 2, (original.height - height * scale) / 2, width * scale, height * scale, 0, 0, width, height);
  const seen = findFog(thumb.getImageData(0, 0, width, height).data, width, height);
  for (const [key, { settings }] of Object.entries(PRESETS)) {
    thumbs.forget();
    thumbs.draw(thumb.canvas, width, height, seen, settings);
    get(`thumb-${key}`).querySelector("canvas")!.getContext("2d")!.drawImage(thumbs.canvas, 0, 0);
  }
}

/** Makes the picture as large as fits. */
function fit() {
  if (!original.width) return;
  const scale = Math.min(well.clientWidth / original.width, well.clientHeight / original.height);
  frame.style.width = `${original.width * scale}px`;
  frame.style.height = `${original.height * scale}px`;
  mark(boxes);
}

// --- Sources ---

function begin(): number {
  stream?.getTracks().forEach((track) => track.stop());
  stream = null;
  video.srcObject = null;
  const camera = get("camera");
  camera.innerHTML = '<svg><use href="#i-video" /></svg>Start camera';
  camera.classList.remove("stopLive");
  get("speed").hidden = true;
  void awake?.release();
  awake = null;
  fog = null;
  painter.forget();
  tell("");
  return ++turn;
}

function reveal(source: string) {
  front.hidden = true;
  stage.hidden = false;
  say(get("source"), source);
  get("source").classList.toggle("isLive", !!stream);
  mark([]);
  say(foundWords, chosen.marking ? "Looking…" : "Turned off");
  fit();
  drawThumbs();
  scrollTo({ top: 0, behavior: "instant" });
}

async function lookAtPhoto() {
  if (!chosen.marking) return;
  const mine = turn;
  say(foundWords, "Looking…");
  const answer = await detect("tiny");
  if (mine === turn && chosen.marking) show(answer);
}

async function usePhoto(photo: ImageBitmapSource, source: string) {
  const mine = begin();
  let picture: ImageBitmap;
  try {
    picture = await createImageBitmap(photo);
  } catch {
    if (mine !== turn) return;
    goBack();
    tell("This file can't be opened as a picture. Try a JPEG or PNG.");
    return;
  }
  if (mine !== turn) return;
  drawFrame(picture, picture.width, picture.height, true);
  picture.close();
  reveal(source);
  stage.focus({ preventScroll: true });
  await lookAtPhoto();
}

function goBack() {
  if (panel.open) panel.close();
  narrow();
  stage.hidden = true;
  front.hidden = false;
}

async function useCamera() {
  if (stream) {
    begin();
    goBack();
    front.querySelector<HTMLElement>('[data-do="camera"]')!.focus();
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
    tell(refused ? "The camera is blocked. Allow it in your browser's settings, or choose a photo." : "No camera can be opened. Choose a photo instead.");
    return;
  }
  if (mine !== turn) return opened.getTracks().forEach((track) => track.stop());
  stream = opened;
  video.srcObject = opened;
  const camera = get("camera");
  camera.innerHTML = "<i></i>Stop camera";
  camera.classList.add("stopLive");
  opened.getVideoTracks()[0]?.addEventListener("ended", () => { if (stream === opened) { begin(); goBack(); tell("The camera was disconnected."); } });
  void stayAwake();
  await video.play();
  let count = 0, busy = false, shape = 0, counted = 0, since = performance.now();
  const next = () => {
    if (mine !== turn) return;
    if (video.videoWidth) {
      drawFrame(video, video.videoWidth, video.videoHeight, count % 5 === 0);
      if (count++ === 0) { reveal("Live camera"); get("speed").hidden = false; }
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

/** An illustrative scene: the front page's mountains with haze painted over them. */
async function useSample() {
  const hero = get<HTMLImageElement>("heroImage");
  await hero.decode();
  const tall = innerWidth < 680 && innerWidth < innerHeight;
  const canvas = Object.assign(document.createElement("canvas"), { width: tall ? 760 : 1376, height: tall ? 900 : 774 });
  const brush = canvas.getContext("2d")!, wide = tall ? (hero.naturalHeight * canvas.width) / canvas.height : hero.naturalWidth;
  brush.drawImage(hero, (hero.naturalWidth - wide) * 0.82, 0, wide, hero.naturalHeight, 0, 0, canvas.width, canvas.height);
  const haze = brush.createLinearGradient(0, 0, 0, canvas.height);
  haze.addColorStop(0, "rgba(166,187,212,.22)");
  haze.addColorStop(0.52, "rgba(170,193,224,.46)");
  haze.addColorStop(1, "rgba(158,178,198,.15)");
  brush.fillStyle = haze;
  brush.fillRect(0, 0, canvas.width, canvas.height);
  await usePhoto(canvas, "Sample photo");
}

// --- Controls ---

const press = (id: string, on: boolean) => get(id).setAttribute("aria-pressed", String(on));

/** A comparison handle that follows a finger, a mouse or the arrow keys. */
function handle(slider: HTMLElement, min: number, max: number, value: () => number, change: (to: number) => void) {
  const put = (to: number) => change(Math.min(max, Math.max(min, Math.round(to))));
  const follow = (event: PointerEvent) => {
    const box = slider.parentElement!.getBoundingClientRect();
    put(((event.clientX - box.left) * 100) / box.width);
  };
  slider.onpointerdown = (event) => { slider.setPointerCapture(event.pointerId); follow(event); };
  slider.onpointermove = (event) => { if (slider.hasPointerCapture(event.pointerId)) follow(event); };
  slider.onkeydown = (event) => {
    const step = event.shiftKey ? 10 : 2;
    const to = { ArrowLeft: value() - step, ArrowRight: value() + step, Home: min, End: max }[event.key];
    if (to === undefined) return;
    event.preventDefault();
    put(to);
  };
}
function place(slider: HTMLElement, to: number, edgeBelow: number) {
  slider.parentElement!.style.setProperty("--cut", `${to}%`);
  slider.setAttribute("aria-valuenow", String(to));
  slider.setAttribute("aria-valuetext", `${to}% original`);
  slider.toggleAttribute("data-edge", to < edgeBelow || to > 79);
}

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
  const button = Object.assign(document.createElement("button"), { type: "button", id: `thumb-${key}` });
  const picture = Object.assign(document.createElement("canvas"), THUMB);
  picture.setAttribute("aria-hidden", "true");
  button.append(picture, Object.assign(document.createElement("span"), { textContent: label }));
  button.dataset.preset = key;
  button.onclick = () => { chosen.preset = key; chosen.settings = settings; changed(); };
  get("presets").append(button);
}
for (const [key, label] of Object.entries(MODELS)) get("model").append(new Option(label, key));

function changed() {
  for (const update of sliders) update();
  for (const button of get("presets").querySelectorAll("button")) button.setAttribute("aria-pressed", String(button.dataset.preset === chosen.preset));
  say(get("seen"), PRESETS[chosen.preset]?.label ?? "Your own");
  press("marking", chosen.marking);
  get<HTMLSelectElement>("model").value = chosen.model;
  place(split, chosen.split, 25);
  save(() => localStorage, chosen);
  if (!stream) { painter.forget(); paint(); } // The camera paints the next frame by itself.
}

handle(split, 0, 100, () => chosen.split, (to) => { chosen.split = to; changed(); });
get("compare").onclick = () => { split.hidden = original.hidden = !split.hidden; press("compare", !split.hidden); };
get("tune").onclick = () => panel.showModal();
for (const close of panel.querySelectorAll<HTMLButtonElement>(".closeCam, #done")) close.onclick = () => panel.close();
get("reset").onclick = () => { chosen.preset = "dense"; chosen.settings = PRESETS.dense!.settings; changed(); };
get("marking").onclick = () => {
  chosen.marking = !chosen.marking;
  changed();
  mark([]);
  say(foundWords, chosen.marking ? "Looking…" : "Turned off");
  if (!stream) void lookAtPhoto();
};
get("model").onchange = () => { chosen.model = get<HTMLSelectElement>("model").value as keyof typeof MODELS; changed(); if (!stream) void lookAtPhoto(); };

// Full screen, or a tap on the picture, gives the picture the room. The warning stays.
const full = get("full");
function widen(wide: boolean) {
  stage.classList.toggle("wide", wide);
  const words = wide ? "Leave full screen" : "Full screen";
  full.setAttribute("aria-label", words);
  full.title = words;
  requestAnimationFrame(fit);
}
function narrow() {
  if (document.fullscreenElement) void document.exitFullscreen();
  widen(false);
}
full.onclick = async () => {
  if (stage.classList.contains("wide")) return narrow();
  widen(true);
  if (!document.fullscreenEnabled) return;
  try {
    await stage.requestFullscreen();
    // Phones turn sideways. Computers refuse, which is fine.
    await (screen.orientation as ScreenOrientation & { lock?: (to: string) => Promise<void> }).lock?.("landscape").catch(() => {});
  } catch { /* The wide view is enough. */ }
};
document.addEventListener("fullscreenchange", () => { if (!document.fullscreenElement && stage.classList.contains("wide")) widen(false); });
well.onclick = (event) => { if (!(event.target as Element).closest("button, .splitter")) widen(!stage.classList.contains("wide")); };
addEventListener("keydown", (event) => { if (event.key === "Escape" && stage.classList.contains("wide") && !document.querySelector("dialog[open]")) narrow(); });
new ResizeObserver(() => { if (!stage.hidden) fit(); }).observe(well);

get("quit").onclick = () => { begin(); goBack(); front.querySelector<HTMLElement>('[data-do="camera"]')!.focus(); };
for (const button of document.querySelectorAll<HTMLButtonElement>("[data-do]")) button.onclick = () => button.dataset.do === "camera" ? void useCamera() : file.click();
file.onchange = () => { const photo = file.files?.[0]; file.value = ""; if (photo) void usePhoto(photo, "Photo"); };
get("sample").onclick = () => void useSample();
for (const button of document.querySelectorAll<HTMLButtonElement>("[data-info]")) button.onclick = () => help.showModal();
help.querySelector("button")!.onclick = () => help.close();

// The front page: an illustrative comparison, and the time in India.
let demo = 61;
const demoSplit = get("demoSplit");
handle(demoSplit, 15, 90, () => demo, (to) => { demo = to; place(demoSplit, to, innerWidth > 760 ? 56 : 25); });
place(demoSplit, demo, innerWidth > 760 ? 56 : 25);
const clock = () => say(get("watch"), `${new Date().toLocaleTimeString("en-IN", { timeZone: "Asia/Kolkata", hour: "numeric", minute: "2-digit", hour12: true }).toUpperCase()} IST`);
clock();
setInterval(clock, 10_000);
const menu = document.querySelector<HTMLDetailsElement>(".menu")!;
menu.addEventListener("focusout", (event) => { if (!menu.contains(event.relatedTarget as Node)) menu.open = false; });
menu.addEventListener("keydown", (event) => { if (event.key === "Escape") { menu.open = false; menu.querySelector("summary")!.focus(); } });

try {
  painter = new Look(look);
  clearer = new Clearer(document.createElement("canvas"));
  changed();
} catch (error) {
  console.error(error);
  tell("This browser can't run the fog filter. Try a newer Chrome, Edge, Safari or Firefox.");
  for (const button of document.querySelectorAll<HTMLButtonElement>("[data-do], #sample")) button.disabled = true;
}
