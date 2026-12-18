// The owner's condition for opening the release gate (E2) is proven here in a real
// browser: every journey result shows the exposure notice, prominently.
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
  await page.route("https://**", (route) => route.abort()); // No outside services: the road must show without them.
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
  await expect(page.locator(".stretch .fine")).toContainText("Stretch 1 of 40");
  const map = page.locator(".map");
  await map.scrollIntoViewIfNeeded();
  // This label sits 9 px left of and 5 px above its town.
  const town = page.locator(".town", { hasText: "Narkanda" });
  await expect(async () => {
    const label = (await town.boundingBox())!;
    await page.mouse.click(label.x + label.width + 9, label.y + label.height + 5);
    await expect(page.locator(".stretch .fine")).toContainText("Stretch 40 of 40", { timeout: 500 });
  }).toPass();
});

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
