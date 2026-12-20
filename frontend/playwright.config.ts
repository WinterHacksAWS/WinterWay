// Browser tests: the built site against the real API with stored data.
// PYTHON names the interpreter that has the project installed (default: python).
import { defineConfig, devices } from "@playwright/test";

const python = process.env.PYTHON ?? "python";
export const PORTS = { live: 5181, closed: 5182, public: 5183, area: 5184 };

// Windows already has Edge. Elsewhere, first run: npx playwright install chromium
const browser = process.platform === "win32" ? { channel: "msedge" } : {};

export default defineConfig({
  testDir: "e2e",
  forbidOnly: true,
  reporter: "list",
  timeout: 90_000, // The 3D map is drawn without a graphics card on CI, which can take most of a minute.
  retries: process.env.CI ? 1 : 0, // A test that passes only the second time is listed as flaky.
  expect: { timeout: 10_000 }, // Four servers and several browsers start together, which is slow on CI.
  use: { ...browser, locale: "en-IN", timezoneId: "America/New_York" }, // Not India, to prove times are.
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"], ...browser } },
    { name: "phone", use: { viewport: { width: 375, height: 812 }, hasTouch: true } },
  ],
  // The four sites share one build, so Vite is told that several previews are meant.
  webServer: Object.entries(PORTS).flatMap(([scenario, port]) => [
    {
      command: `"${python}" -m tests.e2e_server ${scenario} ${port + 1000}`, cwd: "..",
      url: `http://127.0.0.1:${port + 1000}/v1/context?mode=LIVE`, reuseExistingServer: false, timeout: 180_000,
      // The public API answers 503 while the gate is closed, so only its port is awaited.
      ...(scenario === "public" && { url: undefined, port: port + 1000 }),
    },
    {
      command: `npx vite preview --host 127.0.0.1 --port ${port} --strictPort --bypass-lock`,
      env: { WINTERWAY_API: `http://127.0.0.1:${port + 1000}`, ...(scenario === "area" && { WINTERWAY_AREAS: `http://127.0.0.1:${port + 1000}` }) },
      url: `http://127.0.0.1:${port}/`, reuseExistingServer: false,
    },
  ]),
});
