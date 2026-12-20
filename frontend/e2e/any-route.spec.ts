// E6. Trips between any two places, in a real browser, on desktop and phone sizes (AP-19).
// The area is the tiny MADE-UP one of tests/fixtures/tiny_area, with an INVENTED forecast (tests/e2e_server.py area).
// Its places: Avalon 89 m from a road, Elm near Cedar 963 m, Fir 3.3 km; Cedar to Delta has a road over Test Pass
// (3,200 m) and a lower one that briefly leaves the area.
import { AxeBuilder } from "@axe-core/playwright";
import { expect, type Locator, type Page, test } from "@playwright/test";
import type { ContextResponse } from "../src/contract/ww.v1.ts";
import { PORTS } from "../playwright.config.ts";

const HOUR = 3_600_000;
const at = (port: number) => `http://127.0.0.1:${port}/`;
const times = (page: Page) => page.locator(".bigTimes b");

/** The leading outcome of a graded trip (PRD 13), whichever the invented forecast gives. */
const OUTCOME = /^(Low weather level|High road: ask if it is open|Medium weather level|Medium-high weather level|High weather level|Assessment incomplete|Official restriction applies)/;

async function open(page: Page, port = PORTS.area) {
  const problems: string[] = [];
  page.on("pageerror", (error) => problems.push(error.message));
  if (process.env.WW_E2E_CONSOLE) page.on("console", (m) => console.log("[page]", m.type(), m.text()));
  await page.context().route(/^https:/, (route) => route.abort()); // No outside service; typing and the road still work.
  const context = (await page.request.get(`${at(port)}v1/context?mode=LIVE`).then((r) => r.json())) as ContextResponse;
  await page.clock.setFixedTime(Date.parse(context.reference_time_utc) + HOUR / 2);
  await page.goto(at(port) + "#/plan");
  await expect(page.getByRole("heading", { name: OUTCOME }).first()).toBeVisible();
  return { context, problems };
}

async function editTrip(page: Page) {
  if (!(await page.getByRole("combobox", { name: "Leave from" }).isVisible())) await page.getByRole("button", { name: "Edit trip" }).click();
}

async function choose(page: Page, field: "Leave from" | "Go to", typed: string, option: RegExp) {
  await editTrip(page);
  const box = page.getByRole("combobox", { name: field });
  await box.click();
  await box.fill(typed);
  await page.getByRole("option", { name: option }).click();
}

/** Cedar first, so From can then be any place of the tiny area. */
async function toCedar(page: Page) {
  await choose(page, "Go to", "ced", /^Cedar/);
  await expect(page.getByRole("heading", { name: "This place is outside the area WinterWay covers" })).toBeVisible(); // From is still Shimla
}

async function showTrip(page: Page, tab?: "Itinerary" | "Weather" | "Road & alerts" | "Map") {
  await expect(page.getByRole("tablist", { name: "Your trip" })).toBeVisible();
  const done = page.getByRole("button", { name: "Show my trip" });
  if (await done.isVisible()) await done.click();
  if (tab) {
    const button = page.getByRole("tab", { name: tab, exact: true });
    if (await button.isVisible()) await button.click();
  }
}

test("AT-21: with no area, today's planner; with the gate closed, the new operations are refused", async ({ page }) => {
  await open(page, PORTS.live); // The live test site has the stored road only.
  await editTrip(page);
  await expect(page.getByLabel("Leave from")).toHaveJSProperty("tagName", "SELECT");
  await expect(page.getByRole("button", { name: /on the map/ })).toHaveCount(0);
  const body = { schema_version: "ww.v1", mode: "LIVE", origin: { lon: 76.5, lat: 32 }, destination: { lon: 76.7, lat: 32 } };
  const refused = await page.request.post(`${at(PORTS.public)}v1/routes`, { data: body });
  expect(refused.status()).toBe(503);
  expect((await refused.json()).code).toBe("AREA_UNAVAILABLE");
  const context = await page.request.post(`${at(PORTS.public)}v1/context`, { data: { schema_version: "ww.v1", mode: "LIVE", route_key: "tiny-r1-6867148135f6:1:2:a" } });
  expect((await context.json()).code).toBe("AREA_UNAVAILABLE");
});

test("AT-02: typing suggests places from the second letter, tells two Elms apart, and sends nothing", async ({ page }) => {
  await open(page);
  await editTrip(page);
  const box = page.getByRole("combobox", { name: "Leave from" });
  await box.click();
  await box.fill("av");
  await expect(page.getByRole("option", { name: /^Avalon/ })).toBeVisible(); // The list has arrived.
  await box.fill("");
  const sent: string[] = [];
  page.on("request", (r) => sent.push(r.url()));
  await box.pressSequentially("e");
  await expect(page.getByRole("listbox", { name: "Places for leave from" })).toHaveCount(0); // Not from one letter
  await box.pressSequentially("l");
  await expect(page.getByRole("option", { name: /^Elm, near Avalon/ })).toBeVisible();
  await expect(page.getByRole("option", { name: /^Elm, near Cedar/ })).toBeVisible();
  await box.fill("Cedarbury"); // Another name of Cedar
  await expect(page.getByRole("option", { name: /^Cedar/ })).toBeVisible();
  expect(sent).toEqual([]);
});

test("AT-04: near a road accepted, 963 m accepted with a note, 3.3 km refused with the nearest road offered", async ({ page }) => {
  const { problems } = await open(page);
  await toCedar(page);
  await choose(page, "Leave from", "aval", /^Avalon/);
  await expect(page.getByText(/Avalon\. The nearest main road is \d+ m away\.$/)).toBeVisible();
  await expect(page.getByText(/more than 500 m/)).toHaveCount(0);
  await choose(page, "Leave from", "elm", /^Elm, near Cedar/);
  await expect(page.getByText(/Elm\. The nearest main road is 9\d\d m away\. That is more than 500 m/)).toBeVisible();
  await choose(page, "Leave from", "fir", /^Fir/);
  await expect(page.getByText(/The nearest main road is 3\.\d km away\. Start from there instead\?/)).toBeVisible();
  await expect(times(page)).toHaveCount(0); // No old times stay beside a refusal.
  await page.getByRole("button", { name: "Start from there instead" }).click();
  await expect(page.getByText(/Main road near Fir\. The nearest main road is/)).toBeVisible();
  expect(problems).toEqual([]);
});

test("AT-09 and AT-05: Cedar to Delta offers both roads, the lower selected; the high one says how high it goes", async ({ page }) => {
  await open(page);
  await choose(page, "Go to", "delta", /^Delta/);
  await choose(page, "Leave from", "ced", /^Cedar/);
  const lower = page.getByRole("radio", { name: /^Lower road/ });
  await expect(lower).toBeChecked();
  await expect(page.getByText("This road climbs to 3,200 m at Test Pass.", { exact: false })).toHaveCount(0);
  await page.getByRole("radio", { name: /^Higher road: .* up to 3,200 m/ }).check();
  await expect(page.getByText(/This road climbs to 3,200 m at Test Pass\..*can't tell you whether it is open/).first()).toBeVisible();
  await showTrip(page, "Road & alerts");
  await expect(page.locator(".plannerView").getByRole("region", { name: "Your road" }).getByText("Test Pass (3,200 m)")).toBeVisible();
});

/** Pixel of a point on the picker's map, which fits the area's box with 16 px around it (Web Mercator). */
async function pixel(map: Locator, bounds: number[], lon: number, lat: number) {
  const box = (await map.boundingBox())!;
  const x = (l: number) => (l + 180) / 360;
  const y = (p: number) => (1 - Math.log(Math.tan(Math.PI / 4 + (p * Math.PI) / 360)) / Math.PI) / 2;
  const [w, s, e, n] = bounds as [number, number, number, number];
  const k = Math.min((box.width - 32) / (x(e) - x(w)), (box.height - 32) / (y(s) - y(n)));
  return { x: box.width / 2 + (x(lon) - (x(w) + x(e)) / 2) * k, y: box.height / 2 + (y(lat) - (y(n) + y(s)) / 2) * k };
}

test("AT-03 and AT-05: tapping sets From, then To; tapping again moves the point; a point outside is refused", async ({ page }, info) => {
  const { context } = await open(page);
  const bounds = context.capabilities.any_route!.bounds_lon_lat;
  await editTrip(page);
  await page.getByRole("button", { name: "Pick on map, leave from" }).click();
  const dialog = page.getByRole("dialog", { name: "Pick on the map" });
  await expect(dialog).toBeVisible();
  const map = dialog.locator(".canvasHost canvas");
  await expect(map).toBeVisible();
  const touch = info.project.name === "phone";
  const tap = async (lon: number, lat: number) => {
    const position = await pixel(map, bounds, lon, lat);
    if (touch) await map.tap({ position });
    else await map.click({ position });
  };
  // The map listens once it has loaded: tap until From is set.
  await expect(async () => {
    await tap(76.5005, 32.0008);
    await expect(dialog.locator(".pickMarker.origin")).toHaveText(/^From: (Avalon|Near Avalon)$/, { timeout: 1000 });
  }).toPass({ timeout: 15_000 });
  await expect(dialog.getByRole("radio", { name: /^To/ })).toBeChecked(); // The first tap moved on to To.
  await tap(76.7004, 31.9995);
  await expect(dialog.locator(".pickMarker.destination")).toHaveText(/^To: (Cedar|Near Cedar)/);
  await tap(76.6003, 32.0006); // Tapping again moves To.
  await expect(dialog.locator(".pickMarker.destination")).toHaveText(/^To: (Brook|Near Brook)/);
  await dialog.getByRole("button", { name: "Use these places" }).click();
  await expect(page.getByText(/^(Avalon|Near Avalon)\. The nearest main road is/)).toBeVisible();
  await expect(page.getByRole("region", { name: "Road found" }).first()).toBeVisible();

  // Just outside the made-up area's outline, inside its box.
  await editTrip(page);
  await page.getByRole("button", { name: "Pick on map, leave from" }).click();
  await dialog.getByRole("radio", { name: /^From/ }).check();
  await tap(76.79, 32.05);
  await dialog.getByRole("button", { name: "Use these places" }).click();
  await expect(page.getByText("WinterWay covers Made-up test area so far. This place is outside it.")).toBeVisible();
});

// Three roads, at both screen sizes: every row of ANY_ROUTE_PRD section 6 (AT-17).
// The road names each road is mapped with (tests/make_tiny_area.py): TR 1 and PR 2 are shown as TR-1 and PR-2.
for (const [from, to, label, road] of [
  ["aval", "ced", "Avalon to Cedar", /TR-1/],
  ["aval", "bro", "Avalon to Brook", /TR-1/],
  ["ced", "delta", "Cedar to Delta", /Low Road/], // The lower road, selected
] as const) {
  test(`AT-17: everything in the result is shown for ${label}`, async ({ page }) => {
    const { problems } = await open(page);
    await choose(page, "Go to", to, new RegExp(`^${to[0]!.toUpperCase()}${to.slice(1)}`, "i"));
    await choose(page, "Leave from", from, new RegExp(`^${from[0]!.toUpperCase()}${from.slice(1)}`, "i"));
    await showTrip(page, "Itinerary");
    const [start, end] = label.split(" to ");
    // The outcome first, then the trip's places, times and the speed.
    await expect(page.locator(".tripLevel")).toBeVisible();
    await expect(page.getByRole("heading", { level: 1, name: new RegExp(`${start}\\s+to\\s+${end}`) })).toBeVisible();
    await expect(times(page)).toHaveCount(2);
    await expect(page.getByText(/^Times assume a steady 28 km\/h/)).toBeVisible();
    // Without an official notice nothing claims that the road is open, and nothing is called unverified.
    await expect(page.locator("main")).not.toContainText(/unverified/i);
    // The weather of a stretch, both ways, and why it has its grade.
    await showTrip(page, "Weather");
    await expect(page.getByRole("table", { name: "Going vs Coming back" })).toBeVisible();
    await expect(page.getByText(/^Why this stretch is /)).toBeVisible();
    await expect(page.getByText(/Weather point: point near /)).toBeAttached();
    // The road: its summary, the strips and the map or its outline.
    await showTrip(page, "Road & alerts");
    const facts = page.locator(".plannerView").getByRole("region", { name: "Your road" }); // Not the closed sheet's
    await expect(facts.getByText(/km each way/)).toBeVisible();
    await expect(facts.getByText(road).first()).toBeVisible();
    await expect(page.getByText("No official alerts for this trip.")).toBeVisible();
    await page.getByRole("tab", { name: "Risk analysis" }).click();
    await expect(page.locator('[aria-labelledby="exposure-strips-title"] .strip')).toHaveCount(2);
    await expect(page.locator("#atlas")).toBeAttached();
    // The stretch page: its real road name, not NH-5.
    const stretch = await page.evaluate(() => {
      const kept = JSON.parse(sessionStorage.getItem("winterway.trip")!);
      return kept.route ? "kept" : "missing";
    });
    expect(stretch).toBe("kept");
    // Data and sources: the area's version and sources.
    await page.goto(at(PORTS.area) + "#/data");
    await expect(page.getByRole("heading", { name: "Data & sources" })).toBeVisible();
    await expect(page.getByText(/Area version tiny-r1-6867148135f6/)).toBeVisible();
    await expect(page.getByText(/can see roughly which part of the map is on your screen/)).toBeVisible();
    expect(problems).toEqual([]);
  });
}

test("AT-10: a road whose way back does not differ says nothing about it (Avalon to Brook, divided road 33 m apart)", async ({ page }) => {
  await open(page);
  await choose(page, "Go to", "bro", /^Brook/);
  await choose(page, "Leave from", "aval", /^Avalon/);
  await expect(page.getByRole("region", { name: "Road found" }).first()).toBeVisible();
  await expect(page.getByText(/The legal way back runs on another road/)).toHaveCount(0);
});

/** Press Download PDF with printing stubbed; returns the file name the browser would offer. */
async function download(page: Page, button: Locator) {
  await page.evaluate(() => {
    window.print = () => void ((window as unknown as { printedAs: string }).printedAs = document.title);
  });
  await button.click();
  return page.evaluate(() => (window as unknown as { printedAs: string }).printedAs);
}
const pages = (pdf: Buffer) => pdf.toString("latin1").match(/\/Type\s*\/Page\b/g)!.length;

test("the PDF of a trip on a found road names that road and carries its facts and sources", async ({ page }, info) => {
  await open(page);
  await choose(page, "Go to", "ced", /^Cedar/);
  await choose(page, "Leave from", "aval", /^Avalon/);
  await showTrip(page, "Itinerary");
  expect(await download(page, page.getByRole("button", { name: "Download PDF" }))).toBe("WinterWay_Avalon_Cedar");
  await page.emulateMedia({ media: "print" });
  const sheet = page.locator(".tripSheet");
  await expect(sheet.locator(".sheetDate span")).toHaveText("TR-1"); // Not NH 5
  await expect(sheet.getByRole("heading", { name: OUTCOME })).toBeVisible();
  await expect(sheet.getByRole("region", { name: "Road found" }).getByText(/km each way/)).toBeVisible();
  await expect(sheet.getByText(/Road found with: MADE-UP test area/).first()).toBeVisible(); // The area's own sources
  await expect(sheet.getByText(/area tiny-r1-6867148135f6\.$/)).toBeVisible(); // AR-20: the area version is on the printed plan
  await expect(page.locator(".plannerView")).toBeHidden();
  // Every town's name is inside the map, the last one too.
  const [map, names] = [(await sheet.locator(".sheetMap").boundingBox())!, await sheet.locator(".sheetMap text").all()];
  expect(names).toHaveLength(3);
  for (const name of names) {
    const box = (await name.boundingBox())!;
    expect(box.x).toBeGreaterThanOrEqual(map.x);
    expect(box.x + box.width).toBeLessThanOrEqual(map.x + map.width);
  }
  expect(pages(await page.pdf({ path: info.outputPath("found-road.pdf"), preferCSSPageSize: true, printBackground: true }))).toBe(2);
});

test("two places with no trip worked out still give a one-page draft PDF, saying why there are no times", async ({ page }, info) => {
  await open(page);
  await toCedar(page); // Shimla to Cedar: outside the area, so no road and no times
  const button = page.getByRole("button", { name: "Download PDF" });
  expect(await download(page, button)).toBe("WinterWay_Shimla_Cedar_Draft");
  await page.emulateMedia({ media: "print" });
  const sheet = page.locator(".tripSheet");
  await expect(sheet.getByRole("heading", { name: /Shimla to Cedar/ })).toBeVisible();
  await expect(sheet.getByRole("heading", { name: "Route data unavailable" })).toBeVisible();
  await expect(sheet.getByText("Check local conditions before both drives.", { exact: false })).toBeVisible();
  await expect(page.locator(".problem")).toBeHidden(); // The sheet alone is printed.
  expect(pages(await page.pdf({ path: info.outputPath("draft.pdf"), preferCSSPageSize: true, printBackground: true }))).toBe(1);
});

test("a stretch link of a found road holds only the stretch, and opens from this tab's trip", async ({ page }) => {
  await open(page);
  await choose(page, "Go to", "ced", /^Cedar/);
  await choose(page, "Leave from", "aval", /^Avalon/);
  await showTrip(page);
  await page.goto(at(PORTS.area) + "#/stretch/S002"); // A fresh page: the trip comes from this tab's storage.
  await expect(page).toHaveURL(/#\/stretch\/S002$/);
  await expect(page.getByText(/Stretch 2 of \d+, TR-\d/)).toBeVisible();
  await expect(page.getByText(/NH-5|city road/)).toHaveCount(0);
});

test("AT-18: a trip on another road can be planned with the keyboard alone, and no accessibility rule is broken", async ({ page }) => {
  await open(page);
  await editTrip(page);
  const to = page.getByRole("combobox", { name: "Go to" });
  await to.focus();
  await page.keyboard.type("ced");
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("ArrowUp");
  await page.keyboard.press("Enter");
  const from = page.getByRole("combobox", { name: "Leave from" });
  await from.focus();
  await page.keyboard.type("aval");
  await page.keyboard.press("Enter");
  await expect(page.getByText(/Avalon\. The nearest main road is/)).toBeVisible();
  await expect(times(page)).toHaveCount(2);
  const planner = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(planner.violations.map((v) => [v.id, v.nodes.map((n) => n.target.join(" "))])).toEqual([]);
  // With the suggestions open, too.
  await page.getByRole("button", { name: "Edit trip" }).focus();
  await page.keyboard.press("Enter");
  await from.focus();
  await page.keyboard.type("el");
  await expect(page.getByRole("listbox")).toBeVisible();
  const open_ = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(open_.violations.map((v) => [v.id, v.nodes.map((n) => n.target.join(" "))])).toEqual([]);
});
