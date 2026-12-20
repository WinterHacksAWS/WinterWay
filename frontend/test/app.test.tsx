// The website against a stand-in for the API. The trip is the recorded real one;
// the context around it is made up. The map itself needs a real browser.
import { readFileSync } from "node:fs";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { App } from "../src/App.tsx";
import { PlanFields } from "../src/PlanFields.tsx";
import { time } from "../src/format.ts";
import type { AssessRequest, AssessResponse, ContextResponse, ErrorResponse } from "../src/contract/ww.v1.ts";
import { firstPlan } from "../src/useTrip.ts";

vi.mock("../src/RoadMap.tsx", () => ({ default: ({ selected, access }: { selected: string; access: object }) => <div data-testid="map" data-access={JSON.stringify(access)}>{selected}</div> }));

const trip: AssessResponse = JSON.parse(readFileSync("../docs/evidence/m3-genuine-live-trip.response.json", "utf8"));
const NOTICE = trip.exposure_notice!;
const TOWNS = { SHIMLA: ["Shimla", 0], DHALLI: ["Dhalli", 7293.859], NARKANDA: ["Narkanda", 60639.623] } as const;

const context: ContextResponse = {
  context_id: trip.context_id, schema_version: "ww.v1", engine_version: "test", mode: "LIVE", reference_time_utc: "2026-12-18T08:27:22Z",
  route_version: "r", terrain_version: "t", mapping_version: "m", ruleset_version: "c", evidence_version: "e", snapshot_id: "s",
  provider: "open-meteo", model_id: "gfs_global", data_start_utc: "2026-12-18T08:00:00Z", data_end_utc: "2026-12-20T08:00:00Z",
  local_dates: ["2026-12-18", "2026-12-19", "2026-12-20"], gap_flags: [], route_length_m: trip.outbound.length_m, weather_points: [],
  waypoints: Object.entries(TOWNS).map(([waypoint_id, [name, chainage_m]]) => ({ waypoint_id, name, chainage_m })),
  segments: trip.outbound.traversals.map((t, i) => ({
    segment_id: t.segment_id, section: i < 5 ? "CITY_APPROACH" : "NH5", geometry_coordinates_lon_lat: [[77 + i / 100, 31], [77.01 + i / 100, 31]],
    start_chainage_m: t.start_chainage_m, end_chainage_m: t.end_chainage_m, length_m: t.length_m, waypoint_boundaries: [], terrain_ref: null, weather_point_id: "p",
  })),
  live_pipeline_health: {
    status: "UNAVAILABLE", last_attempt_utc: null, last_attempt_status: null, last_successful_ingestion_utc: null, source_issue_utc: null,
    model_id: null, coverage_start_utc: null, coverage_end_utc: null, snapshot_id: null, updated_at: null, correlation_id: null,
  },
  historical_manifest: null, simulation_preset_id: null, capabilities: { matrix: false, outlook: false },
  exposure_assessment: "EXPOSURE_NOT_ASSESSED", exposure_notice: NOTICE,
};

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });
const refuse = (status: number, code: ErrorResponse["code"], message: string) =>
  json({ code, message, field: null, allowed_values: null, correlation_id: "err-1" } satisfies ErrorResponse, status);

let onContext: () => Response | Promise<Response>;
let onAssess: (request: AssessRequest) => Response | Promise<Response>;
const asked: AssessRequest[] = [];

beforeEach(() => {
  history.replaceState(null, "", "#/plan"); // The trip planner. The home screen is at #/.
  vi.useFakeTimers({ toFake: ["Date"], now: new Date("2026-12-18T09:00:00Z") });
  asked.length = 0;
  onContext = () => json(context);
  onAssess = () => json(trip);
  vi.stubGlobal("fetch", async (url: string, init?: RequestInit) => {
    if (url.startsWith("/v1/context")) return onContext();
    if (url.startsWith("/v1/alerts")) return json({ schema_version: "ww.v1", state: "CHECKED", checked_utc: "2026-12-18T09:00:00Z", source: "TEST", alerts: [] });
    const request = JSON.parse(init!.body as string) as AssessRequest;
    asked.push(request);
    return onAssess(request);
  });
});
afterEach(() => { cleanup(); sessionStorage.clear(); vi.unstubAllGlobals(); vi.useRealTimers(); vi.restoreAllMocks(); });

const shown = async () => { render(<App />); await screen.findByText("Winter exposure not assessed"); };

// --- The owner's condition for opening the release gate (E2) ---------------------

test("every result comes after a heading and the full exposure notice", async () => {
  await shown();
  const heading = screen.getByRole("heading", { name: "Winter exposure not assessed" });
  expect(screen.getAllByText(NOTICE)).toHaveLength(1);
  const times = screen.getByRole("heading", { name: "When you reach each town" });
  expect(heading.compareDocumentPosition(times) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
});

test("Download PDF adds the printed sheet, with the notice and every town, named after the trip", async () => {
  await shown();
  expect(document.querySelector(".tripSheet")).toBeNull(); // Never on screen beside the plan.
  const print = vi.fn(), title = document.title;
  vi.stubGlobal("print", print);
  fireEvent.click(screen.getByRole("button", { name: "Download PDF" }));
  expect(print).toHaveBeenCalledOnce();
  expect(document.title).toBe("WinterWay_Shimla_Narkanda");
  const sheet = document.querySelector<HTMLElement>(".tripSheet")!;
  within(sheet).getByRole("heading", { name: "Winter exposure not assessed" });
  within(sheet).getByText(NOTICE);
  const rows = within(within(sheet).getByRole("table", { name: "Town timetable" })).getAllByRole("row").slice(1);
  expect(rows.map((r) => r.querySelector("th")!.textContent)).toEqual(["Shimla", "Dhalli", "Narkanda"]);
  within(sheet).getByRole("heading", { name: "Route map" });
  window.dispatchEvent(new Event("afterprint"));
  expect(document.title).toBe(title);
});

test.each([
  ["the notice is missing", { exposure_notice: null }],
  ["the notice is blank", { exposure_notice: " " }],
  ["an answer called assessed has no distances or checks", { exposure_assessment: "ASSESSED", exposure_notice: null }],
] as const)("no result is shown when %s", async (_, change) => {
  vi.spyOn(console, "error").mockImplementation(() => {});
  onAssess = () => json({ ...trip, ...change });
  render(<App />);
  await screen.findByText(/isn't shown/);
  expect(screen.queryByText(/Back in Shimla/)).toBeNull();
  expect(screen.queryByTestId("map")).toBeNull();
});

test("exposure is only ever 'not assessed', and withheld values never become numbers", async () => {
  await shown();
  const row = screen.getByText("Weather level", { selector: "dt" }).nextElementSibling;
  expect(row?.textContent).toBe("Not assessed");
  const page = document.body.textContent!;
  expect(page).not.toMatch(/\b(low|moderate|elevated|high)\b|safe to|margin|null|NaN|undefined/i);
});

// --- Times and access --------------------------------------------------------------

test("times are the API's own, in India time", async () => {
  await shown();
  const row = (town: string) => [...within(document.querySelector<HTMLElement>(".itinerary")!).getByRole("rowheader", { name: town }).parentElement!.querySelectorAll("button")].map((b) => b.textContent!.replace(/\s/g, " "));
  // The recorded trip: 10:00, 12:09:56, 14:09:56 and 16:19:53 UTC.
  expect([row("Shimla"), row("Narkanda")]).toEqual([["3:30 pm", "9:49 pm"], ["5:39 pm", "7:39 pm"]]);
  expect(document.querySelector(".bigTimes")!.textContent!.replace(/\s/g, " ")).toContain("Back 9:49 pm");
});

test("a time can't break from its am or pm", () => {
  expect(time("2026-12-18T04:31:00Z")).toBe("10:01\u00a0am");
});

test("a trip without a road notice says so, and never that the road is open", async () => {
  await shown();
  expect(await screen.findByText("No official alerts for this trip.")).toBeTruthy();
  expect(screen.getByText(/to ask whether the road is open/)).toBeTruthy();
  expect(document.body.textContent).not.toMatch(/unverified|(this|your) road is open/i);
  expect(screen.queryByText("An official notice blocks this trip")).toBeNull();
});

test("an official closure is shown with its source", async () => {
  const id = trip.outbound.traversals[9]!.segment_id;
  const closed = structuredClone(trip);
  Object.assign(closed, { status: "NOT_ADVISABLE_OFFICIAL", access_summary: "CLOSED", blocking_record_ids: ["n1"] });
  closed.outbound.traversals[9]!.accessibility = "CLOSED";
  closed.critical_segment = { segment_id: id, leg: "OUTBOUND", issue: "OFFICIAL_BLOCK", passage_utc: closed.outbound.traversals[9]!.passage_utc };
  closed.official_records = [{
    record_id: "n1", kind: "CLOSED", text: "TEST closure.", authority: "TEST authority", reference: "T-1", segment_ids: [id],
    published_utc: "2026-12-18T01:00:00Z", confirmed_utc: "2026-12-18T01:00:00Z", ingested_utc: "2026-12-18T01:00:00Z", start_utc: "2026-12-18T01:00:00Z", end_utc: null,
    provenance: "SIMULATED", stale: false, directions: ["INCREASING_CHAINAGE"], directions_stated: true, vehicle_applicability: [], vehicle_effect: "NOT_APPLICABLE",
    superseded_by: [], spatial_match: "UNCERTAIN", verification: "UNVERIFIED", quality: "INSUFFICIENT", time_interpretation: "TEST",
  }];
  onAssess = () => json(closed);
  await shown();
  const alert = screen.getByRole("alert");
  expect(within(alert).getByText(/TEST closure/).textContent).toContain("TEST authority, T-1");
  expect((await screen.findByTestId("map")).textContent).toBe(id); // The closed stretch is the one picked out.
  const listed = screen.getByRole("heading", { level: 3, name: /^Road closed/, hidden: true }).closest("li")!.textContent!;
  for (const part of ["simulated, not a real notice", "Blocks it", "no end given", "Towards Narkanda", "the source is not verified; the exact place is uncertain"]) expect(listed).toContain(part);
});

test.each([["STALE", "It is out of date."], ["INSUFFICIENT", "Its age can't be confirmed."]] as const)("a %s forecast is called that", async (freshness, words) => {
  const old = structuredClone(trip);
  old.return.traversals[3]!.freshness = freshness; // One stretch is enough.
  onAssess = () => json(old);
  await shown();
  expect(document.querySelector(".railFoot")!.textContent).toContain(words);
  cleanup();
  onAssess = () => json(trip);
  await shown();
  expect(document.querySelector(".railFoot")!.textContent).not.toMatch(/out of date|age/);
});

test.each([
  ["OK", "2026-12-18T08:27:22Z", "The last completed forecast update succeeded: Fri, 18 Dec, 1:57 pm."],
  ["OK", null, "The last completed forecast update succeeded."],
  ["DEGRADED", "2026-12-18T08:27:22Z", "The last forecast update failed. This is the earlier forecast. Last successful update: Fri, 18 Dec, 1:57 pm."],
  ["DEGRADED", null, "The last forecast update failed. This is the earlier forecast."],
  ["STALE", "2026-12-18T08:27:22Z", "The forecast has not been updated in time. Last successful update: Fri, 18 Dec, 1:57 pm."],
  ["STALE", null, "The forecast has not been updated in time."],
  ["UNAVAILABLE", null, "The forecast update status is not available."],
] as const)("update status %s with last success %s is said in one sentence", async (status, at, sentence) => {
  const { Sources } = await import("../src/Reading.tsx");
  render(<Sources context={{ ...context, live_pipeline_health: { ...context.live_pipeline_health, status, last_successful_ingestion_utc: at } }} trip={trip} />);
  const said = screen.getByRole("heading", { name: "Forecast updates" }).nextElementSibling!.textContent!.replace(/\s/g, " ");
  expect(said).toBe(sentence);
});

test("a failed update says when it failed, and when the last good one was", async () => {
  const { Sources } = await import("../src/Reading.tsx");
  render(<Sources trip={trip} context={{ ...context, live_pipeline_health: {
    ...context.live_pipeline_health, status: "DEGRADED", last_attempt_status: "FAILED",
    last_attempt_utc: "2026-12-18T09:00:00Z", last_successful_ingestion_utc: "2026-12-18T08:27:22Z",
  } }} />);
  const said = screen.getByText(/failed\. This is the earlier forecast/).textContent!.replace(/\s/g, " ");
  expect(said).toBe("The update at Fri, 18 Dec, 2:30 pm failed. This is the earlier forecast. Last successful update: Fri, 18 Dec, 1:57 pm.");
});

test("the comparison warns that no rain or snow is not a clear road", async () => {
  await shown();
  expect(compared().parentElement!.textContent).toContain("Zero rain or snowfall does not mean the road is clear.");
});

test("the form reads the clock once, so a day can't run out halfway through drawing it", () => {
  const plan = firstPlan(context);
  vi.spyOn(Date, "now").mockReturnValueOnce(Date.parse("2026-12-18T09:00:00Z")).mockReturnValue(Date.parse("2026-12-25T09:00:00Z"));
  render(<PlanFields context={context} plan={plan} update={() => {}} />);
  expect(within(screen.getByLabelText("Day")).getAllByRole("option")).toHaveLength(3);
});

test("missing model values are never shown as zero, and a missing trace is admitted", async () => {
  const gaps = structuredClone(trip);
  const trace = gaps.traces.find((t) => t.trace_id === gaps.outbound.traversals[0]!.trace_id)!;
  trace.inputs = trace.inputs.filter((i) => i.name !== "snowfall").map((i) => ({ ...i, value: i.name === "precipitation" ? null : i.value }));
  onAssess = () => json(gaps);
  await shown();
  const cell = (label: string) => screen.getByRole("rowheader", { name: label, hidden: true }).nextElementSibling!.textContent;
  expect([cell("Snowfall in that hour"), cell("Precipitation in that hour")]).toEqual(["Not available", "Not available"]);
  cleanup();
  const logged = vi.spyOn(console, "error").mockImplementation(() => {});
  onAssess = () => json({ ...gaps, traces: [] });
  await shown();
  expect(logged).toHaveBeenCalledWith(expect.stringContaining("no decision trace for r1.s001"));
  expect(screen.getByText("Decision details unavailable.")).toBeTruthy();
});

const compared = () => screen.getByRole("table", { name: "Going vs Coming back" });
const inCompare = (label: string) => {
  const row = within(compared()).getByRole("rowheader", { name: label }).parentElement!;
  const after = row.nextElementSibling;
  return [...[...row.querySelectorAll("td")].map((c) => c.textContent!.replace(/\s/g, " ")), after?.className === "difference" ? after.textContent : null];
};
/** The recorded trip with chosen values on the first stretch, going and coming back. */
function firstStretch(going: Record<string, number | null>, coming: Record<string, number | null>) {
  const made = structuredClone(trip);
  const id = made.outbound.traversals[0]!.segment_id;
  made.critical_segment = null;
  for (const [leg, values] of [[made.outbound, going], [made.return, coming]] as const) {
    const trace = made.traces.find((t) => t.trace_id === leg.traversals.find((x) => x.segment_id === id)!.trace_id)!;
    trace.inputs = trace.inputs.map((i) => (i.name in values ? { ...i, value: values[i.name]! } : i));
    Object.assign(trace.solar_terrain, { light: "DAYLIGHT", shade_fraction: 0.25 });
  }
  return made;
}

test("the stretch compares both passages in sight, with the difference where both values exist", async () => {
  onAssess = () => json(firstStretch(
    { temperature_2m: 8.54, dew_point_2m: -8.3, precipitation: 0, snowfall: null },
    { temperature_2m: 6.44, dew_point_2m: -8.3, precipitation: 0.3, snowfall: 0 },
  ));
  await shown();
  expect(compared().closest("details")).toBeNull();
  expect(inCompare("Air temperature")).toEqual(["8.5 °C", "6.4 °C", "2.1 °C lower coming back"]);
  expect(inCompare("Dew point")).toEqual(["-8.3 °C", "-8.3 °C", "No difference"]);
  expect(inCompare("Precipitation in that hour")[2]).toBe("0.3 mm higher coming back");
  expect(inCompare("Precipitation in that hour")[0]).toMatch(/^0\.0 mm\d+:\d\d [ap]m to \d+:\d\d [ap]m$/);
  expect(inCompare("Snowfall in that hour")).toEqual(["Not available", expect.stringMatching(/^0\.0 cm.* to /), null]);
  expect(inCompare("Sun and shade")).toEqual(["Daylight, 25% shaded", "Daylight, 25% shaded", "No difference"]);
  expect(inCompare("Estimated passage")[2]).toMatch(/later coming back$/);
  expect(compared().parentElement!.textContent).not.toMatch(/are the same|better|worse|safe|because/i);
});

test("when nothing differs, the comparison says so", async () => {
  const values = { temperature_2m: 2, dew_point_2m: -1, precipitation: 0, snowfall: 0 };
  onAssess = () => json(firstStretch(values, values));
  await shown();
  expect(screen.getByText("The weather and sunlight values are the same both ways.")).toBeTruthy();
});

test.each([
  ["no weather and no shade", null, []],
  ["only sun and shade", 0.25, ["Same both ways: sun and shade. Nothing else could be compared."]],
] as const)("missing weather is never called a match: %s", async (_, share, same) => {
  const none = { temperature_2m: null, dew_point_2m: null, precipitation: null, snowfall: null };
  const made = firstStretch(none, none);
  for (const trace of made.traces) if (trace.segment_id === "r1.s001") trace.solar_terrain.shade_fraction = share;
  onAssess = () => json(made);
  await shown();
  const said = [...compared().parentElement!.querySelectorAll(":scope > p:not(.fine)")].map((p) => p.textContent);
  expect(said).toEqual([...same, "The weather values could not be compared."]);
});

test("values that match are named when others are missing, and one point of shade is singular", async () => {
  const made = firstStretch(
    { temperature_2m: 2, dew_point_2m: null, precipitation: 0, snowfall: 0 },
    { temperature_2m: 2, dew_point_2m: -1, precipitation: 0, snowfall: 0 },
  );
  onAssess = () => json(made);
  await shown();
  expect(screen.getByText("Same both ways: air temperature, precipitation, snowfall, sun and shade. Nothing else could be compared.")).toBeTruthy();
  cleanup();
  made.traces.find((t) => t.segment_id === "r1.s001" && t.leg === "RETURN")!.solar_terrain.shade_fraction = 0.26;
  onAssess = () => json(made);
  await shown();
  expect(inCompare("Sun and shade")[2]).toBe("1 point of shade higher coming back");
});

test("a passage on the next day in India carries its date", async () => {
  const late = structuredClone(trip);
  late.return.traversals.find((t) => t.segment_id === "r1.s001")!.passage_utc = "2026-12-18T19:00:00Z"; // 12.30 am on the 19th.
  late.critical_segment = null;
  onAssess = () => json(late);
  await shown();
  const [going, coming] = inCompare("Estimated passage");
  expect([going, coming]).toEqual([expect.not.stringContaining("Dec"), "12:30 am, Sat, 19 Dec"]);
  // The stretch panel: going out, then coming back. The bars between them carry no words.
  const panel = [...document.querySelectorAll(".stretch .passes dd:not(.track)")].map((d) => d.textContent!.replace(/\s/g, " "));
  expect(panel[0]).not.toContain("Dec");
  expect(panel[1]).toBe("12:30 am, Sat, 19 Dec");
});

test("every stretch can be reached with the buttons", async () => {
  await shown();
  expect(screen.getByText(/Stretch 1 of 40, city road/)).toBeTruthy();
  const next = screen.getByRole("button", { name: "Next stretch" });
  for (let i = 1; i < 40; i++) fireEvent.click(next);
  expect(screen.getByText(/Stretch 40 of 40, NH-5/)).toBeTruthy();
  expect(screen.getByRole("button", { name: "Next stretch" }).getAttribute("aria-disabled")).toBe("true");
});

test("at either end of the road the unavailable button keeps the focus and does nothing", async () => {
  await shown();
  for (const [name, stretch, presses] of [["Previous stretch", 1, 0], ["Next stretch", 40, 39]] as const) {
    const button = screen.getByRole("button", { name }) as HTMLButtonElement;
    button.focus();
    for (let i = 0; i < presses; i++) fireEvent.click(button);
    fireEvent.click(button); // One press too many.
    expect(screen.getByText(new RegExp(`Stretch ${stretch} of 40`))).toBeTruthy();
    expect(button.getAttribute("aria-disabled")).toBe("true");
    expect(button.disabled).toBe(false); // A browser takes the focus away from a disabled button.
    expect(document.activeElement).toBe(button);
  }
});

test("the two strips share one axis from Shimla, going above and coming back below", async () => {
  const noticed = structuredClone(trip); // The access strips appear once a notice covers some of the road.
  noticed.return.traversals[0]!.accessibility = "RESTRICTED";
  onAssess = () => json(noticed);
  await shown();
  const [going, coming] = [...document.querySelectorAll(".leg")] as HTMLElement[];
  expect([going!.firstElementChild!.textContent, coming!.firstElementChild!.textContent]).toEqual(["Going \u2192", "\u2190 Coming back"]);
  const places = (leg: HTMLElement) => [...leg.querySelectorAll<HTMLElement>("button")]
    .map((b) => `${b.dataset.segment} ${parseFloat(b.style.left).toFixed(6)} ${parseFloat(b.style.width).toFixed(6)}`).sort();
  expect(places(coming!)).toEqual(places(going!));
  for (const t of trip.outbound.traversals) {
    const bar = going!.querySelector<HTMLElement>(`[data-segment="${t.segment_id}"]`)!;
    expect(parseFloat(bar.style.width)).toBeCloseTo((t.length_m / trip.outbound.length_m) * 100, 4);
    expect(parseFloat(bar.style.left)).toBeCloseTo((t.start_chainage_m / trip.outbound.length_m) * 100, 4);
  }
  expect(screen.getByText("Distance along the road from Shimla, left to right.")).toBeTruthy();
  fireEvent.click(coming!.querySelectorAll("button")[0]!);
  const marked = [...document.querySelectorAll<HTMLElement>(".strip [data-selected]")].map((b) => b.dataset.segment);
  expect(marked).toEqual([trip.return.traversals[0]!.segment_id, trip.return.traversals[0]!.segment_id]);
});

test.each([
  [["RETURN"], "Part of the way back is outside the weather forecast."],
  [["OUTBOUND", "RETURN"], "Part of the way there and of the way back is outside the weather forecast."],
] as const)("passages outside the forecast are said beside the times: %s", async (legs, words) => {
  const beyond = structuredClone(trip);
  beyond.missing = legs.map((leg) => ({ segment_id: trip.outbound.traversals[0]!.segment_id, leg, reasons: ["OUTSIDE_DATA_COVERAGE"] }));
  onAssess = () => json(beyond);
  await shown();
  expect(screen.getByText(words).closest("section")!.querySelector(".itinerary")).toBeTruthy();
});

test("nothing is said about coverage when every passage is inside the forecast", async () => {
  await shown();
  expect(document.body.textContent).not.toContain("outside the weather forecast");
});

test("a day that is wholly past is not offered", async () => {
  vi.setSystemTime(new Date("2026-12-18T18:30:00Z")); // Midnight in India: the 19th begins.
  await shown();
  expect(within(screen.getByLabelText("Day")).getAllByRole("option").map((o) => (o as HTMLOptionElement).value)).toEqual(["2026-12-19", "2026-12-20"]);
});

test("a page left open past midnight never shows another day than the trip's", async () => {
  await shown(); // The trip is for the 19th.
  vi.setSystemTime(new Date("2026-12-19T18:40:00Z")); // Now the 20th in India.
  fireEvent.change(screen.getByRole("slider", { name: /Stay in/ }), { target: { value: "45" } });
  const day = screen.getByLabelText("Day") as HTMLSelectElement;
  expect(day.value).toBe("2026-12-19");
  expect(day.selectedOptions[0]!.textContent).toBe("Sat, 19 Dec (no departures left)");
  await waitFor(() => expect(asked.at(-1)).toMatchObject({ travel_date_local: "2026-12-19", stay_minutes: 45 }));
});

test("when every forecast day is past, the page says so and asks for no trip", async () => {
  vi.setSystemTime(new Date("2026-12-25T09:00:00Z"));
  render(<App />);
  await screen.findByText("The stored forecast has no day left to plan. Try again later.");
  await new Promise((done) => setTimeout(done, 300));
  expect(asked).toHaveLength(0);
  expect(screen.queryByLabelText("Day")).toBeNull();
});

// --- Warnings ----------------------------------------------------------------------

test("warnings are listed by leg in plain words, without repeating the notice or the access line", async () => {
  const codes = ["OFFICIAL_BLOCK", "HIGH_EXPOSURE", "DATA_MISSING", "RESTRICTION_UNRESOLVED", "ELEVATED_EXPOSURE", "MODERATE_EXPOSURE", "RESTRICTION_APPLIES", "ACCESS_UNVERIFIED", "EXPOSURE_NOT_ASSESSED"] as const;
  const warned = structuredClone(trip);
  warned.warnings = [...codes.map((code) => ({ code, leg: "OUTBOUND" as const, distance_m: 1500 })), { code: "RESTRICTION_APPLIES", leg: "RETURN", distance_m: 2500 }];
  onAssess = () => json(warned);
  await shown();
  const box = screen.getByRole("heading", { name: "Assessment incomplete" }).closest("section")!;
  const legs = [...box.querySelectorAll("div")].map((leg) => [leg.querySelector("p")!.textContent, leg.querySelectorAll("li").length]);
  expect(legs).toEqual([["Going", 4], ["Coming back", 1]]);
  expect(box.textContent).toContain("A restriction could not be resolved for your vehicle.");
  expect(box.textContent).not.toMatch(/[A-Z]{3,}_|not assessed|unverified|safe/);
  expect(box.textContent).not.toMatch(/exposure|\b(high|elevated|moderate)\b/i); // Not assessed, so never graded.
});

test.each([
  ["missing data", { missing: [{ segment_id: "r1.s001", leg: "RETURN", reasons: ["MISSING_HOUR:temperature_2m"] }] }, "Assessment incomplete"],
  ["a restriction alone", { warnings: [{ code: "RESTRICTION_APPLIES", leg: "OUTBOUND", distance_m: 900 }] }, "Warnings on this trip"],
] as const)("the headline for %s", async (_, change, heading) => {
  onAssess = () => json({ ...trip, ...change });
  await shown();
  expect(screen.getByRole("heading", { name: heading })).toBeTruthy();
});

test("an ordinary trip has no warning box", async () => {
  await shown();
  expect(document.querySelector(".warnings")).toBeNull();
});

test("the map colours one direction at a time, the one picked", async () => {
  const oneWay = structuredClone(trip);
  const id = oneWay.return.traversals[0]!.segment_id;
  oneWay.return.traversals[0]!.accessibility = "CLOSED";
  onAssess = () => json(oneWay);
  await shown();
  const onMap = async () => JSON.parse((await screen.findByTestId("map")).dataset.access!)[id];
  expect(await onMap()).toBe("UNKNOWN");
  const back = screen.getByRole("button", { name: "Coming back" });
  fireEvent.click(back);
  expect(await onMap()).toBe("CLOSED");
  expect(back.getAttribute("aria-pressed")).toBe("true");
  fireEvent.click(screen.getByRole("button", { name: "Going" }));
  expect(await onMap()).toBe("UNKNOWN");
});

test("the stretch says what the API recorded as missing, not checked, changed and shared", async () => {
  const made = structuredClone(trip);
  const id = made.outbound.traversals[0]!.segment_id;
  made.critical_segment = null;
  const trace = made.traces.find((t) => t.trace_id === made.outbound.traversals[0]!.trace_id)!;
  Object.assign(trace, { omitted_rules: ["snow-rule"], missing: ["MISSING_HOUR:temperature_2m"] });
  made.segment_pairs.find((p) => p.segment_id === id)!.access_changed = true;
  made.missing = [{ segment_id: id, leg: "OUTBOUND", reasons: ["WEATHER_NOT_FRESH"] }];
  const cell = trace.source_point.grid_lon_lat as [number, number];
  onContext = () => json({ ...context, weather_points: [{ weather_point_id: "DHALLI", requested_lon_lat: cell, returned_lon_lat: cell, returned_elevation_m: null, available: true }] });
  onAssess = () => json(made);
  await shown();
  const why = document.querySelector(".why")!.textContent!;
  for (const words of ["snow-rule", "air temperature: the forecast hour is missing", "It shares a forecast grid cell with Dhalli. Values can still differ with the height of each point."]) expect(why).toContain(words);
  expect(why).not.toMatch(/same weather/);
  expect(screen.getByText("Official access differs between going and coming back here.")).toBeTruthy();
  expect(screen.getByText("Missing on 1 stretch: the weather forecast is out of date.")).toBeTruthy();
});

test("too many requests says so, and nothing is retried by itself", async () => {
  let calls = 0;
  onAssess = () => { calls++; return new Response(JSON.stringify({ message: "Too Many Requests" }), { status: 429 }); };
  render(<App />);
  await screen.findByRole("heading", { name: "Too many requests" });
  expect(screen.getByRole("alert").textContent).toContain("Wait a minute, then press Try again.");
  await new Promise((done) => setTimeout(done, 500));
  expect(calls).toBe(1);
  onAssess = () => json(trip);
  fireEvent.click(screen.getByRole("button", { name: "Try again" }));
  await screen.findByText("Winter exposure not assessed");
});

test("after the data changes, old results go and the page says the trip was checked again", async () => {
  await shown();
  let answer!: (r: Response) => void;
  onContext = () => json({ ...context, context_id: "ctx_new" });
  onAssess = (r) => r.context_id === "ctx_new" ? new Promise((done) => { answer = done; }) : refuse(409, "CONTEXT_CHANGED", "Reload the context and assess again.");
  fireEvent.change(screen.getByRole("slider", { name: /Stay in/ }), { target: { value: "30" } });
  await waitFor(() => expect(asked.at(-1)!.context_id).toBe("ctx_new"));
  expect(screen.queryByText("Back in Shimla")).toBeNull();
  answer(json(trip));
  const message = await screen.findByText(/WinterWay's data changed while this page was open/);
  const notice = screen.getByRole("heading", { name: "Winter exposure not assessed" }).closest("section")!;
  expect(notice.compareDocumentPosition(message) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy(); // Never above the notice (E2).
  onAssess = () => json(trip);
  fireEvent.change(screen.getByRole("slider", { name: /Stay in/ }), { target: { value: "45" } });
  await waitFor(() => expect(screen.queryByText(/data changed/)).toBeNull());
});

// --- Planning ---------------------------------------------------------------------

test("only the offered days can be picked, and the request says what was chosen", async () => {
  await shown();
  expect(within(screen.getByLabelText("Day")).getAllByRole("option")).toHaveLength(3);
  expect(asked[0]).toMatchObject({ travel_date_local: "2026-12-19", departure_time_local: "09:00", stay_minutes: 120, context_id: context.context_id });
  fireEvent.change(screen.getByLabelText("Go to"), { target: { value: "SHIMLA" } });
  fireEvent.change(screen.getByRole("slider", { name: /Stay in/ }), { target: { value: "45" } });
  await waitFor(() => expect(asked).toHaveLength(2));
  expect(asked[1]).toMatchObject({ origin_waypoint_id: "NARKANDA", destination_waypoint_id: "SHIMLA", stay_minutes: 45 });
});

test("the planner shows each day's departure hours, and says when a time is outside them", async () => {
  await shown(); // 2.30 pm on the 18th in India. The forecast runs from 1.30 pm that day to 1.30 pm on the 20th.
  const days = () => within(screen.getByLabelText("Day")).getAllByRole("option").map((o) => o.textContent);
  const hours = () => document.getElementById("hours")!.textContent!.replace(/\s/g, " ");
  expect(days()).toEqual(["Fri, 18 Dec", "Sat, 19 Dec", "Sun, 20 Dec"]);
  expect(hours()).toBe("Departures 12:00 am to 11:59 pm.");
  fireEvent.change(screen.getByLabelText("Day"), { target: { value: "2026-12-18" } });
  expect(hours()).toBe("Departures 2:30 pm to 11:59 pm. Your time is outside this.");
  expect(screen.getByLabelText("Departure").getAttribute("aria-invalid")).toBe("true");
  fireEvent.change(screen.getByLabelText("Day"), { target: { value: "2026-12-20" } });
  expect(hours()).toBe("Departures 12:00 am to 1:30 pm.");
});

test("a day with a missing forecast hour is marked", async () => {
  onContext = () => json({ ...context, gap_flags: ["GAP:SHIMLA:2026-12-19T06:00:00Z"] });
  await shown();
  expect(within(screen.getByLabelText("Day")).getByRole("option", { name: "Sat, 19 Dec" })).toBeTruthy();
  expect(document.getElementById("hours")!.textContent).toContain("some hours missing");
});

test("near the end of the forecast the first plan is the next half hour", () => {
  expect(firstPlan(context, Date.parse("2026-12-20T04:10:00Z"))).toMatchObject({ date: "2026-12-20", time: "10:00" });
});

// --- States -----------------------------------------------------------------------

test("a late answer to an older plan is dropped", async () => {
  await shown();
  let answerOld!: (r: Response) => void;
  const withStay = (stay_minutes: number) => ({ ...trip, stay_minutes });
  onAssess = (r) => r.stay_minutes === 60 ? new Promise((done) => { answerOld = done; }) : json(withStay(r.stay_minutes));
  const stay = screen.getByRole("slider", { name: /Stay in/ });
  fireEvent.change(stay, { target: { value: "60" } });
  await waitFor(() => expect(asked).toHaveLength(2));
  fireEvent.change(stay, { target: { value: "90" } });
  await screen.findByText(/with 1 h 30 min in Narkanda/);
  answerOld(json(withStay(60)));
  await new Promise((done) => setTimeout(done, 50));
  expect(screen.getByText(/with 1 h 30 min in Narkanda/)).toBeTruthy();
});

test("a refused plan removes the old times and keeps the planner", async () => {
  await shown();
  onAssess = () => refuse(400, "VALIDATION_ERROR", "This departure is already in the past.");
  fireEvent.change(screen.getByLabelText("Departure"), { target: { value: "01:00" } });
  expect((await screen.findByRole("alert")).textContent).toContain("This departure is already in the past.");
  expect(screen.queryByText("Back in Shimla")).toBeNull();
  expect(screen.getByLabelText("Departure")).toBeTruthy();
});

test("new data is fetched once when the context has changed, keeping the plan", async () => {
  await shown();
  onContext = () => json({ ...context, context_id: "ctx_new" });
  onAssess = (r) => r.context_id === "ctx_new" ? json(trip) : refuse(409, "CONTEXT_CHANGED", "Reload the context and assess again.");
  fireEvent.change(screen.getByRole("slider", { name: /Stay in/ }), { target: { value: "30" } });
  await waitFor(() => expect(asked.at(-1)).toMatchObject({ context_id: "ctx_new", stay_minutes: 30 }));
  await screen.findByText("Winter exposure not assessed");

  onAssess = () => refuse(409, "CONTEXT_CHANGED", "Reload the context and assess again.");
  const before = asked.length;
  fireEvent.change(screen.getByRole("slider", { name: /Stay in/ }), { target: { value: "15" } });
  await screen.findByText("The data has just been updated");
  expect(asked.length - before).toBe(2); // No endless loop.
});

// --- One website with the fog camera -------------------------------------------

test("the trip survives a visit to another page, until its departure has passed", async () => {
  await shown();
  fireEvent.change(screen.getByLabelText("Go to"), { target: { value: "DHALLI" } });
  fireEvent.change(screen.getByRole("slider", { name: /Stay in/ }), { target: { value: "45" } });
  cleanup();
  await shown();
  await waitFor(() => expect(asked.at(-1)).toMatchObject({ destination_waypoint_id: "DHALLI", stay_minutes: 45 }));
  cleanup();
  vi.setSystemTime(new Date("2026-12-19T04:00:00Z")); // 9:30 am in India. The trip left at 9.
  await shown();
  await waitFor(() => expect(asked.at(-1)).toMatchObject({ destination_waypoint_id: "NARKANDA", stay_minutes: 120 }));
});

test.each(["{", "null", "{}", '"x"'])("a kept trip that can't be read is ignored (%s)", async (kept) => {
  sessionStorage.setItem("winterway.trip", kept);
  await shown();
  expect(asked.at(-1)).toMatchObject({ destination_waypoint_id: "NARKANDA", stay_minutes: 120 });
});

test("the trip still works where the browser blocks storage", async () => {
  vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => { throw new DOMException("", "SecurityError"); });
  vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => { throw new DOMException("", "SecurityError"); });
  await shown();
  fireEvent.change(screen.getByRole("slider", { name: /Stay in/ }), { target: { value: "45" } });
  await waitFor(() => expect(asked.at(-1)).toMatchObject({ stay_minutes: 45 }));
});

test.each([
  [() => refuse(503, "RULES_NOT_PUBLISHABLE", "Not open to the public yet."), "WinterWay isn't open to the public yet"],
  [() => refuse(503, "WEATHER_UNAVAILABLE", "No usable stored weather is available."), "No weather forecast is available"],
  [() => json({ message: "Something went wrong. Try again later.", correlation_id: "err-9" }, 500), "Something went wrong"],
  [() => new Response("", { status: 502 }), "Something went wrong"],
  [() => { throw new TypeError("offline"); }, "Something went wrong"],
])("when the data can't load, the page says so and can try again (%#)", async (fail, title) => {
  onContext = fail;
  render(<App />);
  expect(screen.getByText("Loading…")).toBeTruthy();
  await screen.findByRole("heading", { name: title });
  onContext = () => json(context);
  fireEvent.click(screen.getByRole("button", { name: "Try again" }));
  await screen.findByText("Winter exposure not assessed");
});

// --- The Daylight pages -------------------------------------------------------------

const visit = async (hash: string) => {
  location.hash = hash;
  render(<App />);
};
afterEach(() => { history.replaceState(null, "", location.pathname); });

test.each([
  ["OK", "The last completed forecast update succeeded."],
  ["DEGRADED", "The last forecast update failed. This is the earlier forecast."],
  ["STALE", "The forecast has not been updated in time."],
  ["UNAVAILABLE", "The forecast update status is not available."],
] as const)("sources report server health %s without guessing from age", async (status, sentence) => {
  const { Sources } = await import("../src/Reading.tsx");
  const health = { ...context.live_pipeline_health, status };
  render(<Sources context={{ ...context, live_pipeline_health: health }} trip={trip} />);
  expect(screen.getByText(sentence)).toBeTruthy();
  expect(screen.queryByText(NOTICE)).toBeNull(); // The shared guard owns the only notice.
  expect(screen.getByText(/Your departure must be inside/)).toBeTruthy();
});

test("the trip planner and the fog camera are one website", async () => {
  await shown();
  const pages = screen.getByRole("navigation", { name: "Pages" });
  expect(within(pages).getByRole("link", { name: "Trip planner" }).getAttribute("aria-current")).toBe("page");
  expect(within(pages).getByRole("link", { name: "Fog camera" }).getAttribute("href")).toBe("/fog-camera/");
  expect(within(pages).getByRole("link", { name: "Home" }).getAttribute("href")).toBe("/home.html");
});

test("the notices page keeps the exposure notice above every record", async () => {
  const closed = structuredClone(trip);
  closed.official_records = [{
    record_id: "n2", kind: "RESTRICTED", text: "TEST restriction.", authority: "TEST authority", reference: "T-2", segment_ids: [closed.outbound.traversals[3]!.segment_id],
    published_utc: "2026-12-18T01:00:00Z", confirmed_utc: "2026-12-18T01:00:00Z", ingested_utc: "2026-12-18T01:00:00Z", start_utc: "2026-12-18T01:00:00Z", end_utc: null,
    provenance: "SIMULATED", stale: false, directions: ["INCREASING_CHAINAGE"], directions_stated: false, vehicle_applicability: [], vehicle_effect: "NOT_APPLICABLE",
    superseded_by: [], spatial_match: "CERTAIN", verification: "VERIFIED", quality: "FRESH", time_interpretation: "TEST",
  }];
  onAssess = () => json(closed);
  await shown(); // The notices belong to a trip, so they are reached from it.
  location.hash = "#/notices";
  fireEvent(window, new HashChangeEvent("hashchange"));
  await screen.findByRole("heading", { name: /^Notices along Shimla/, level: 2 });
  expect(screen.getByRole("heading", { name: "Road notices", level: 1 })).toBeTruthy();
  expect(screen.queryByText(/Back in Shimla/)).toBeNull();
  const notice = screen.getByRole("heading", { name: "Winter exposure not assessed" });
  const record = screen.getByText("TEST restriction.");
  expect(notice.compareDocumentPosition(record) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  expect(record.closest(".rnRecord")!.textContent).toContain("Direction not stated, treated as both");
  expect(record.closest(".rnRecord")!.textContent).toContain("(simulated, not a real notice)");
});

test("a stretch link opens that stretch with its evidence, and a broken one is refused", async () => {
  const id = trip.outbound.traversals[6]!.segment_id;
  await visit(`#/stretch/${id}?from=SHIMLA&to=NARKANDA&date=2026-12-19&time=09:00&stay=120`);
  await screen.findByText("Winter exposure not assessed");
  expect(screen.getByText(/Stretch 7 of 40/)).toBeTruthy();
  expect(screen.getByRole("table", { name: "Going vs Coming back" })).toBeTruthy();
  expect(document.querySelector(".why")!.hasAttribute("open")).toBe(false); // One tap away (E9)
  expect(document.querySelectorAll(".evidence section")).toHaveLength(2);
  cleanup();
  await visit(`#/stretch/${id}?from=SHIMLA&to=SHIMLA&date=2026-12-19&time=09:00&stay=120`);
  await screen.findByRole("heading", { name: "This trip link is unavailable" });
});
