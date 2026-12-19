// The owner's condition for opening the release gate (E2) is proven here in a real
// browser: every journey result shows the exposure notice, prominently.
import { AxeBuilder } from "@axe-core/playwright";
import { expect, type Page, test } from "@playwright/test";
import type { AssessResponse, ContextResponse } from "../src/contract/ww.v1.ts";
import { PORTS } from "../playwright.config.ts";

const HOUR = 3_600_000;
const at = (port: number) => `http://127.0.0.1:${port}/`;
const times = (page: Page) => page.locator(".times dd");
const ist = (utc: string) => new Intl.DateTimeFormat("en-IN", { timeZone: "Asia/Kolkata", hour: "numeric", minute: "2-digit", hour12: true }).format(new Date(utc));

/** Opens the site as if it were half an hour after the stored forecast. */
async function open(page: Page, port: number) {
  const problems: string[] = [];
  page.on("pageerror", (error) => problems.push(error.message));
  await page.route(/^https:/, (route) => route.abort()); // No outside services: the road must show without them.
  const context = await page.request.get(`${at(PORTS.live)}v1/context?mode=LIVE`).then((r) => r.json()) as ContextResponse;
  await page.clock.setFixedTime(Date.parse(context.reference_time_utc) + HOUR / 2);
  await page.goto(at(port));
  return { context, problems };
}

const answer = (page: Page) => page.waitForResponse((r) => r.url().endsWith("/v1/assess") && r.ok()).then((r) => r.json()) as Promise<AssessResponse>;

test("the notice is on screen, large, and above every result", async ({ page }) => {
  const { problems } = await open(page, PORTS.live);
  const notice = page.getByRole("heading", { name: "Winter exposure not assessed" });
  await expect(notice).toBeInViewport({ ratio: 1 }); // Without scrolling, on a phone too.
  const text = page.locator(".notice p");
  await expect(text).toContainText("it says nothing about snow, ice or whether the road is safe");
  await expect(text).toBeInViewport({ ratio: 1 });

  const look = await page.locator(".notice").evaluate((e) => {
    const style = getComputedStyle(e);
    return { ground: style.backgroundColor, opacity: style.opacity, heading: parseFloat(getComputedStyle(e.querySelector("h2")!).fontSize) };
  });
  expect(look).toEqual({ ground: "rgb(255, 210, 31)", opacity: "1", heading: 27 });

  await expect(times(page)).toHaveCount(4);
  const [noticeBox, timesBox] = [await page.locator(".notice").boundingBox(), await page.locator(".times").boundingBox()];
  expect(noticeBox!.y + noticeBox!.height).toBeLessThan(timesBox!.y);
  expect(noticeBox!.width).toBeGreaterThanOrEqual(timesBox!.width - 1);
  expect(problems).toEqual([]);
});

test("the whole notice is on screen without scrolling on a short phone", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 667 });
  const next = answer(page);
  await open(page, PORTS.live);
  const result = await next;
  await expect(times(page)).toHaveCount(4);
  await expect(page.locator(".notice p")).toHaveText(result.exposure_notice!);
  await expect(page.locator(".notice")).toBeInViewport({ ratio: 1 });
  expect(await page.evaluate(() => scrollY)).toBe(0);
  const [box, timesBox] = [(await page.locator(".notice").boundingBox())!, (await page.locator(".times").boundingBox())!];
  expect(box.y + box.height).toBeLessThanOrEqual(667);
  expect(box.y + box.height).toBeLessThan(timesBox.y);
  expect(await page.locator(".notice p").evaluate((e) => parseFloat(getComputedStyle(e).fontSize))).toBeGreaterThanOrEqual(17);
});

test("the notice stays with the result after every change of plan", async ({ page }) => {
  await open(page, PORTS.live);
  await expect(times(page)).toHaveCount(4);
  for (const change of [
    () => page.getByLabel("Leave from").selectOption("KUFRI"),
    () => page.getByLabel("Departure").fill("10:30"),
    () => page.getByRole("slider").fill("45"),
  ]) {
    const next = answer(page);
    await change();
    const result = await next;
    await expect(page.getByText(result.exposure_notice!, { exact: true })).toHaveCount(1);
    await expect(times(page)).toHaveText([result.outbound.departure_utc, result.destination_arrival_utc, result.return_departure_utc, result.home_arrival_utc].map(ist));
  }
  await expect(page.getByRole("heading", { name: /^Kufri to Narkanda and back/ })).toBeVisible();
});

test("no trip is shown if the notice is missing from the answer", async ({ page }) => {
  await page.route("**/v1/assess", async (route) => {
    const response = await route.fetch();
    await route.fulfill({ response, json: { ...await response.json(), exposure_notice: null } });
  });
  await open(page, PORTS.live);
  await expect(page.getByRole("alert")).toContainText("isn't shown");
  await expect(times(page)).toHaveCount(0);
  await expect(page.locator(".map")).toHaveCount(0);
});

test("exposure is never graded and nothing calls the trip safe", async ({ page }) => {
  await open(page, PORTS.live);
  await expect(times(page)).toHaveCount(4);
  await expect(page.locator(".stretch dl")).toContainText("Not assessed");
  const words = await page.locator("main").innerText();
  expect(words).not.toMatch(/\b(low|moderate|elevated|high)\b|safe to|NaN|null|undefined/i);
});

test("the road is drawn and can be picked on the map, without the background", async ({ page }) => {
  await open(page, PORTS.live);
  await expect(page.locator(".stretch .fine").first()).toContainText("Stretch 1 of 40");
  const map = page.locator(".map");
  await map.scrollIntoViewIfNeeded();
  // This label sits 9 px left of and 5 px above its town.
  const town = page.locator(".town", { hasText: "Narkanda" });
  await expect(async () => {
    const label = (await town.boundingBox())!;
    await page.mouse.click(label.x + label.width + 9, label.y + label.height + 5);
    await expect(page.locator(".stretch .fine").first()).toContainText("Stretch 40 of 40", { timeout: 500 });
  }).toPass();
});

test("the two journey strips lie side by side on one axis", async ({ page }) => {
  await open(page, PORTS.live);
  await expect(times(page)).toHaveCount(4);
  const [going, coming] = [page.locator(".strip").first(), page.locator(".strip").last()];
  const [above, below] = [(await going.boundingBox())!, (await coming.boundingBox())!];
  expect(above.y + above.height).toBeLessThan(below.y);
  expect([below.x, below.width]).toEqual([above.x, above.width]);
  await expect(page.locator(".strip [data-selected]")).toHaveCount(2);
  const names = await page.locator(".axis span").all();
  expect(names).toHaveLength(7);
  let right = 0; // No town name runs into the one before it.
  for (const name of names) {
    const box = (await name.boundingBox())!;
    expect(box.x).toBeGreaterThanOrEqual(right);
    right = box.x + box.width;
  }
  expect(right).toBeLessThanOrEqual(above.x + above.width + 1);
  await page.locator(".map").scrollIntoViewIfNeeded();
  await expect(page.getByText("Map background unavailable. The road is still drawn.")).toBeVisible(); // Outside requests are blocked.
});

// A made-up background: one tiled layer. The first few tiles can be lost, or all of them.
for (const [lost, words] of [[1, 0], [Infinity, 1]] as const) {
  test(`the background is called unavailable only when no tile arrives (${lost} lost)`, async ({ page }) => {
    let asked = 0, sent = 0;
    const cors = { "access-control-allow-origin": "*" };
    const pixel = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==", "base64");
    await open(page, PORTS.live);
    await page.route(/^https:\/\/tiles\.openfreemap\.org\/styles\//, (route) => route.fulfill({
      headers: cors,
      json: { version: 8, sources: { base: { type: "raster", tiles: ["https://tiles.test/{z}/{x}/{y}.png"], tileSize: 256 } }, layers: [{ id: "base", type: "raster", source: "base" }] },
    }));
    await page.route("https://tiles.test/**", (route) => {
      if (asked++ < lost) return route.abort();
      sent++;
      return route.fulfill({ headers: cors, contentType: "image/png", body: pixel });
    });
    await page.reload();
    await page.locator(".map").scrollIntoViewIfNeeded();
    await expect.poll(() => (words ? asked : sent)).toBeGreaterThan(0);
    await page.waitForTimeout(1000); // Let the map take in what arrived.
    await expect(page.getByText("Map background unavailable. The road is still drawn.")).toHaveCount(words);
  });
}

test("an official closure is shown apart from exposure, with the notice still there", async ({ page }) => {
  await open(page, PORTS.closed);
  await expect(page.getByRole("alert")).toContainText("An official notice blocks this trip");
  await expect(page.getByText("Official road access: closed.")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Winter exposure not assessed" })).toBeInViewport();
});

test("while the gate is closed the public site shows no trip", async ({ page }) => {
  await open(page, PORTS.public);
  await expect(page.getByRole("heading", { name: "WinterWay isn't open to the public yet" })).toBeVisible();
  await expect(times(page)).toHaveCount(0);
});

test("the fog camera is one click away, and the trip is still there afterwards", async ({ page }) => {
  const { problems } = await open(page, PORTS.live);
  await page.getByLabel("Leave from").selectOption("KUFRI");
  await page.getByRole("slider").fill("45");
  await expect(page.getByRole("heading", { name: /^Kufri to Narkanda and back/ })).toBeVisible();
  // The camera's headers give it several cores. Here they could block the map, so they must be there only.
  expect(await page.evaluate(() => crossOriginIsolated)).toBe(false);

  await page.getByRole("link", { name: "Fog camera" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Fog camera" })).toBeVisible();
  await expect(page.getByText("An empty picture does not mean the road is clear.")).toBeInViewport({ ratio: 1 });
  await expect(page.getByRole("link", { name: "Fog camera" })).toHaveAttribute("aria-current", "page");
  expect(await page.evaluate(() => crossOriginIsolated)).toBe(true);
  expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBe(0);

  await page.getByRole("link", { name: "Trip planner" }).click();
  await expect(page.getByRole("heading", { name: /^Kufri to Narkanda and back/ })).toBeVisible();
  await expect(page.getByRole("slider")).toHaveValue("45");
  await expect(page.getByRole("heading", { name: "Winter exposure not assessed" })).toBeInViewport({ ratio: 1 });
  await expect(page.locator(".town")).not.toHaveCount(0); // The map is drawn.
  expect(await page.evaluate(() => crossOriginIsolated)).toBe(false);
  expect(problems).toEqual([]);
});

test("a departure in the past is refused and the old times go", async ({ page }) => {
  const { context } = await open(page, PORTS.live);
  await expect(times(page)).toHaveCount(4);
  await page.getByLabel("Day").selectOption(context.local_dates[0]!);
  await page.getByLabel("Departure").fill("00:15");
  await expect(page.getByRole("alert")).toContainText("This trip can't be planned");
  await expect(times(page)).toHaveCount(0);
});

test("nothing is cut off sideways", async ({ page }) => {
  await open(page, PORTS.live);
  await expect(times(page)).toHaveCount(4);
  await expect(page.locator(".town")).toHaveCount(7);
  const map = (await page.locator(".map").boundingBox())!;
  const credits = (await page.locator(".maplibregl-ctrl-attrib").boundingBox())!;
  for (const town of await page.locator(".town").all()) {
    const label = (await town.boundingBox())!;
    expect(label.x).toBeGreaterThanOrEqual(map.x);
    expect(label.x + label.width).toBeLessThanOrEqual(map.x + map.width);
    expect(label.y + label.height).toBeLessThanOrEqual(credits.y);
  }
  expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBe(0);
});

test("every official notice is listed in full, blocking or not", async ({ page }) => {
  await open(page, PORTS.closed);
  const notices = page.locator(".notices > li");
  await expect(notices).toHaveCount(2);
  await expect(notices.filter({ hasText: "Road closed: Shimla to Dhalli" })).toContainText("Blocks it");
  await expect(notices.filter({ hasText: "Restriction: Matiana to Narkanda" })).toContainText("Does not block it");
});

test("a stretch explains what the model said, without judging it", async ({ page }) => {
  const next = answer(page);
  await open(page, PORTS.live);
  const result = await next;
  await page.getByText("Why this stretch is not assessed").click();
  const why = page.locator(".why");
  const air = result.traces.find((t) => t.trace_id === result.outbound.traversals[0]!.trace_id)!.inputs.find((i) => i.name === "temperature_2m")!;
  const compared = page.getByRole("table", { name: "Going vs Coming back" });
  await expect(compared).toBeVisible();
  await expect(compared.getByRole("row", { name: /Air temperature/ }).getByRole("cell").first()).toHaveText(`${(air.value as number).toFixed(1)} °C`);
  await expect(why.getByRole("row", { name: /Exposure rules applied/ })).toContainText("None exist");
  await expect(why).toContainText("does not mean the road is clear");
});

test("the comparison is in sight and inside the page", async ({ page }, info) => {
  await open(page, PORTS.live); // 1280 px wide on the desktop project, 375 px on the phone one.
  const compared = page.getByRole("table", { name: "Going vs Coming back" });
  await expect(compared).toBeVisible();
  await expect(page.locator(".why")).not.toHaveAttribute("open");
  await expect(compared.getByRole("rowheader")).toHaveText(["Estimated passage", "Air temperature", "Dew point", "Precipitation in that hour", "Snowfall in that hour", "Sun and shade"]);
  const panel = (await page.locator(".stretch").boundingBox())!;
  const table = (await compared.boundingBox())!;
  expect(table.x).toBeGreaterThanOrEqual(panel.x);
  expect(table.x + table.width).toBeLessThanOrEqual(panel.x + panel.width + 1);
  expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBe(0);
  await page.locator(".compare").screenshot({ path: info.outputPath("compare.png") });
});

test("the printed plan carries the notice, its date and its versions", async ({ page }, info) => {
  const { context } = await open(page, PORTS.live);
  await expect(times(page)).toHaveCount(4);
  await page.emulateMedia({ media: "print" });
  await expect(page.getByRole("heading", { name: "Winter exposure not assessed" })).toBeVisible();
  await expect(page.getByText(/^Printed .* India time\.$/)).toBeVisible();
  await expect(page.getByText(context.context_id)).toBeVisible();
  await expect(page.locator(".planner")).toBeHidden();
  await expect(page.locator("nav")).toBeHidden();
  const pdf = await page.pdf({ format: "A4", path: info.outputPath("plan.pdf"), printBackground: true });
  expect(pdf.toString("latin1").match(/\/Type\s*\/Page\b/g)!.length).toBeLessThanOrEqual(2);
});

for (const scenario of ["live", "closed", "public"] as const) {
  test(`no accessibility rule is broken (${scenario})`, async ({ page }) => {
    await open(page, PORTS[scenario]);
    await expect(page.getByRole("heading", { level: 2 }).first()).toBeVisible();
    if (scenario !== "public") await page.getByText("Why this stretch is not assessed").click();
    const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
    expect(violations.map((v) => [v.id, v.nodes.map((n) => n.target.join(" "))])).toEqual([]);
  });
}

test("the trip can be planned and explored with the keyboard alone", async ({ page }) => {
  await open(page, PORTS.live);
  await expect(times(page)).toHaveCount(4);
  await page.getByRole("slider").focus();
  const next = answer(page);
  await page.keyboard.press("ArrowRight");
  expect((await next).stay_minutes).toBe(135);
  await page.getByRole("button", { name: "Next stretch" }).focus();
  await page.keyboard.press("Enter");
  await expect(page.locator(".stretch .fine").first()).toContainText("Stretch 2 of 40");
});
