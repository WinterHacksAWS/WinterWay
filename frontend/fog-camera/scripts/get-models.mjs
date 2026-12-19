// Downloads the YOLOX models (Apache 2.0, Megvii) and their licence: npm run models
// A file that differs from the one we tested is refused.
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";

const FOLDER = new URL("../../public/fog-camera/models/", import.meta.url);
const RELEASE = "https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/";
const MODELS = {
  "yolox_nano.onnx": "c789161ed43c8269fcd4e67c67eeeb4e80c622da2eb296a20bc6007bd18a0b7d",
  "yolox_tiny.onnx": "427cc366d34e27ff7a03e2899b5e3671425c262ea2291f88bb942bc1cc70b0f7",
};
const sha256 = (data) => createHash("sha256").update(data).digest("hex");
const download = async (url) => {
  const answer = await fetch(url);
  if (!answer.ok) throw new Error(`${url} answered ${answer.status}`);
  return Buffer.from(await answer.arrayBuffer());
};

mkdirSync(FOLDER, { recursive: true });
for (const [name, expected] of Object.entries(MODELS)) {
  const file = new URL(name, FOLDER);
  if (existsSync(file) && sha256(readFileSync(file)) === expected) { console.log(`${name} is already here`); continue; }
  const data = await download(RELEASE + name);
  if (sha256(data) !== expected) throw new Error(`${name} is not the file we tested`);
  writeFileSync(file, data);
  console.log(`${name} downloaded and checked`);
}
const licence = new URL("LICENSE-YOLOX.txt", FOLDER);
if (!existsSync(licence)) writeFileSync(licence, await download("https://raw.githubusercontent.com/Megvii-BaseDetection/YOLOX/0.3.0/LICENSE"));
