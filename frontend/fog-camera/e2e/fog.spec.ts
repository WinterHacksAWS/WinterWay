import { AxeBuilder } from "@axe-core/playwright";
import { expect, type Page, test } from "@playwright/test";

const PHOTO = "fog-camera/e2e/cars-in-fog.jpg";
const found = (page: Page) => page.locator("#found");
/** How much two canvases differ, and how much of the mark layer is drawn on. */
const look = (page: Page) => page.evaluate(() => {
  const read = (id: string) => {
    const from = document.getElementById(id) as HTMLCanvasElement, copy = document.createElement("canvas");
    Object.assign(copy, { width: from.width, height: from.height });
    const pen = copy.getContext("2d")!;
    pen.drawImage(from, 0, 0);
    return pen.getImageData(0, 0, copy.width, copy.height).data;
  };
  const a = read("original"), b = read("look"), m = read("marks");
  let change = 0, marked = 0;
  for (let i = 0; i < a.length; i += 4) { change += Math.abs(a[i]! - b[i]!); if (m[i + 3]) marked++; }
  return { change: change / (a.length / 4), marked };
});

test("a real foggy photo is cleared and its cars are marked", async ({ page }) => {
  const outside: string[] = [];
  page.on("request", (r) => { if (!/^(data|blob):|^http:\/\/127\.0\.0\.1:5191\//.test(r.url()) || r.method() !== "GET") outside.push(r.url()); });
  await page.goto("./");
  await page.setInputFiles("#file", PHOTO);
  await expect(found(page)).toContainText("cars", { timeout: 40_000 });
  await expect(page.locator("#fog")).toHaveText("Some");
  const seen = await look(page);
  expect(seen.change).toBeGreaterThan(15);
  expect(seen.marked).toBeGreaterThan(100);
  expect(outside).toEqual([]); // Nothing is uploaded or fetched from elsewhere.
  expect(await page.evaluate(() => crossOriginIsolated)).toBe(true); // Full speed.

  await page.getByRole("button", { name: "Off", exact: true }).click();
  expect((await look(page)).change).toBeLessThan(0.5);
});

test("the live camera runs, keeps detecting and stops", async ({ page }) => {
  await page.goto("./");
  await page.getByRole("button", { name: "Start camera" }).click();
  await expect(found(page)).toContainText("car", { timeout: 30_000 });
  const seen = await look(page);
  expect(seen.change).toBeGreaterThan(15);
  expect(seen.marked).toBeGreaterThan(100);
  expect(await page.evaluate(() => (document.getElementById("original") as HTMLCanvasElement).width)).toBe(640);
  await expect(page.locator("#fps")).toHaveText(/^\d+$/);
  // Wipe the marks: only a new detection puts them back.
  await page.evaluate(() => { const c = document.getElementById("marks") as HTMLCanvasElement; c.getContext("2d")!.clearRect(0, 0, c.width, c.height); });
  await expect.poll(async () => (await look(page)).marked).toBeGreaterThan(100);
  await page.getByRole("button", { name: "Stop camera" }).click();
  await expect(page.getByRole("button", { name: "Start camera" })).toBeFocused();
  expect(await page.evaluate(() => (document.getElementById("video") as HTMLVideoElement).srcObject)).toBeNull();
});

test("a late answer never lands on a newer picture", async ({ page }) => {
  await page.goto("./");
  await page.setInputFiles("#file", PHOTO);
  await expect(found(page)).toHaveText("Looking…");
  const plain = await page.evaluate(() => {
    const c = document.createElement("canvas");
    c.getContext("2d")!.fillRect(0, 0, 300, 150);
    return c.toDataURL("image/png").split(",")[1]!;
  });
  await page.setInputFiles("#file", { name: "black.png", mimeType: "image/png", buffer: Buffer.from(plain, "base64") });
  await expect(found(page)).toContainText("Nothing", { timeout: 40_000 });
  await expect(page.locator("#fog")).toHaveText("Too dark to tell");
  expect((await look(page)).marked).toBe(0);
});

test("without the model the fog is still cleared and the page says what is missing", async ({ page }) => {
  await page.route("**/*.onnx", (route) => route.abort());
  await page.goto("./");
  await page.setInputFiles("#file", PHOTO);
  await expect(page.getByRole("alert")).toContainText("can't be marked", { timeout: 30_000 });
  await expect(found(page)).toHaveText("Not working");
  expect((await look(page)).change).toBeGreaterThan(15);
});

test("a file that isn't a picture is refused, and so is a blocked camera", async ({ page }) => {
  await page.addInitScript(() => { navigator.mediaDevices.getUserMedia = () => Promise.reject(new DOMException("", "NotAllowedError")); });
  await page.goto("./");
  await page.setInputFiles("#file", { name: "x.jpg", mimeType: "image/jpeg", buffer: Buffer.from("no") });
  await expect(page.getByRole("alert")).toContainText("can't be opened");
  await page.getByRole("button", { name: "Start camera" }).click();
  await expect(page.getByRole("alert")).toContainText("The camera is blocked");
});

test("the warning comes first, nothing is called safe, and no accessibility rule is broken", async ({ page }, info) => {
  await page.goto("./");
  await page.setInputFiles("#file", PHOTO);
  await expect(found(page)).toContainText("cars", { timeout: 40_000 });
  const warning = (await page.locator(".caution").boundingBox())!, picture = (await page.locator("#stage").boundingBox())!;
  expect(warning.y + warning.height).toBeLessThanOrEqual(picture.y);
  await expect(page.locator(".caution")).toContainText("does not mean the road is clear");
  await page.getByRole("button", { name: "Tune" }).click();
  await page.getByRole("button", { name: "Compare" }).click();
  expect(await page.locator("body").innerText()).not.toMatch(/\bsafe\b|road clear\b|guarantee/i);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(violations.map((v) => [v.id, v.nodes.map((n) => n.target.join(" "))])).toEqual([]);
  await page.screenshot({ path: info.outputPath("page.png"), fullPage: true });
});

test("every look differs, sliders work, and the choice is still there after a reload", async ({ page }) => {
  await page.goto("./");
  await page.setInputFiles("#file", PHOTO);
  await expect(found(page)).toContainText("cars", { timeout: 40_000 });
  const marked = await found(page).textContent(), seen = new Set<number>();
  for (const name of ["Light fog", "Dense fog", "Bright lines", "Night boost", "Cartoon", "Off"]) {
    const button = page.getByRole("button", { name, exact: true });
    await button.click();
    await expect(button).toHaveAttribute("aria-pressed", "true");
    seen.add((await look(page)).change);
  }
  expect(seen.size).toBe(6);
  await expect(found(page)).toHaveText(marked!); // A look never changes what is recognised.

  await page.getByRole("button", { name: "Tune" }).click();
  await page.getByRole("slider", { name: "Exposure" }).fill("2");
  expect((await look(page)).change).toBeGreaterThan(20);
  await page.getByLabel("Object recognition").selectOption("Fast");
  await page.reload();
  await page.setInputFiles("#file", PHOTO);
  await page.getByRole("button", { name: "Tune" }).click();
  await expect(page.getByRole("slider", { name: "Exposure" })).toHaveValue("2");
  await expect(page.getByLabel("Object recognition")).toHaveValue("nano");
});

test("comparing, hiding the controls and turning marks off", async ({ page }) => {
  await page.goto("./");
  await page.setInputFiles("#file", PHOTO);
  await expect(found(page)).toContainText("cars", { timeout: 40_000 });
  await page.getByRole("button", { name: "Compare" }).click();
  const box = (await page.locator(".picture").boundingBox())!, y = box.y + box.height / 2;
  await page.mouse.move(box.x + box.width / 2, y);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width / 4, y, { steps: 4 });
  await page.mouse.up();
  expect(Math.abs(Number(await page.locator("#split").inputValue()) - 25)).toBeLessThan(3);
  expect(await page.locator("#original").evaluate((c) => c.style.clipPath)).toMatch(/inset\(0px 7[3-7]/);

  await page.mouse.click(box.x + box.width * 0.7, y);
  await expect(page.locator(".tools")).toHaveCSS("opacity", "0");
  await expect(page.locator(".caution")).toBeVisible(); // The warning never goes away.
  await page.mouse.click(box.x + box.width * 0.7, y);
  await expect(page.locator(".tools")).toHaveCSS("opacity", "1");

  await page.getByRole("button", { name: "Mark objects" }).click();
  await expect(found(page)).toHaveText("Turned off");
  expect((await look(page)).marked).toBe(0);
  if (await page.getByRole("button", { name: "Full screen" }).isVisible()) {
    await page.getByRole("button", { name: "Full screen" }).click();
    await expect(page.getByRole("button", { name: "Leave full screen" })).toBeVisible();
    await expect(page.getByRole("link", { name: "Trip planner" })).toBeHidden(); // The picture gets the room.
    await expect(page.locator(".caution")).toBeVisible();
  }
});

test("on a phone held sideways the links make way for the picture, and the warning stays", async ({ page }) => {
  await page.setViewportSize({ width: 812, height: 375 });
  await page.goto("./");
  await expect(page.getByRole("link", { name: "Trip planner" })).toBeVisible();
  await page.setInputFiles("#file", PHOTO);
  await expect(page.locator("#stage")).toBeVisible();
  await expect(page.getByRole("link", { name: "Trip planner" })).toBeHidden();
  await expect(page.locator(".caution")).toBeInViewport({ ratio: 1 });
});

test("if the engine's extra threads never start, it begins again with one", async ({ page }) => {
  await page.context().route("**/ort-wasm*.mjs", (route) => route.fulfill({ contentType: "text/javascript", body: "export default () => new Promise(() => {});" }), { times: 1 });
  await page.goto("./");
  await page.setInputFiles("#file", PHOTO);
  await expect(found(page)).toContainText("cars", { timeout: 50_000 });
  expect(await page.evaluate(() => Object.keys(sessionStorage))).toEqual(["winterway.fog-camera.one-thread"]);
});
