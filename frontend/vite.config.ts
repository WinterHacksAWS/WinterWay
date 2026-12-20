import react from "@vitejs/plugin-react";
import type { Connect, Plugin } from "vite";
import { defineConfig } from "vitest/config";
import { homePage } from "./home-page.ts";

// The browser gives the fog camera several cores only if its page, its worker and the engine's
// files all carry these two headers. The trip planner must not get them: they could block its map.
// On Amplify Hosting, customHttp.yml does the same job.
const isolate: Connect.NextHandleFunction = (request, response, next) => {
  if (/^\/fog-camera\/|^\/node_modules\/onnxruntime-web\//.test(request.url ?? "")) {
    response.setHeader("Cross-Origin-Opener-Policy", "same-origin");
    response.setHeader("Cross-Origin-Embedder-Policy", "require-corp");
  }
  next();
};
const fogCameraHeaders: Plugin = {
  name: "fog-camera-headers",
  configureServer: (server) => { server.middlewares.use(isolate); },
  configurePreviewServer: (server) => { server.middlewares.use(isolate); },
};

// This server shows both pages. The fog camera is built by vite.fog.config.ts.
export default defineConfig({
  plugins: [react(), fogCameraHeaders, homePage()],
  // The local API: python -m scripts.local_api
  // The browser tests of trips on other roads also forward /areas to their test API, which serves the tiny made-up area.
  // Without WINTERWAY_AREAS (every real build), /areas/ is the site's own folder public/areas/.
  server: {
    port: 5173, strictPort: true,
    proxy: {
      "/v1": process.env.WINTERWAY_API ?? "http://127.0.0.1:8000",
      ...(process.env.WINTERWAY_AREAS && { "/areas": process.env.WINTERWAY_AREAS }),
    },
  },
  // Vite can't see that the fog camera's worker needs this. Found late, it would reload the page and lose the first photo.
  optimizeDeps: { include: ["onnxruntime-web/wasm"] },
  // The other tests in test/ run with node --test.
  test: { environment: "jsdom", include: ["test/**/*.test.tsx", "fog-camera/test/**/*.test.ts"] },
});
