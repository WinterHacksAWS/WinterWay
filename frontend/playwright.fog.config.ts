// Browser tests of the fog camera, on the same built site: run by npm run test:e2e.
import { copyFileSync, mkdirSync } from "node:fs";
import { resolve } from "node:path";
import { defineConfig, devices } from "@playwright/test";

// Part of the foggy photo stands in for the camera: one JPEG is also a valid one-frame MJPEG video.
const camera = resolve("node_modules/.cache/camera.mjpeg");
mkdirSync(resolve(camera, ".."), { recursive: true });
copyFileSync("fog-camera/e2e/camera.jpg", camera);

// Windows already has Edge. Elsewhere, first run: npx playwright install chromium
const browser = {
  ...(process.platform === "win32" && { channel: "msedge" }),
  launchOptions: { args: ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream", `--use-file-for-fake-video-capture=${camera}`] },
};

export default defineConfig({
  testDir: "fog-camera/e2e",
  forbidOnly: true,
  reporter: "list",
  timeout: 60_000,
  workers: 1, // Detection uses several cores.
  use: { ...browser, baseURL: "http://127.0.0.1:5191/fog-camera/" },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"], ...browser } },
    { name: "phone", use: { viewport: { width: 375, height: 812 }, hasTouch: true } },
  ],
  webServer: { command: "npx vite preview --host 127.0.0.1 --port 5191 --strictPort", url: "http://127.0.0.1:5191/fog-camera/", reuseExistingServer: false },
});
