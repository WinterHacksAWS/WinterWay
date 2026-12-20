// Proven here in a real browser: every journey result leads with its winter exposure outcome in PRD 13's words, with
// road access apart from it, prominently (and, for a release that assesses nothing, the owner's notice: E2).
import { AxeBuilder } from "@axe-core/playwright";
import { expect, type Page, test } from "@playwright/test";
import type { AssessResponse, ContextResponse } from "../src/contract/ww.v1.ts";
import { PORTS } from "../playwright.config.ts";

const HOUR = 3_600_000;
const at = (port: number) => `http://127.0.0.1:${port}/`;
const times = (page: Page) => page.locator(".bigTimes b");
const ist = (utc: string) => new Intl.DateTimeFormat("en-IN", { timeZone: "Asia/Kolkata", hour: "numeric", minute: "2-digit", hour12: true }).format(new Date(utc));

/** Opens the site as if it were half an hour after the stored forecast. */
async function open(page: Page, port: number) {
  const problems: string[] = [];
  page.on("pageerror", (error) => problems.push(error.message));
  // The context, not the page, so the map's workers can't reach outside services either. The road must show without them.
  await page.context().route(/^https:/, (route) => route.abort());
  const context = await page.request.get(`${at(PORTS.live)}v1/context?mode=LIVE`).then((r) => r.json()) as ContextResponse;
  await page.clock.setFixedTime(Date.parse(context.reference_time_utc) + HOUR / 2);
  await page.goto(at(port) + "#/plan"); // The home screen is at "/".
  return { context, problems };
}

const answer = (page: Page) => page.waitForResponse((r) => r.url().endsWith("/v1/assess") && r.ok()).then((r) => r.json()) as Promise<AssessResponse>;

/** Opens the Edit trip panel, unless its fields are already in the page. */
async function editTrip(page: Page) {
  if (!(await page.getByLabel("Leave from").isVisible())) await page.getByRole("button", { name: "Edit trip" }).click();
}
/** Closes the Edit trip panel, then shows one of the trip's tabs. The map has a tab of its own on a phone only. */
async function show(page: Page, name?: "Map" | "Itinerary" | "Weather" | "Road & alerts") {
  await expect(page.getByRole("tablist", { name: "Your trip" })).toBeVisible(); // The trip is on screen.
  const done = page.getByRole("button", { name: "Show my trip" });
  if (await done.isVisible()) await done.click();
  if (!name) return;
  const tab = page.getByRole("tab", { name, exact: true });
  if (await tab.isVisible()) await tab.click();
}

test("the exposure outcome is on screen, large, and above every result", async ({ page }) => {
  const { problems } = await open(page, PORTS.live);
  // The stored forecast has no snowfall on the road, and no freezing air, so the owner's rules (E8) find nothing to warn about.
  const notice = page.getByRole("heading", { name: "Low weather level both ways · No official closure notices" });
  await expect(notice).toBeInViewport({ ratio: 1 }); // Without scrolling, on a phone too.
  const text = page.locator(".notice .said > p");
  await expect(text).toContainText("No snowfall or freezing air is forecast for the hours you drive.");
  await expect(text).toContainText("Ice, snow already on the road and closures are not checked.");
  await expect(text).toBeInViewport({ ratio: 1 });

  // Not faded, and larger than the text around it.
  const look = await page.locator(".notice").evaluate((e) => ({
    opacity: getComputedStyle(e).opacity,
    heading: parseFloat(getComputedStyle(e.querySelector("h2")!).fontSize),
    text: parseFloat(getComputedStyle(e.querySelector("p")!).fontSize),
  }));
  expect(look.opacity).toBe("1");
  expect(look.heading).toBeGreaterThanOrEqual(19);
  expect(look.text).toBeGreaterThanOrEqual(16);

  await expect(times(page)).toHaveCount(2);
  // It is the first thing in the Risk analysis tab, which the planner opens on, and the level is beside the times too.
  await expect(page.getByRole("tab", { name: "Risk analysis" })).toHaveAttribute("aria-selected", "true");
  await expect(page.locator(".tripLevel")).toHaveText("Weather level Low");
  const [noticeBox, checkedBox] = [await page.locator(".notice").boundingBox(), await page.locator(".factors").boundingBox()];
  expect(noticeBox!.y + noticeBox!.height).toBeLessThan(checkedBox!.y);
  expect(problems).toEqual([]);
});

test("the whole notice is on screen without scrolling on a short phone", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 667 });
  const next = answer(page);
  await open(page, PORTS.live);
  const result = await next;
  await expect(times(page)).toHaveCount(2);
  await expect(page.locator(".notice .said > p")).toContainText("are not checked."); // What the rules don't assess, in short
  await expect(page.locator(".how").last()).toContainText(result.source_limitations[0]!); // and in full.
  await expect(page.locator(".notice")).toBeInViewport({ ratio: 1 });
  expect(await page.evaluate(() => scrollY)).toBe(0);
  expect(await page.locator(".notice .said > p").evaluate((e) => parseFloat(getComputedStyle(e).fontSize))).toBeGreaterThanOrEqual(16);
});

test("the outcome stays with the result after every change of plan", async ({ page }) => {
  await open(page, PORTS.live);
  await expect(times(page)).toHaveCount(2);
  await editTrip(page);
  for (const change of [
    () => page.getByLabel("Leave from").selectOption("KUFRI"),
    () => page.getByLabel("Departure").fill("10:30"),
    () => page.getByRole("slider", { name: /Stay in/ }).fill("45"),
  ]) {
    const next = answer(page);
    await change();
    const result = await next;
    expect(result.exposure_assessment).toBe("ASSESSED");
    await expect(page.locator(".notice h2")).toHaveText(/^Low weather level/);
    await expect(times(page)).toHaveText([result.outbound.departure_utc, result.home_arrival_utc].map(ist));
  }
  await show(page, "Itinerary");
  await expect(page.getByRole("heading", { level: 1, name: /^Kufri\s+to\s+Narkanda/ })).toBeVisible();
});

test("no trip is shown if an unassessed answer comes without its notice", async ({ page }) => {
  await page.route("**/v1/assess", async (route) => {
    const response = await route.fetch();
    await route.fulfill({ response, json: { ...await response.json(), exposure_assessment: "EXPOSURE_NOT_ASSESSED", exposure_notice: null } });
  });
  await open(page, PORTS.live);
  await expect(page.getByRole("alert")).toContainText("isn't shown");
  await expect(times(page)).toHaveCount(0);
  await expect(page.locator(".map")).toHaveCount(0);
});

test("every stretch carries the API's grade, and nothing calls the trip safe", async ({ page }) => {
  await open(page, PORTS.live);
  await expect(times(page)).toHaveCount(2);
  await expect(page.locator(".stretch dl")).toContainText("Low both ways");
  const words = await page.locator("main").innerText();
  expect(words).not.toMatch(/\bsafe\b|NaN|null|undefined/i);
  expect(words).not.toMatch(/Winter exposure not assessed/);
});

test("the road is drawn and can be picked on the map, without the background", async ({ page }) => {
  await open(page, PORTS.live);
  await show(page, "Map");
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
  await expect(times(page)).toHaveCount(2);
  // A pair of strips, going above and coming back below. Official access has its own only when a notice covers the road.
  for (const show of ["exposure"]) {
    const strips = page.locator(`[aria-labelledby="${show}-strips-title"] .strip`);
    await expect(strips).toHaveCount(2);
    const [above, below] = [(await strips.first().boundingBox())!, (await strips.last().boundingBox())!];
    expect(above.y + above.height).toBeLessThan(below.y);
    expect([below.x, below.width]).toEqual([above.x, above.width]);
    await expect(page.locator(`[aria-labelledby="${show}-strips-title"] .strip [data-selected]`)).toHaveCount(2);
  }
  const above = (await page.locator('[aria-labelledby="exposure-strips-title"] .strip').first().boundingBox())!;
  const names = await page.locator('[aria-labelledby="exposure-strips-title"] .axis span').all();
  expect(names).toHaveLength(7);
  let right = 0; // No town name runs into the one before it.
  for (const name of names) {
    const box = (await name.boundingBox())!;
    expect(box.x).toBeGreaterThanOrEqual(right);
    right = box.x + box.width;
  }
  expect(right).toBeLessThanOrEqual(above.x + above.width + 1);
  await show(page, "Map");
  await page.locator(".map").scrollIntoViewIfNeeded();
  await expect(page.getByText("Map background unavailable. The road is still drawn.")).toBeVisible(); // Outside requests are blocked.
});

// A made-up background: the map's vector source, served from a test host. The first few tiles can be lost, or all of them.
// Its tiles are fetched by the map's workers, so the routes are on the browser context, and win over open()'s block.
for (const [lost, words] of [[1, 0], [Infinity, 1]] as const) {
  test(`the background is called unavailable only when no tile arrives (${lost} lost)`, async ({ page }) => {
    let asked = 0, sent = 0;
    const cors = { "access-control-allow-origin": "*" };
    await open(page, PORTS.live);
    await page.context().route("https://tiles.openfreemap.org/planet", (route) => route.fulfill({
      headers: cors,
      json: { tilejson: "3.0.0", tiles: ["https://tiles.test/{z}/{x}/{y}.pbf"], minzoom: 0, maxzoom: 14 },
    }));
    await page.context().route("https://tiles.test/**", (route) => {
      if (asked++ < lost) return route.abort();
      sent++;
      return route.fulfill({ headers: cors, contentType: "application/x-protobuf", body: Buffer.alloc(0) }); // An empty tile is a valid one.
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
  await show(page, "Itinerary");
  await show(page, "Road & alerts");
  await expect(page.getByRole("heading", { name: /^Road closed: Shimla to Dhalli/ })).toBeVisible();
  await expect(page.locator('[aria-labelledby="access-strips-title"] .strip')).toHaveCount(2);
  await page.getByRole("tab", { name: "Risk analysis" }).click();
  await expect(page.getByRole("heading", { name: "Official restriction applies · Official closure applies" })).toBeVisible();
  await expect(page.locator(".notice h2")).toBeVisible();
});

test("while the gate is closed the public site shows no trip", async ({ page }) => {
  await open(page, PORTS.public);
  await expect(page.getByRole("heading", { name: "WinterWay isn't open to the public yet" })).toBeVisible();
  await expect(times(page)).toHaveCount(0);
});

test("the fog camera is one click away, and the trip is still there afterwards", async ({ page }) => {
  const { problems } = await open(page, PORTS.live);
  await editTrip(page);
  await page.getByLabel("Leave from").selectOption("KUFRI");
  await page.getByRole("slider", { name: /^Stay in/ }).fill("45");
  await show(page, "Itinerary");
  await expect(page.getByRole("heading", { level: 1, name: /^Kufri\s+to\s+Narkanda/ })).toBeVisible();
  // The camera's headers give it several cores. Here they could block the map, so they must be there only.
  expect(await page.evaluate(() => crossOriginIsolated)).toBe(false);

  await siteLink(page, "Fog camera");
  await expect(page.getByRole("heading", { level: 1, name: "Fog camera" })).toBeVisible();
  await expect(page.locator("#front .safety")).toContainText("An empty picture does not mean the road is clear.");
  await expect(page.locator("#front .safety")).toBeInViewport({ ratio: 1 });
  await expect(page.locator('#front nav a[href="/fog-camera/"]').first()).toHaveAttribute("aria-current", "page");
  expect(await page.evaluate(() => crossOriginIsolated)).toBe(true);
  expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBe(0);

  await siteLink(page, "Trip planner");
  await show(page, "Itinerary");
  await expect(page.getByRole("heading", { level: 1, name: /^Kufri\s+to\s+Narkanda/ })).toBeVisible();
  await expect(page.locator("#stay")).toHaveValue("45"); // In the closed Edit trip panel.
  await expect(page.locator(".tripLevel")).toBeInViewport({ ratio: 1 });
  await expect(page.locator(".town")).not.toHaveCount(0); // The map is drawn.
  expect(await page.evaluate(() => crossOriginIsolated)).toBe(false);
  expect(problems).toEqual([]);
});

test("the home page is the front door and its buttons open the real features", async ({ page }) => {
  // The home page draws its road in 3D and is loaded again after each of the five features: slow on CI.
  test.setTimeout(120_000);
  const problems: string[] = [];
  page.on("pageerror", (error) => problems.push(error.message));
  page.on("response", (r) => { if (r.status() >= 400) problems.push(`${r.status()} ${r.url()}`); });
  await page.context().route(/^https:/, (route) => route.abort());
  const assessed: string[] = [];
  page.on("request", (r) => { if (r.url().endsWith("/v1/assess")) assessed.push(r.url()); });
  for (const door of ["", "#/"]) {
    await page.goto(at(PORTS.live) + door);
    await expect(page).toHaveURL(/\/home\.html$/);
  }
  await expect(page.getByRole("heading", { level: 1, name: /Any road in\s*Himachal/ })).toBeVisible();
  // The build gives its pictures and fonts files of their own (home-page.ts), and the scene still draws with them.
  expect(await page.evaluate(() => document.documentElement.outerHTML.includes(";base64,"))).toBe(false);
  await expect(page.locator("#world")).toHaveClass(/ready/, { timeout: 30_000 });
  await expect(page.locator("#links [data-open]")).toHaveCount(5);
  await expect(page.locator('#links [data-open="sources"]')).toHaveCount(0); // The owner took Data & sources off the list.
  expect(assessed).toEqual([]); // Nothing is assessed until the planner is opened.

  // Each of the page's own previews is replaced by the real feature.
  for (const [button, address] of [["planner", /\/#\/plan$/], ["weather", /\/#\/plan$/], ["notices", /\/#\/notices$/], ["fog", /\/fog-camera\/$/]] as const) {
    await page.locator(`#links [data-open="${button}"]`).click();
    await expect(page).toHaveURL(address);
    await expect(page.locator("#sheet[open]")).toHaveCount(0);
    await page.goBack();
    await expect(page).toHaveURL(/\/home\.html$/);
  }

  await page.goto(at(PORTS.live) + "home.html"); // Back at the top: further down, the page makes its opening buttons inert.
  await page.locator(".cta").click(); // Plan a trip
  await expect(page.locator(".notice h2")).toHaveText(/^Low weather level/);
  await expect(page.locator('header.site .pages a[href="#/plan"]')).toHaveAttribute("aria-current", "page");
  await siteLink(page, "Fog camera");
  await expect(page.getByRole("heading", { level: 1, name: "Fog camera" })).toBeVisible();
  expect(await page.evaluate(() => crossOriginIsolated)).toBe(true);
  await siteLink(page, "Home");
  await expect(page).toHaveURL(/\/home\.html$/);
  expect(problems).toEqual([]);
});

test("the planner's header is the fog camera's header", async ({ page }) => {
  await open(page, PORTS.live);
  await expect(times(page)).toHaveCount(2);
  const header = async () => page.locator("header").first().evaluate((h) => {
    const brand = h.querySelector<HTMLElement>(".brand")!, box = h.getBoundingClientRect();
    return {
      height: Math.round(box.height), left: Math.round(box.left), right: Math.round(box.right),
      brand: [getComputedStyle(brand).fontSize, brand.textContent!.trim()],
      pages: [...h.querySelectorAll<HTMLAnchorElement>('nav[aria-label="Pages"] > a')].map((a) => a.textContent),
      menu: !!h.querySelector('details summary[aria-label="Menu"]'),
      clock: /^\d{1,2}:\d{2} [AP]M IST$/.test(h.querySelector(".watch, #watch")!.textContent!),
    };
  });
  const planner = await header();
  await siteLink(page, "Fog camera");
  await expect(page.getByRole("heading", { level: 1, name: "Fog camera" })).toBeVisible();
  expect(await header()).toEqual(planner);
  expect(planner.pages).toEqual(["Home", "Trip planner", "Fog camera", "Road notices"]);
});

test("road notices list the trip's own notices and nothing else", async ({ page }) => {
  const { problems } = await open(page, PORTS.closed);
  let assessed = 0;
  page.on("request", (r) => { if (r.url().endsWith("/v1/assess")) assessed++; });
  await page.goto(at(PORTS.closed) + "#/notices");
  await expect(page.getByRole("heading", { level: 1, name: /Road\s*notices/ })).toBeVisible();
  await expect(page.getByRole("alert")).toContainText("An official notice blocks this trip");
  const records = page.locator(".rnRecord");
  await expect(records).toHaveCount(2);
  await expect(records.filter({ hasText: "Shimla – Dhalli" })).toContainText("Closed");
  await records.filter({ hasText: "Shimla – Dhalli" }).locator("summary").click();
  await expect(records.filter({ hasText: "Shimla – Dhalli" })).toContainText("Blocks it");
  const before = assessed;

  await page.getByLabel("Road stretch").selectOption({ label: "Kufri – Fagu" });
  await expect(records).toHaveCount(0);
  await expect(page.getByText(/^No notice covers this stretch\./)).toBeVisible();
  await page.getByRole("button", { name: "All stretches" }).click();
  await expect(records).toHaveCount(2);
  await expect(page.getByText(/sample|fictional/i)).toHaveCount(0);
  expect(assessed).toBe(before); // Reading the notices never asks for the trip again.
  expect(problems).toEqual([]);
});

/** The site's links are in its header, or in its menu at 920 px wide or less, on every page. */
async function siteLink(page: Page, name: string) {
  if (page.viewportSize()!.width > 920) return page.getByRole("navigation", { name: "Pages" }).getByRole("link", { name, exact: true }).click();
  await page.locator(".menu summary").click();
  await page.getByRole("navigation", { name: "Menu" }).getByRole("link", { name, exact: true }).click();
}

test("a departure in the past is refused and the old times go", async ({ page }) => {
  const { context } = await open(page, PORTS.live);
  await expect(times(page)).toHaveCount(2);
  await editTrip(page);
  await page.getByLabel("Day").selectOption(context.local_dates[0]!);
  await page.getByLabel("Departure").fill("00:15");
  await expect(page.getByRole("alert")).toContainText("This trip can't be planned");
  await expect(times(page)).toHaveCount(0);
});

test("nothing is cut off sideways", async ({ page }) => {
  await open(page, PORTS.live);
  await expect(times(page)).toHaveCount(2);
  await expect(page.locator(".town")).toHaveCount(7);
  const map = (await page.locator(".map").boundingBox())!;
  const credits = (await page.locator(".maplibregl-ctrl-attrib").boundingBox())!;
  for (const town of await page.locator(".town:visible").all()) {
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
  await show(page, "Weather");
  await page.getByText(/^Why this stretch is /).click();
  const why = page.locator(".why");
  const air = result.traces.find((t) => t.trace_id === result.outbound.traversals[0]!.trace_id)!.inputs.find((i) => i.name === "temperature_2m")!;
  const compared = page.getByRole("table", { name: "Going vs Coming back" });
  await expect(compared).toBeVisible();
  await expect(compared.getByRole("row", { name: /Air temperature/ }).getByRole("cell").first()).toHaveText(`${(air.value as number).toFixed(1)} °C`);
  await expect(why.getByRole("row", { name: /^Weather level/ })).toContainText("Low");
  await expect(why.getByRole("row", { name: /^Rule checks/ })).toContainText("Snowfall in that hour 0 cm; the rule needs more than 0 cm: not met");
  await expect(why).toContainText("does not mean the road is clear");
});

test("the comparison is in sight and inside the page", async ({ page }, info) => {
  await open(page, PORTS.live); // 1280 px wide on the desktop project, 375 px on the phone one.
  await show(page, "Weather");
  const compared = page.getByRole("table", { name: "Going vs Coming back" });
  await expect(compared).toBeVisible();
  await expect(page.locator(".why")).not.toHaveAttribute("open");
  await expect(compared.getByRole("rowheader")).toHaveText(["Estimated passage", "Weather level", "Air temperature", "Dew point", "Precipitation in that hour", "Snowfall in that hour", "Sun and shade"]);
  const panel = (await page.locator("#panel-wx").boundingBox())!;
  const table = (await compared.boundingBox())!;
  expect(table.x).toBeGreaterThanOrEqual(panel.x);
  expect(table.x + table.width).toBeLessThanOrEqual(panel.x + panel.width + 1);
  expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBe(0);
  await page.locator(".compare").screenshot({ path: info.outputPath("compare.png") });
});

/** What the PDF must carry, whichever way printing started: the outcome, the towns, the map, the date and the versions. */
async function checkSheet(page: Page, context: ContextResponse, file: string) {
  await page.emulateMedia({ media: "print" });
  const sheet = page.locator(".tripSheet");
  await expect(sheet.getByRole("heading", { name: "Low weather level both ways" })).toBeVisible();
  await expect(sheet.getByRole("table", { name: "Town timetable" }).locator("tbody tr")).toHaveCount(7);
  await expect(sheet.getByRole("heading", { name: "Route map" })).toBeVisible();
  await expect(page.getByText(/^Printed .* India time\.$/)).toBeVisible();
  await expect(page.getByText(context.context_id)).toBeVisible();
  await expect(page.locator(".plannerView")).toBeHidden(); // The sheet alone is printed.
  await expect(page.locator(".planner")).toBeHidden();
  for (const nav of await page.locator("nav").all()) await expect(nav).toBeHidden(); // The page switch and the menu.
  const pdf = await page.pdf({ path: file, preferCSSPageSize: true, printBackground: true });
  expect(pdf.toString("latin1").match(/\/Type\s*\/Page\b/g)!.length).toBe(2); // The trip, then the map and notices.
}

test("Download PDF saves the whole trip, named after it, for use without a network", async ({ page }, info) => {
  const { context } = await open(page, PORTS.live);
  await show(page, "Itinerary");
  await expect(times(page)).toHaveCount(2);
  await page.evaluate(() => {
    window.print = () => void ((window as unknown as { printedAs: string }).printedAs = document.title);
  });
  await page.getByRole("button", { name: "Download PDF" }).click();
  expect(await page.evaluate(() => (window as unknown as { printedAs: string }).printedAs)).toBe("WinterWay_Shimla_Narkanda");
  await checkSheet(page, context, info.outputPath("trip.pdf"));
});

test("printing from the browser's own menu prints the same sheet", async ({ page }, info) => {
  const { context } = await open(page, PORTS.live);
  await expect(times(page)).toHaveCount(2);
  await checkSheet(page, context, info.outputPath("plan.pdf"));
});

for (const scenario of ["live", "closed", "public"] as const) {
  test(`no accessibility rule is broken (${scenario})`, async ({ page }) => {
    await open(page, PORTS[scenario]);
    await expect(page.getByRole("heading", { level: 2 }).first()).toBeVisible();
    if (scenario !== "public") {
      await show(page, "Weather");
      await page.getByText(/^Why this stretch is /).click();
    }
    const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
    expect(violations.map((v) => [v.id, v.nodes.map((n) => n.target.join(" "))])).toEqual([]);
  });
}

test("no accessibility rule is broken (home page)", async ({ page }) => {
  await page.context().route(/^https:/, (route) => route.abort());
  await page.goto(at(PORTS.live) + "home.html");
  await expect(page.locator("#links [data-open]")).toHaveCount(5);
  const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(violations.map((v) => [v.id, v.nodes.map((n) => n.target.join(" "))])).toEqual([]);
});

test("the trip can be planned and explored with the keyboard alone", async ({ page }) => {
  await open(page, PORTS.live);
  await expect(times(page)).toHaveCount(2);
  await page.getByRole("button", { name: "Edit trip" }).focus();
  await page.keyboard.press("Enter");
  await expect(page.getByLabel("Leave from")).toBeFocused(); // The panel takes the focus.
  await page.getByRole("slider", { name: /Stay in/ }).focus();
  const next = answer(page);
  await page.keyboard.press("ArrowRight");
  expect((await next).stay_minutes).toBe(135);
  await page.keyboard.press("Escape");
  await expect(page.getByRole("button", { name: "Edit trip" })).toBeFocused(); // And gives it back.
  await show(page, "Map"); // On a phone the map and the stretch picked have a tab of their own.
  await page.getByRole("button", { name: "Next stretch" }).focus();
  await page.keyboard.press("Enter");
  await expect(page.locator(".stretch .fine").first()).toContainText("Stretch 2 of 40");
});

/** How many pixels of the map have this colour, from a picture of it: what a traveller sees, not what the code asked for. */
async function painted(page: Page, colour: string) {
  const picture = (await page.locator(".canvasHost").screenshot()).toString("base64");
  return page.evaluate(async ([data, name]) => {
    const image = await createImageBitmap(await (await fetch(`data:image/png;base64,${data}`)).blob());
    const canvas = new OffscreenCanvas(image.width, image.height), draw = canvas.getContext("2d")!;
    draw.drawImage(image, 0, 0);
    const value = getComputedStyle(document.documentElement).getPropertyValue(name!).trim();
    const want = [1, 3, 5].map((i) => parseInt(value.slice(i, i + 2), 16));
    const { data: seen } = draw.getImageData(0, 0, image.width, image.height);
    let count = 0;
    for (let i = 0; i < seen.length; i += 4) if (want.every((v, k) => Math.abs(seen[i + k]! - v) <= 12)) count++;
    return count;
  }, [picture, colour]);
}

test("the map draws the road in the colours of its key: grades, and an official closure in its own colour", async ({ page }) => {
  await open(page, PORTS.closed);
  await show(page, "Map");
  await expect(page.locator(".position")).toBeAttached(); // The road and the sun are drawn.
  // Winter exposure first: no snowfall in the stored forecast, so every stretch is Low.
  await expect.poll(() => painted(page, "--tier-low")).toBeGreaterThan(200);
  expect(await painted(page, "--closed")).toBe(0); // A grade never shows access.
  await page.getByRole("button", { name: "Road access", exact: true }).click();
  // The closure is at the start of the road, under the dot of the drive: move the dot on.
  for (let i = 0; i < 2; i++) await page.getByRole("slider", { name: "Light along your drive" }).press("PageUp");
  await expect.poll(() => painted(page, "--closed")).toBeGreaterThan(20);
  expect(await painted(page, "--tier-low")).toBe(0); // And access never shows a grade.
});

test("blocked external tiles leave the full road, attribution and flat map available", async ({page})=>{
 const {problems}=await open(page,PORTS.live);
 await expect(page.locator(".map .town")).toHaveCount(7);
 await expect(page.locator(".maplibregl-ctrl-attrib")).toContainText("Mapzen Terrarium via AWS Open Data");
 await expect(page.getByRole("button",{name:"Switch to 2D"})).toHaveCount(0);
 await show(page,"Map");
 await page.getByRole("button",{name:"Fit the road"}).click();
 await expect(times(page)).toHaveCount(2);
 expect(problems).toEqual([]);
});

test("illustrated return follows the API, with no reassessment or autoplay under reduced motion", async ({page})=>{
 await page.emulateMedia({reducedMotion:"reduce"});
 let calls=0;
 page.on("request",r=>{if(r.url().endsWith("/v1/assess"))calls++});
 const next=answer(page);
 await open(page,PORTS.live);
 const result=await next;
 await show(page,"Map");
 const slider=page.getByRole("slider",{name:"Light along your drive"});
 await slider.press("End");
 await expect(slider).toHaveAttribute("aria-valuetext",new RegExp(ist(result.home_arrival_utc).replace(/\s/g,"\\s")+", Return"));
 await slider.press("Home");
 await slider.press("Shift+ArrowRight");
 await expect(slider).toHaveValue("600000");
 await expect(page.getByRole("button",{name:"Play the drive"})).toHaveCount(0);
 await expect(page.locator(".map .position")).toHaveCount(1);
 expect(calls).toBe(1);
});

test("stretch links preserve selection and notices keep every record",async({page})=>{
 const {problems}=await open(page,PORTS.closed);
 await show(page,"Map");
 await page.getByRole("button",{name:"Next stretch"}).click();
 await page.getByRole("link",{name:"Stretch details"}).click();
 await expect(page).toHaveURL(/#\/stretch\//);
 await expect(page.locator(".evidence section")).toHaveCount(2);
 await expect(page.getByRole("alert")).toContainText("An official notice blocks this trip");
 await page.reload();
 await expect(page.locator(".stretch .fine").first()).toContainText("Stretch 2");
 await page.locator("main a[href='#/notices']").click();
 await expect(page.locator(".rnRecord")).toHaveCount(2);
 await page.goBack();
 await expect(page.locator(".evidence")).toBeVisible();
 await page.goto(at(PORTS.closed)+"#/stretch/missing");
 await expect(page.getByRole("alert")).toContainText("isn’t on your trip");
 expect(problems).toEqual([]);
});

test("sources explain real data and preserve the disclosure, About also works behind the gate",async({page})=>{
 const {context}=await open(page,PORTS.live);
 await expect(times(page)).toHaveCount(2);
 await page.locator(".menu summary").click();
 await page.locator('.menu nav a[href="#/data"]').click();
 await expect(page.locator("article")).toContainText(context.model_id);
 await expect(page.locator(".notice")).toHaveCount(1);
 await page.locator("summary",{hasText:"Licences"}).click();
 await expect(page.locator("article")).toContainText("Copernicus WorldDEM-30");
 await expect(page.locator("article")).toContainText("Mapzen Terrarium via AWS Open Data");
 await page.goto(at(PORTS.public)+"#/plan");
 await page.getByRole("alert").getByText("About WinterWay").click();
 await expect(page.locator("article")).toContainText("any two places in Himachal Pradesh");
 await expect(times(page)).toHaveCount(0);
});

test("no WebGL uses only the supplied geometry and keeps both times and stretch controls",async({page})=>{
 await page.addInitScript(()=>{
   const get=HTMLCanvasElement.prototype.getContext;
   Object.defineProperty(HTMLCanvasElement.prototype,"getContext",{value:function(name:string,...args:unknown[]){
     return name.includes("webgl")?null:Reflect.apply(get,this,[name,...args]);
   }});
 });
 const {context,problems}=await open(page,PORTS.live);
 const paths=page.locator(".outline svg path:not([stroke=transparent])");
 await expect(paths).toHaveCount(context.segments.length);
 expect(await paths.evaluateAll(ps=>ps.map(p=>p.getAttribute("d")!.split("L").length))).toEqual(context.segments.map(s=>s.geometry_coordinates_lon_lat.length));
 await expect(times(page)).toHaveCount(2);
 await show(page,"Map");
 await page.getByRole("button",{name:"Next stretch"}).press("Enter");
 await expect(page.locator(".stretch .fine").first()).toContainText("Stretch 2");
 await expect(page.locator(".notice")).toHaveCount(1);
 expect(problems).toEqual([]);
});

test("a saved stretch requests just its own trip and rejects an obsolete or malformed plan",async({page})=>{
 const {problems}=await open(page,PORTS.live);
 await expect(times(page)).toHaveCount(2);
 await editTrip(page);
 await page.getByLabel("Leave from").selectOption("KUFRI");
 await page.getByLabel("Departure",{exact:true}).fill("10:30");
 await page.getByRole("slider",{name:/Stay in/}).fill("45");
 await expect(page.locator(".metaTrip")).toContainText("45 min");
 await show(page,"Map");
 await page.locator(".more").click();
 await expect(page.locator(".evidence")).toBeVisible();
 const url=page.url();
 expect(url).toContain("from=KUFRI");
 const requests:unknown[]=[];
 page.on("request",r=>{if(r.url().endsWith("/v1/assess"))requests.push(r.postDataJSON())});
 await page.reload();
 await expect(page.locator(".evidence")).toBeVisible();
 expect(requests).toHaveLength(1);
 expect(requests[0]).toMatchObject({origin_waypoint_id:"KUFRI",departure_time_local:"10:30",stay_minutes:45});
 for(const bad of [url.replace("from=KUFRI","from=UNKNOWN"),url.replace("stay=45","stay=999"),url.replace(/date=[^&]+/,"date=2000-01-01")]){
  await page.goto(bad);
  await expect(page.getByRole("alert")).toContainText("trip link is unavailable");
  await page.waitForTimeout(350); // Longer than the assessment debounce.
  await expect(page.locator(".notice")).toHaveCount(0);
 }
 expect(requests).toHaveLength(1);
 expect(problems).toEqual([]);
});

test("the risk analysis answers how high, what was checked, where, when to go and what if late", async ({ page }) => {
  const { problems } = await open(page, PORTS.live);
  const risk = page.getByRole("tabpanel", { name: "Risk analysis" });
  for (const name of ["What we checked", "Where and when", "Best time to go", "If you leave late"])
    await expect(risk.getByRole("heading", { name })).toBeVisible();
  await expect(risk.locator(".factors li")).toHaveCount(4);
  await expect(risk.locator(".factors")).toContainText(/Coldest air\s*-?\d+\.\d °C/);
  await expect(risk.locator(".grid")).toBeVisible();
  await expect(risk.locator(".grid")).not.toContainText("No data");
  await expect(page.locator("main")).not.toContainText(/unverified/i);
  expect(problems).toEqual([]);
});

test("on a wide screen the map takes the right half", async ({ page }, info) => {
  test.skip(info.project.name === "phone");
  await open(page, PORTS.live);
  const [left, map] = [(await page.locator(".leftPlan").boundingBox())!, (await page.locator("#atlas").boundingBox())!];
  expect(Math.abs(left.width - map.width)).toBeLessThanOrEqual(2);
  expect(map.x).toBeGreaterThanOrEqual(left.x + left.width - 1);
});
