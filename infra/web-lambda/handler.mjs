// Serves the built website (frontend/dist, copied to ./site by scripts/build_web_lambda.py) from a Lambda function URL.
// Used because this AWS account may not create CloudFront distributions or Amplify apps until AWS verifies it.
// Read-only: GET and HEAD of files in the package, nothing else.
import { createReadStream, statSync } from "node:fs";
import path from "node:path";
import { pipeline } from "node:stream/promises";

const ROOT = path.join(process.env.LAMBDA_TASK_ROOT || path.dirname(new URL(import.meta.url).pathname), "site");

const TYPES = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".mjs": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json",
  ".wasm": "application/wasm",
  ".onnx": "application/octet-stream",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".ico": "image/x-icon",
  ".woff2": "font/woff2",
  ".txt": "text/plain; charset=utf-8",
  ".webmanifest": "application/manifest+json",
};

function isFile(p) {
  try {
    return statSync(p).isFile();
  } catch {
    return false;
  }
}

function text(statusCode, body, extra = {}) {
  return { statusCode, headers: { "content-type": "text/plain; charset=utf-8", "cache-control": "no-store", ...extra }, body };
}

// Decides the answer for one request. Exported for the local test.
export function resolve(method, rawPath, acceptEncoding = "") {
  if (method !== "GET" && method !== "HEAD") return text(405, "Method not allowed\n", { allow: "GET, HEAD" });
  let urlPath;
  try {
    urlPath = decodeURIComponent(rawPath || "/");
  } catch {
    return text(400, "Bad request\n");
  }
  if (urlPath === "/fog-camera") return text(301, "", { location: "/fog-camera/" });
  if (urlPath.endsWith("/")) urlPath += "index.html";
  const file = path.join(ROOT, path.posix.normalize(urlPath));
  if (!file.startsWith(ROOT + path.sep) || !isFile(file)) return text(404, "Not found\n");

  const ext = path.extname(file).toLowerCase();
  const rel = path.relative(ROOT, file).split(path.sep).join("/");
  const headers = {
    "content-type": TYPES[ext] || "application/octet-stream",
    "x-content-type-options": "nosniff",
    "cache-control": ext === ".html" ? "no-cache" : rel.includes("assets/") ? "public, max-age=31536000, immutable" : "public, max-age=3600",
  };
  // The same two headers as customHttp.yml, for the fog camera only: they could block the trip planner's map.
  if (rel.startsWith("fog-camera/")) {
    headers["cross-origin-opener-policy"] = "same-origin";
    headers["cross-origin-embedder-policy"] = "require-corp";
  }
  let send = file;
  if (isFile(file + ".gz")) {
    headers.vary = "accept-encoding";
    if (/\bgzip\b/.test(acceptEncoding)) {
      send = file + ".gz";
      headers["content-encoding"] = "gzip";
    }
  }
  headers["content-length"] = String(statSync(send).size);
  return { statusCode: 200, headers, file: send };
}

async function serve(event, responseStream) {
  const h = event.headers || {};
  const answer = resolve(event.requestContext?.http?.method, event.rawPath, h["accept-encoding"] || "");
  const out = awslambda.HttpResponseStream.from(responseStream, { statusCode: answer.statusCode, headers: answer.headers });
  if (answer.file && event.requestContext.http.method === "GET") {
    await pipeline(createReadStream(answer.file), out);
  } else {
    out.write(answer.body || "");
    out.end();
  }
}

export const handler = globalThis.awslambda ? awslambda.streamifyResponse(serve) : serve;
