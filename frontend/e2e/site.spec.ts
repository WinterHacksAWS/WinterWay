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
  await page.context().route(/^https:/, (route) => route.abort()); // No outside services: the road must show without them.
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
    () => page.getByRole("slider", { name: /Stay in/ }).fill("45"),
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
  await expect(why.getByRole("row", { name: /Air temperature/ }).getByRole("cell").first()).toHaveText(`${(air.value as number).toFixed(1)} °C`);
  await expect(why.getByRole("row", { name: /Exposure rules applied/ })).toContainText("None exist");
  await expect(why).toContainText("does not mean the road is clear");
});

test("the printed plan carries the notice, its date and its versions", async ({ page }, info) => {
  const { context } = await open(page, PORTS.live);
  await expect(times(page)).toHaveCount(4);
  await page.emulateMedia({ media: "print" });
  await expect(page.getByRole("heading", { name: "Winter exposure not assessed" })).toBeVisible();
  await expect(page.getByText(/^Printed .* India time\.$/)).toBeVisible();
  await expect(page.getByText(context.context_id)).toBeVisible();
  await expect(page.locator(".planner")).toBeHidden();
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
  await page.getByRole("slider", { name: /Stay in/ }).focus();
  const next = answer(page);
  await page.keyboard.press("ArrowRight");
  expect((await next).stay_minutes).toBe(135);
  await page.getByRole("button", { name: "Next stretch" }).focus();
  await page.keyboard.press("Enter");
  await expect(page.locator(".stretch .fine").first()).toContainText("Stretch 2 of 40");
});

test("blocked external tiles leave the full road, attribution and flat map available", async ({page})=>{
 const {problems}=await open(page,PORTS.live);
 await expect(page.locator(".map .town")).toHaveCount(7);
 await expect(page.locator(".maplibregl-ctrl-attrib")).toContainText("Mapzen Terrarium via AWS Open Data");
 await expect(page.getByRole("button",{name:"Switch to 2D"})).toHaveCount(0);
 await page.getByRole("button",{name:"Fit the road"}).click();
 await expect(times(page)).toHaveCount(4);
 expect(problems).toEqual([]);
});

test("illustrated return follows the API, with no reassessment or autoplay under reduced motion", async ({page})=>{
 await page.emulateMedia({reducedMotion:"reduce"});
 let calls=0;
 page.on("request",r=>{if(r.url().endsWith("/v1/assess"))calls++});
 const next=answer(page);
 await open(page,PORTS.live);
 const result=await next;
 const slider=page.getByRole("slider",{name:"Light along your drive"});
 await slider.press("End");
 await expect(slider).toHaveAttribute("aria-valuetext",new RegExp(ist(result.home_arrival_utc)+", Return"));
 await slider.press("Home");
 await slider.press("Shift+ArrowRight");
 await expect(slider).toHaveValue("600000");
 await expect(page.getByRole("button",{name:"Play the drive"})).toHaveCount(0);
 await expect(page.locator(".map .position")).toHaveCount(1);
 expect(calls).toBe(1);
});

test("stretch links preserve selection and notices keep every record",async({page})=>{
 const {problems}=await open(page,PORTS.closed);
 await page.getByRole("button",{name:"Next stretch"}).click();
 await page.getByRole("link",{name:"Stretch details"}).click();
 await expect(page).toHaveURL(/#\/stretch\//);
 await expect(page.locator(".evidence section")).toHaveCount(2);
 await expect(page.locator(".notice")).toHaveCount(1);
 await page.reload();
 await expect(page.locator(".stretch .fine").first()).toContainText("Stretch 2");
 await page.locator("main a[href='#/notices']").click();
 await expect(page.locator(".notices > li")).toHaveCount(2);
 await expect(page.locator(".notice")).toHaveCount(1);
 await page.goBack();
 await expect(page.locator(".evidence")).toBeVisible();
 await page.goto(at(PORTS.closed)+"#/stretch/missing");
 await expect(page.getByRole("alert")).toContainText("isn’t on your trip");
 expect(problems).toEqual([]);
});

test("sources explain real data and preserve the disclosure, About also works behind the gate",async({page})=>{
 const {context}=await open(page,PORTS.live);
 await expect(times(page)).toHaveCount(4);
 await page.locator('nav summary').click();
 await page.locator('nav a[href="#/data"]').click();
 await expect(page.locator("article")).toContainText(context.model_id);
 await expect(page.locator(".notice")).toHaveCount(1);
 await page.locator("summary",{hasText:"Licences"}).click();
 await expect(page.locator("article")).toContainText("Copernicus WorldDEM-30");
 await expect(page.locator("article")).toContainText("Mapzen Terrarium via AWS Open Data");
 await page.goto(at(PORTS.public));
 await page.getByRole("alert").getByText("About WinterWay").click();
 await expect(page.locator("article")).toContainText("Shimla–Narkanda");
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
 await expect(times(page)).toHaveCount(4);
 await page.getByRole("button",{name:"Next stretch"}).press("Enter");
 await expect(page.locator(".stretch .fine").first()).toContainText("Stretch 2");
 await expect(page.locator(".notice")).toHaveCount(1);
 expect(problems).toEqual([]);
});

test("a saved stretch requests just its own trip and rejects an obsolete or malformed plan",async({page})=>{
 const {problems}=await open(page,PORTS.live);
 await expect(times(page)).toHaveCount(4);
 await page.getByLabel("Leave from").selectOption("KUFRI");
 await page.getByLabel("Departure",{exact:true}).fill("10:30");
 await page.getByRole("slider",{name:/Stay in/}).fill("45");
 await expect(page.locator(".schedule")).toContainText("45 min");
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
