// The website against a stand-in for the API. The trip is the recorded real one;
// the context around it is made up. The map itself needs a real browser.
import { readFileSync } from "node:fs";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { App } from "../src/App.tsx";
import type { AssessRequest, AssessResponse, ContextResponse, ErrorResponse } from "../src/contract/ww.v1.ts";
import { firstPlan } from "../src/useTrip.ts";

vi.mock("../src/RoadMap.tsx", () => ({ default: ({ selected }: { selected: string }) => <div data-testid="map">{selected}</div> }));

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
  vi.useFakeTimers({ toFake: ["Date"], now: new Date("2026-12-18T09:00:00Z") });
  asked.length = 0;
  onContext = () => json(context);
  onAssess = () => json(trip);
  vi.stubGlobal("fetch", async (url: string, init?: RequestInit) => {
    if (url.startsWith("/v1/context")) return onContext();
    const request = JSON.parse(init!.body as string) as AssessRequest;
    asked.push(request);
    return onAssess(request);
  });
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.useRealTimers(); vi.restoreAllMocks(); });

const shown = async () => { render(<App />); await screen.findByText("Winter exposure not assessed"); };

// --- The owner's condition for opening the release gate (E2) ---------------------

test("every result comes after a heading and the full exposure notice", async () => {
  await shown();
  const heading = screen.getByRole("heading", { name: "Winter exposure not assessed" });
  expect(screen.getAllByText(NOTICE)).toHaveLength(1);
  const times = screen.getByRole("heading", { name: /Shimla to Narkanda and back/ });
  expect(heading.compareDocumentPosition(times) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
});

test.each([
  ["missing", { exposure_notice: null }],
  ["blank", { exposure_notice: " " }],
  ["absent because exposure was assessed", { exposure_assessment: "ASSESSED", exposure_notice: null }],
] as const)("no result is shown when the notice is %s", async (_, change) => {
  vi.spyOn(console, "error").mockImplementation(() => {});
  onAssess = () => json({ ...trip, ...change });
  render(<App />);
  await screen.findByText(/isn't shown/);
  expect(screen.queryByText(/Back in Shimla/)).toBeNull();
  expect(screen.queryByTestId("map")).toBeNull();
});

test("exposure is only ever 'not assessed', and withheld values never become numbers", async () => {
  await shown();
  const row = screen.getByText("Winter exposure", { selector: "dt" }).nextElementSibling;
  expect(row?.textContent).toBe("Not assessed");
  const page = document.body.textContent!;
  expect(page).not.toMatch(/\b(low|moderate|elevated|high)\b|safe to|margin|null|NaN|undefined/i);
});

// --- Times and access --------------------------------------------------------------

test("times are the API's own, in India time", async () => {
  await shown();
  const at = (label: string) => screen.getByText(label, { selector: "dt" }).nextElementSibling!.textContent;
  // The recorded trip: 10:00, 12:09:56, 14:09:56 and 16:19:53 UTC.
  expect([at("Leave Shimla"), at("Reach Narkanda"), at("Leave Narkanda"), at("Back in Shimla")].map((t) => t!.replace(/\s/g, " ")))
    .toEqual(["3:30 pm", "5:39 pm", "7:39 pm", "9:49 pm"]);
});

test("unverified access is said plainly, apart from exposure", async () => {
  await shown();
  expect(screen.getByText("Official road access: unverified.")).toBeTruthy();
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
  expect(screen.getByText("Official road access: closed.")).toBeTruthy();
  expect((await screen.findByTestId("map")).textContent).toBe(id); // The closed stretch is the one picked out.
  const listed = screen.getByRole("heading", { level: 3 }).closest("li")!.textContent!;
  for (const part of ["simulated, not a real notice", "Blocks it", "no end given", "Towards Narkanda", "the source is not verified; the exact place is uncertain"]) expect(listed).toContain(part);
});

test.each([["STALE", "It is out of date."], ["INSUFFICIENT", "Its age can't be confirmed."]] as const)("a %s forecast is called that", async (freshness, words) => {
  const old = structuredClone(trip);
  old.return.traversals[3]!.freshness = freshness; // One stretch is enough.
  onAssess = () => json(old);
  await shown();
  expect(screen.getByText(/^Weather forecast fetched/).textContent).toContain(words);
  cleanup();
  onAssess = () => json(trip);
  await shown();
  expect(screen.getByText(/^Weather forecast fetched/).textContent).not.toContain("don't depend");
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
  onAssess = () => json({ ...gaps, traces: [] });
  await shown();
  expect(screen.getByText("Decision details unavailable.")).toBeTruthy();
});

test("every stretch can be reached with the buttons", async () => {
  await shown();
  expect(screen.getByText(/Stretch 1 of 40, city road/)).toBeTruthy();
  for (let i = 1; i < 40; i++) fireEvent.click(screen.getByRole("button", { name: "Next stretch" }));
  expect(screen.getByText(/Stretch 40 of 40, NH-5/)).toBeTruthy();
  expect((screen.getByRole("button", { name: "Next stretch" }) as HTMLButtonElement).disabled).toBe(true);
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

test.each([
  ["OK", "The stored forecast is current."],
  ["DEGRADED", "The latest refresh failed. The earlier forecast is still in use."],
  ["STALE", "The stored forecast is out of date."],
  ["UNAVAILABLE", "Update status is unavailable."],
] as const)("sources report server health %s without guessing from age", async (status, sentence) => {
  const { Sources } = await import("../src/Reading.tsx");
  const health = { ...context.live_pipeline_health, status };
  render(<Sources context={{ ...context, live_pipeline_health: health }} trip={trip} />);
  expect(screen.getByText(sentence)).toBeTruthy();
  expect(screen.queryByText(NOTICE)).toBeNull(); // The shared guard owns the only notice.
  expect(screen.getByText(/Your departure must be inside/)).toBeTruthy();
});
