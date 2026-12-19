// Pictures of the real site for the submission: npm run screenshots
// Real stored data, with the clock half an hour after the forecast. Needs the
// internet for the map background. Skipped in ordinary test runs.
import { expect, type Page, test } from "@playwright/test";
import type { ContextResponse } from "../src/contract/ww.v1.ts";
import { PORTS } from "../playwright.config.ts";

const FOLDER = "../docs/evidence/screenshots";
test.skip(!process.env.SCREENSHOTS, "only for npm run screenshots");

async function open(page: Page, port: number) {
  const context = await page.request.get(`http://127.0.0.1:${PORTS.live}/v1/context?mode=LIVE`).then((r) => r.json()) as ContextResponse;
  await page.clock.setFixedTime(Date.parse(context.reference_time_utc) + 1_800_000);
  await page.goto(`http://127.0.0.1:${port}/#/plan`);
}

test("pictures", async ({ page }, { project }) => {
  test.setTimeout(120_000);
  const asked = new Set<string>(), done = new Set<string>(); // Map tiles.
  page.on("request", (r) => { if (r.url().endsWith(".pbf") && r.url().includes("/planet/")) asked.add(r.url()); });
  page.on("requestfinished", (r) => done.add(r.url()));
  if (project.name === "desktop") await page.setViewportSize({ width: 1366, height: 900 });
  await open(page, PORTS.live);
  await expect(page.locator(".maplibregl-ctrl-attrib")).toContainText("OpenFreeMap", { timeout: 20_000 });
  await expect.poll(() => asked.size > 0 && [...asked].every((url) => done.has(url)), { timeout: 60_000 }).toBe(true);
  await page.waitForTimeout(4000); // The tiles fade in.
  await page.screenshot({ path: `${FOLDER}/${project.name}-first-screen.png` });
  await page.getByText("Why this stretch is not assessed").click();
  await page.evaluate(() => scrollTo(0, 0));
  // Not fullPage: while capturing that, headless Chromium reports a 1 by 1 window for a
  // moment, and the picture catches the map redrawn small. A window as tall as the page doesn't.
  const { width } = page.viewportSize()!;
  await page.setViewportSize({ width, height: await page.evaluate(() => document.documentElement.scrollHeight) });
  await page.waitForTimeout(1000);
  await page.screenshot({ path: `${FOLDER}/${project.name}-whole-page.png` });
  if (project.name !== "desktop") return;
  await page.pdf({ path: `${FOLDER}/printed-plan.pdf`, format: "A4", printBackground: true });
  await open(page, PORTS.public);
  await expect(page.getByRole("heading", { name: /isn't open to the public yet/ })).toBeVisible();
  await page.screenshot({ path: `${FOLDER}/release-gate-closed.png` });
});
