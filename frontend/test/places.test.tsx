// E6. Choosing any two places (AP-16, AP-17, AP-18), against a stand-in for the API.
// The search runs on the real prepared place list of Himachal Pradesh; the roads, contexts and refusals are made up.
import { readFileSync } from "node:fs";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { App } from "../src/App.tsx";
import { HEIGHT_NOTE_M, heightNote, tunnelNote } from "../src/Compare.tsx";
import type {
  AnyRouteCapability, AreaContextRequest, AssessRequest, AssessResponse, ContextResponse, ErrorResponse, RouteOption,
  RoutesRequest, RoutesResponse,
} from "../src/contract/ww.v1.ts";
import { stretchLink } from "../src/navigation.ts";
import { asTown, fold, placeLabel, pointName, readPlaces, search, storedTowns, type Place } from "../src/places.ts";
import { RoadFacts, roadNames } from "../src/RouteSummary.tsx";

vi.mock("../src/RoadMap.tsx", () => ({ default: () => <div data-testid="map" /> }));
vi.mock("../src/PickMap.tsx", () => ({ default: () => <div data-testid="pickmap" /> }));

const config = JSON.parse(readFileSync("../config/areas.json", "utf8"));
const current = JSON.parse(readFileSync("../data/areas/current.json", "utf8"));
const REAL = readPlaces(JSON.parse(readFileSync(`public/areas/${current.area_version}/places.json`, "utf8")));

// --- The place list (AR-02, AT-02) ------------------------------------------------------------------

test("typing finds Keylong, Keylang, Simla and Narkanda in the real list, from the second letter", () => {
  expect(search(REAL, "k")).toEqual([]);
  expect(search(REAL, "Keylong")[0]!.name).toBe("Keylang"); // Mapped as Keylang, also known as Keylong.
  expect(search(REAL, "keylang")[0]!.name).toBe("Keylang");
  expect(search(REAL, "Simla")[0]!.name).toBe("Shimla");
  expect(search(REAL, "narka")[0]!.name).toBe("Narkanda");
  const kas = search(REAL, "kas").map((p) => p.name);
  expect(kas).toContain("Kasauli");
  expect(kas).toContain("Kasol");
});

test("two places of one name are told apart by their nearest town", () => {
  const twins = REAL.filter((p) => p.name === "Kangra");
  expect(twins.length).toBeGreaterThan(1);
  const labels = twins.map(placeLabel);
  expect(new Set(labels).size).toBe(labels.length);
  expect(labels.some((l) => /^Kangra, near /.test(l))).toBe(true);
});

test("folding ignores case and accents", () => {
  expect(fold("  KÜLLU ")).toBe("kullu");
});

test("a point is named as the server names it: the place within 1 km, else Near the nearest town or village", () => {
  const places: Place[] = [
    { id: "a", name: "Jibhi", kind: "village", lon: 77.35, lat: 31.6, road_m: 10, near: null, others: [] },
    { id: "b", name: "Jalori Pass", kind: "pass", lon: 77.37, lat: 31.53, road_m: 5, near: null, others: [] },
  ];
  expect(pointName(places, 77.351, 31.6)).toBe("Jibhi");
  expect(pointName(places, 77.37, 31.534)).toBe("Jalori Pass"); // A pass within 1 km names the point.
  expect(pointName(places, 77.37, 31.56)).toBe("Near Jibhi"); // Farther, a pass is never used for "Near".
  expect(pointName([], 77, 31)).toBe("Point on the map");
});

test("the height note uses the owner's limit from config/areas.json", () => {
  expect(HEIGHT_NOTE_M).toBe(config.limits.height_difference_m);
  const trace = (by?: number) => ({ source_point: { height_difference_m: by } }) as never;
  expect(heightNote(trace(301))).toMatch(/301 m higher than the point the forecast is for/);
  expect(heightNote(trace(-450))).toMatch(/450 m lower/);
  expect(heightNote(trace(300))).toBeUndefined();
  expect(heightNote(trace(undefined))).toBeUndefined();
  expect(tunnelNote({ tunnel_m: 2400 } as never)).toMatch(/2,400 m of this stretch is in a tunnel/);
  expect(tunnelNote({ tunnel_m: 0 } as never)).toBeUndefined();
});

test("road names list the longest first and count unnamed roads", () => {
  expect(roadNames({ roads: [{ label: "NH-3", length_m: 40100 }, { label: null, length_m: 2200 }] })).toBe("NH-3 (40.1 km), unnamed roads (2.2 km)");
  expect(roadNames({ roads: [{ label: null, length_m: 500 }] })).toBe("roads without a mapped name");
});

// --- The planner against a stand-in API ---------------------------------------------------------------

const trip: AssessResponse = JSON.parse(readFileSync("../docs/evidence/m3-genuine-live-trip.response.json", "utf8"));
const NOTICE = trip.exposure_notice!;
const TOWNS = { SHIMLA: ["Shimla", 0], DHALLI: ["Dhalli", 7293.859], NARKANDA: ["Narkanda", 60639.623] } as const;
const PLACES_PATH = "/areas/test-r1-000000000000/places.json";

const capability: AnyRouteCapability = {
  area_id: "test", area_name: "Himachal Pradesh", area_version: "test-r1-000000000000", places_path: PLACES_PATH,
  coverage_path: "/areas/test-r1-000000000000/coverage.json", bounds_lon_lat: [75.5, 30.3, 79, 33.3],
  limits: {
    min_trip_m: 2000, max_trip_m: 150000, note_road_distance_m: 500, max_road_distance_m: 2000, stored_town_radius_m: 300,
    high_road_m: 3000, return_differs_m: 1000, return_offset_m: 150, height_difference_m: 300,
  },
  sources: [{ name: "OpenStreetMap", licence: "ODbL 1.0", url: "https://www.openstreetmap.org/copyright", retrieved: "2026-12-18" }],
};

const base: ContextResponse = {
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
  historical_manifest: null, simulation_preset_id: null, capabilities: { matrix: false, outlook: false, any_route: capability },
  exposure_assessment: "EXPOSURE_NOT_ASSESSED", exposure_notice: NOTICE,
};
const towns = storedTowns(base);

// A small made-up list: the stored towns where the stored road passes them, and other places.
const placeFile = {
  format: "ww.area-places.v1", area_id: "test",
  columns: ["place_id", "name", "kind", "lon_e7", "lat_e7", "road_m", "near", "other_names"],
  places: [
    ["n1", "Shimla", "city", Math.round(towns[0]!.lon * 1e7), Math.round(towns[0]!.lat * 1e7), 10, null, ["Simla"]],
    ["n2", "Narkanda", "village", Math.round(towns[2]!.lon * 1e7), Math.round(towns[2]!.lat * 1e7), 20, null, []],
    ["n3", "Kasauli", "town", 769650000, 308990000, 290, null, []],
    ["n4", "Kasol", "town", 773150000, 320100000, 40, null, []],
    ["n5", "Kangra", "town", 762700000, 320990000, 30, "Nagrota Bagwan", []],
    ["n6", "Kangra", "village", 771000000, 315000000, 300, "Mandi", []],
  ],
};

const option = (choice: "a" | "b", changes: Partial<RouteOption> = {}): RouteOption => ({
  route_key: `test-r1-000000000000:1:2:${choice}`, choice, length_m: 63200, roads: [{ label: "NH-5", length_m: 40100 }, { label: "SH-13", length_m: 23100 }],
  highest_point_m: 2708, highest_point_place: "Near Narkanda", passes: [], tunnel_m: 0, return_differs_m: 0, high_road: false,
  high_road_notice: null, selected: true, geometry_coordinates_lon_lat: [[76.97, 30.9], [77.0, 31.0]], ...changes,
});
const found = (options: RoutesResponse["options"] = [option("a")]): RoutesResponse => ({
  schema_version: "ww.v1", area_id: "test", area_version: "test-r1-000000000000",
  origin: { road_lon_lat: [76.965, 30.899], distance_to_road_m: 290, near_place: "Kasauli", far_from_road: false },
  destination: { road_lon_lat: [towns[2]!.lon, towns[2]!.lat], distance_to_road_m: 20, near_place: "Narkanda", far_from_road: false },
  options,
});
const areaContext = (key: string): ContextResponse => ({
  ...base, context_id: "area-context",
  route_summary: { area_id: "test", area_version: "test-r1-000000000000", origin_name: "Kasauli", destination_name: "Narkanda", facts: (({ selected: _, geometry_coordinates_lon_lat: __, ...facts }) => facts)(option(key.endsWith("b") ? "b" : "a")) },
});

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });
const refuse = (status: number, code: ErrorResponse["code"], message: string, field: string | null = null, allowed: unknown[] | null = null) =>
  json({ code, message, field, allowed_values: allowed, correlation_id: "err-1" } satisfies ErrorResponse, status);

let onContext: () => Response;
let onRoutes: (r: RoutesRequest) => Response;
let onArea: (r: AreaContextRequest) => Response;
let onAssess: (r: AssessRequest) => Response;
const calls: string[] = [];
const routesAsked: RoutesRequest[] = [];
const areaAsked: AreaContextRequest[] = [];
const assessAsked: AssessRequest[] = [];

beforeEach(() => {
  history.replaceState(null, "", "#/plan");
  vi.useFakeTimers({ toFake: ["Date"], now: new Date("2026-12-18T09:00:00Z") });
  for (const list of [calls, routesAsked, areaAsked, assessAsked]) list.length = 0;
  onContext = () => json(base);
  onRoutes = () => json(found());
  onArea = (r) => json(areaContext(r.route_key));
  onAssess = () => json(trip);
  vi.stubGlobal("fetch", async (url: string, init?: RequestInit) => {
    const body = init?.body ? JSON.parse(init.body as string) : null;
    calls.push(`${init?.method ?? "GET"} ${url}`);
    if (url === PLACES_PATH) return json(placeFile);
    if (url.startsWith("/v1/context") && !body) return onContext();
    if (url === "/v1/alerts") return json({ schema_version: "ww.v1", state: "CHECKED", checked_utc: "2026-12-18T09:00:00Z", source: "TEST", alerts: [] });
    if (url === "/v1/context") { areaAsked.push(body); return onArea(body); }
    if (url === "/v1/routes") { routesAsked.push(body); return onRoutes(body); }
    if (url === "/v1/assess") { assessAsked.push(body); return onAssess(body); }
    throw Error("unexpected request " + url);
  });
});
afterEach(() => { cleanup(); sessionStorage.clear(); vi.unstubAllGlobals(); vi.useRealTimers(); vi.restoreAllMocks(); });

// The place list is fetched once per page (places.ts keeps it), so only the first test here fetches it.
const ready = async () => {
  render(<App />);
  await screen.findByText("Winter exposure not assessed");
  await screen.findAllByRole("combobox", { name: "Leave from" });
};
const edit = async () => { fireEvent.click(screen.getByRole("button", { name: /Edit trip/i })); };
const type = (label: string, text: string) => {
  const box = screen.getByRole("combobox", { name: label });
  fireEvent.focus(box);
  fireEvent.change(box, { target: { value: text } });
  return box;
};
const choose = async (label: string, text: string, option: RegExp) => {
  type(label, text);
  fireEvent.click(await screen.findByRole("option", { name: option }));
};

test("today's planner, unchanged, when the gate is closed (AT-21)", async () => {
  onContext = () => json({ ...base, capabilities: { matrix: false, outlook: false } });
  render(<App />);
  await screen.findByText("Winter exposure not assessed");
  await edit();
  expect(screen.getByRole("combobox", { name: "Leave from" }).tagName).toBe("SELECT");
  expect(screen.queryByRole("button", { name: /on the map/ })).toBeNull();
  expect(calls.some((c) => c.includes("/areas/") || c.includes("/v1/routes"))).toBe(false);
  // The data page, too, says nothing new until the gate opens (review AP-21).
  history.replaceState(null, "", "#/data");
  window.dispatchEvent(new HashChangeEvent("hashchange"));
  await screen.findByRole("heading", { name: "Data & sources" });
  expect(screen.queryByText(/can see roughly which part of the map/)).toBeNull();
  expect(screen.queryByText(/Roads between any two places/)).toBeNull();
});

test("typing sends nothing: the list is fetched once, before (AT-02)", async () => {
  await ready();
  await waitFor(() => expect(calls).toContain(`GET ${PLACES_PATH}`)); // The first test of the page fetches it.
  await edit();
  const before = calls.length;
  type("Leave from", "ka");
  type("Leave from", "kas");
  expect(await screen.findByRole("option", { name: /Kasauli/ })).toBeTruthy();
  expect(screen.getByRole("option", { name: /Kasol/ })).toBeTruthy();
  type("Leave from", "kang");
  expect(screen.getByRole("option", { name: /Kangra, near Nagrota Bagwan/ })).toBeTruthy();
  expect(screen.getByRole("option", { name: /Kangra, near Mandi/ })).toBeTruthy();
  expect(calls.length).toBe(before);
});

test("two stored towns use the stored road and today's requests (AR-01)", async () => {
  await ready();
  await edit();
  await choose("Go to", "Dhal", /Dhalli/);
  await waitFor(() => expect(assessAsked.at(-1)?.destination_waypoint_id).toBe("DHALLI"));
  expect(assessAsked.at(-1)!.route_key).toBeUndefined();
  expect(routesAsked).toHaveLength(0);
  // A listed place with a stored town's name is that town, so Simla is Shimla.
  await choose("Go to", "Simla", /^Shimla/);
  await waitFor(() => expect(assessAsked.at(-1)?.origin_waypoint_id).toBe("DHALLI")); // Picking the start town turns the trip round.
  expect(routesAsked).toHaveLength(0);
});

test("a place off the stored road finds the road, then plans on it with its key (AR-04, AR-07)", async () => {
  await ready();
  await edit();
  await choose("Leave from", "kasa", /Kasauli/);
  await waitFor(() => expect(assessAsked.some((r) => r.route_key)).toBe(true));
  const [asked] = routesAsked;
  expect(asked!.origin).toEqual({ lon: 76.965, lat: 30.899 });
  expect(asked!.destination).toEqual({ lon: towns[2]!.lon, lat: towns[2]!.lat });
  expect(areaAsked).toEqual([{ schema_version: "ww.v1", mode: "LIVE", route_key: "test-r1-000000000000:1:2:a" }]);
  const last = assessAsked.at(-1)!;
  expect(last).toMatchObject({ context_id: "area-context", route_key: "test-r1-000000000000:1:2:a", origin_waypoint_id: "SHIMLA", destination_waypoint_id: "NARKANDA" });
  // The positions are sent in a body, never in an address.
  expect(calls.every((c) => !c.includes("76.96") && !c.includes("30.89"))).toBe(true);
  expect(screen.getByText(/The nearest main road is 290 m away/)).toBeTruthy();
  const facts = screen.getAllByRole("region", { name: "Road found" })[0]!;
  expect(within(facts).getByText("63.2 km each way")).toBeTruthy();
  expect(within(facts).getByText(/NH-5 \(40\.1 km\), SH-13 \(23\.1 km\)/)).toBeTruthy();
  expect(within(facts).getByText(/2,708 m, near Narkanda/)).toBeTruthy();
});

test("a road kept in the tab sends no position when other roads are no longer offered (AT-21, review AP-21)", async () => {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date("2026-12-19T00:00:00Z"));
  sessionStorage.setItem("winterway.trip", JSON.stringify({
    from: "SHIMLA", to: "NARKANDA", date: "2026-12-19", time: "09:00", stay: 120,
    route: { origin: { lon: 76.965, lat: 30.899, name: "Kasauli" }, destination: { lon: 77.4, lat: 31.2, name: "Narkanda" }, choice: "a", key: null },
  }));
  onContext = () => json({ ...base, capabilities: { matrix: false, outlook: false } });
  render(<App />);
  await screen.findByText(/Trips on other roads aren.t available right now/);
  expect(calls.some((c) => c.includes("/v1/routes") || c.includes("/areas/"))).toBe(false);
  expect(routesAsked).toEqual([]);
  expect(screen.getByRole("button", { name: "Plan Shimla–Narkanda" })).toBeTruthy();
});

test("a road kept in the tab with its key sends neither key nor position when other roads are no longer offered (AT-21)", async () => {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date("2026-12-19T00:00:00Z"));
  sessionStorage.setItem("winterway.trip", JSON.stringify({
    from: "SHIMLA", to: "NARKANDA", date: "2026-12-19", time: "09:00", stay: 120,
    route: { origin: { lon: 76.965, lat: 30.899, name: "Kasauli" }, destination: { lon: 77.4, lat: 31.2, name: "Narkanda" }, choice: "a", key: "test-r1-000000000000:1:2:a" },
  }));
  onContext = () => json({ ...base, capabilities: { matrix: false, outlook: false } });
  render(<App />);
  await screen.findByText(/Trips on other roads aren.t available right now/);
  expect(calls.some((c) => c.includes("/v1/routes") || c.includes("/areas/"))).toBe(false);
  expect(routesAsked).toEqual([]);
  expect(areaAsked).toEqual([]);
  expect(calls.every((c) => !c.includes("POST /v1/context"))).toBe(true);
  expect(screen.getByRole("button", { name: "Plan Shimla–Narkanda" })).toBeTruthy();
});

test("a stretch of a found road is linked by its ID only; the trip stays in the tab (AP-16)", () => {
  const plan = { from: "SHIMLA", to: "NARKANDA", date: "2026-12-19", time: "09:00", stay: 120,
    route: { origin: { lon: 76.965, lat: 30.899, name: "Kasauli" }, destination: { lon: 77.4, lat: 31.2, name: "Narkanda" }, choice: "a" as const, key: "k" } };
  expect(stretchLink("S003", plan)).toBe("#/stretch/S003");
  expect(stretchLink("r1.s010", { ...plan, route: undefined })).toMatch(/^#\/stretch\/r1\.s010\?from=SHIMLA&to=NARKANDA/);
});

test("a high road with a lower one: both are offered, the lower selected, and the other can be chosen (AR-08)", async () => {
  const notice = "This road goes up to 3,980 m at Rohtang Pass. WinterWay can't tell whether it is open.";
  onRoutes = () => json(found([
    option("b", { route_key: "test-r1-000000000000:1:2:b", length_m: 120000, highest_point_m: 2500, selected: true }),
    option("a", { length_m: 90000, highest_point_m: 3980, high_road: true, high_road_notice: notice, selected: false }),
  ]));
  await ready();
  await edit();
  await choose("Leave from", "kasa", /Kasauli/);
  const lower = await screen.findByRole("radio", { name: /Lower road: 120\.0 km/ });
  expect((lower as HTMLInputElement).checked).toBe(true);
  await waitFor(() => expect(areaAsked.at(-1)?.route_key).toMatch(/:b$/));
  fireEvent.click(screen.getByRole("radio", { name: /Higher road: 90\.0 km, up to 3,980 m/ }));
  await waitFor(() => expect(areaAsked.at(-1)?.route_key).toMatch(/:a$/));
  expect(screen.getAllByText(notice).length).toBeGreaterThan(0);
  expect(routesAsked).toHaveLength(1); // Choosing a road asks for no new search.
});

test("turning the trip round asks for the road again (AP-16)", async () => {
  await ready();
  await edit();
  await choose("Leave from", "kasa", /Kasauli/);
  await waitFor(() => expect(assessAsked.some((r) => r.route_key)).toBe(true));
  fireEvent.click(screen.getByRole("button", { name: "Swap places" }));
  await waitFor(() => expect(routesAsked).toHaveLength(2));
  expect(routesAsked[1]!.origin).toEqual(routesAsked[0]!.destination);
  expect(routesAsked[1]!.destination).toEqual(routesAsked[0]!.origin);
});

test("the keyboard alone chooses a place (AR-16)", async () => {
  await ready();
  await edit();
  const box = type("Leave from", "ka");
  expect(box.getAttribute("aria-expanded")).toBe("true");
  fireEvent.keyDown(box, { key: "ArrowDown" });
  const active = box.getAttribute("aria-activedescendant")!;
  const name = document.getElementById(active)!.textContent!;
  fireEvent.keyDown(box, { key: "Enter" });
  await waitFor(() => expect(routesAsked).toHaveLength(1));
  expect(name).toMatch(/^Ka/);
  // Escape puts back what was there.
  type("Leave from", "zz");
  fireEvent.keyDown(box, { key: "Escape" });
  expect((box as HTMLInputElement).value).not.toBe("zz");
});

// --- When something goes wrong (ANY_ROUTE_PRD section 10) ---------------------------------------------------

const planned = async () => {
  await ready();
  await edit();
  await choose("Leave from", "kasa", /Kasauli/);
  await waitFor(() => expect(assessAsked.some((r) => r.route_key)).toBe(true));
  await screen.findByText("When you reach each town");
};

test.each([
  ["OUTSIDE_AREA", 422, "WinterWay covers Himachal Pradesh so far. This place is outside it.", "This place is outside the area WinterWay covers"],
  ["NO_ROUTE_FOUND", 422, "We couldn't find a main road between these places.", "No road found"],
  ["TRIP_LENGTH_UNSUPPORTED", 422, "This road is 244 km. WinterWay plans up to 150 km each way.", "This trip's length isn't supported"],
] as const)("%s shows its message, asks for another place, and leaves no old times", async (code, status, message, heading) => {
  await planned();
  expect(screen.queryAllByText(/each way$/, { selector: ".metaTrip span" }).length).toBeGreaterThan(0);
  onRoutes = () => refuse(status, code, message, "origin");
  await choose("Leave from", "kaso", /Kasol/);
  await screen.findByRole("heading", { name: heading });
  expect(screen.getByText(message)).toBeTruthy();
  expect(screen.getByText("Choose another place above.")).toBeTruthy();
  expect(screen.queryByRole("button", { name: "Try again" })).toBeNull();
  expect(screen.queryAllByText(/each way$/, { selector: ".metaTrip span" })).toHaveLength(0);
});

test("NO_ROAD_NEARBY offers the nearest point on a main road, and taking it asks again from there", async () => {
  await planned();
  onRoutes = (r) => r.origin.lon === 77.12 ? json(found()) : refuse(422, "NO_ROAD_NEARBY", "The nearest main road is 5.2 km away. Start from there instead?", "origin", [{ road_lon_lat: [77.12, 31.05], distance_to_road_m: 5200 }]);
  await choose("Leave from", "kaso", /Kasol/);
  await screen.findByText("The nearest main road is 5.2 km away. Start from there instead?");
  expect(screen.queryAllByText(/each way$/, { selector: ".metaTrip span" })).toHaveLength(0);
  fireEvent.click(screen.getByRole("button", { name: "Start from there instead" }));
  await waitFor(() => expect(routesAsked.at(-1)!.origin).toEqual({ lon: 77.12, lat: 31.05 }));
  await waitFor(() => expect(screen.queryAllByText(/each way$/, { selector: ".metaTrip span" }).length).toBeGreaterThan(0));
});

test("AREA_UNAVAILABLE says Shimla–Narkanda still works, with a button that plans it", async () => {
  onRoutes = () => refuse(503, "AREA_UNAVAILABLE", "Other roads aren't available right now. Shimla–Narkanda still works.");
  await ready();
  await edit();
  await choose("Leave from", "kasa", /Kasauli/);
  await screen.findByRole("heading", { name: "Other roads aren't available right now" });
  expect(screen.getByText("Other roads aren't available right now. Shimla–Narkanda still works.")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Plan Shimla–Narkanda" }));
  await waitFor(() => expect(assessAsked.at(-1)!.route_key).toBeUndefined());
  await screen.findByText("Winter exposure not assessed");
});

test("WEATHER_UNAVAILABLE for the area shows today's message", async () => {
  onArea = () => refuse(503, "WEATHER_UNAVAILABLE", "No forecast.");
  await ready();
  await edit();
  await choose("Leave from", "kasa", /Kasauli/);
  await screen.findByRole("heading", { name: "No weather forecast is available" });
  expect(screen.getByText("Try again when a forecast is available for this road.")).toBeTruthy();
});

test("CONTEXT_CHANGED for an old road key finds the road again, once", async () => {
  let first = true;
  onArea = (r) => {
    if (first) { first = false; return refuse(409, "CONTEXT_CHANGED", "The area was updated."); }
    return json(areaContext(r.route_key));
  };
  await ready();
  await edit();
  await choose("Leave from", "kasa", /Kasauli/);
  await waitFor(() => expect(assessAsked.some((r) => r.route_key)).toBe(true));
  expect(routesAsked).toHaveLength(2);
  expect(areaAsked).toHaveLength(2);
});

test("too many requests shows today's message", async () => {
  onRoutes = () => new Response("{}", { status: 429 });
  await ready();
  await edit();
  await choose("Leave from", "kasa", /Kasauli/);
  await screen.findByRole("heading", { name: "Too many requests" });
});

test("a found road's answer that arrives late never replaces a newer one", async () => {
  let release!: () => void;
  const slow = new Promise<void>((r) => { release = r; });
  onRoutes = (r) => (r.origin.lon < 77 ? json(found()) : json(found()));
  const original = globalThis.fetch;
  await ready();
  await edit();
  vi.stubGlobal("fetch", async (url: string, init?: RequestInit) => {
    if (url === "/v1/routes" && JSON.parse(init!.body as string).origin.lon === 76.965) await slow; // Kasauli: held back
    return original(url, init);
  });
  await choose("Leave from", "kasa", /Kasauli/);
  await choose("Leave from", "kaso", /Kasol/);
  await waitFor(() => expect(areaAsked).toHaveLength(1));
  release();
  await new Promise((r) => setTimeout(r, 50));
  expect(areaAsked).toHaveLength(1); // Kasauli's late answer asked for nothing more.
  expect((screen.getByRole("combobox", { name: "Leave from" }) as HTMLInputElement).value).toBe("Kasol");
});

test("the data page names the area version, its sources and what the map services can see (AT-22, PRD 11)", async () => {
  await planned();
  history.replaceState(null, "", "#/data");
  window.dispatchEvent(new HashChangeEvent("hashchange"));
  await screen.findByRole("heading", { name: "Data & sources" });
  expect(screen.getAllByText(/test-r1-000000000000/).length).toBeGreaterThan(0); // In the sources and the versions
  expect(screen.getByRole("link", { name: "OpenStreetMap" })).toBeTruthy();
  expect(screen.getByText(/can see roughly which part of the map is on your screen/)).toBeTruthy();
});

test("a stored town is any point within 300 m of it (AR-01)", () => {
  const near = { lon: towns[0]!.lon + 0.002, lat: towns[0]!.lat }; // about 190 m east
  const far = { lon: towns[0]!.lon + 0.004, lat: towns[0]!.lat + 0.002 }; // about 430 m
  expect(asTown(towns, near, 300)?.id).toBe("SHIMLA");
  expect(asTown(towns, far, 300)).toBeNull();
});

test("the road summary says for how many kilometres the way back differs, only over 1 km (AR-09, AT-10)", () => {
  const facts = (return_differs_m: number) => ({ ...option("a"), return_differs_m });
  const { unmount } = render(<RoadFacts facts={facts(16400)} limits={config.limits} />); // As Mandi to Kullu on the real area (tests/test_area_real.py)
  expect(screen.getByText(/The legal way back runs on another road for 16\.4 km/)).toBeTruthy();
  unmount();
  render(<RoadFacts facts={facts(config.limits.return_differs_m)} limits={config.limits} />);
  expect(screen.queryByText(/way back/i)).toBeNull();
});

test("inside a tunnel the mountain's height is never given as the road's", async () => {
  const { heightNote, inTunnel } = await import("../src/Compare.tsx");
  const trace = { source_point: { height_difference_m: 1593 } } as never;
  const stretch = (tunnel_m: number) => ({ length_m: 1718, tunnel_m }) as never;
  expect([inTunnel(stretch(1718)), inTunnel(stretch(100)), inTunnel(undefined)]).toEqual([true, false, false]);
  expect(heightNote(trace, stretch(1718))).toBeUndefined();
  expect(heightNote(trace, stretch(0))).toContain("1,593 m higher");
});

test("two stored towns use the stored road again after a trip elsewhere (AR-01)", async () => {
  await ready();
  await edit();
  await choose("Leave from", "kasa", /Kasauli/);
  await waitFor(() => expect(assessAsked.at(-1)?.route_key).toBeTruthy());
  await choose("Leave from", "Shim", /^Shimla/);
  await waitFor(() => expect(assessAsked.at(-1)?.route_key).toBeUndefined());
  expect(assessAsked.at(-1)).toMatchObject({ origin_waypoint_id: "SHIMLA", destination_waypoint_id: "NARKANDA" });
  expect(routesAsked).toHaveLength(1);
});

test("a small spelling mistake still finds the place, and an exact start comes first", () => {
  const first = (typed: string) => search(REAL, typed)[0]?.name;
  expect(first("Manli")).toBe("Manali");
  expect(first("Dharamsala")).toBe("Dharamshala");
  expect(first("Kasuali")).toBe("Kasauli");
  expect(first("Manali")).toBe("Manali");
  expect(search(REAL, "Delhi").some((p) => p.name === "Manali")).toBe(false);
});

test("the road list leads with the longest roads", () => {
  const roads = [["Cart Road", 600], ["Circular Road", 4200], ["Tunnel", 100], ["Bazar", 800], ["NH-5", 300000]].map(([label, length_m]) => ({ label: label as string, length_m: length_m as number }));
  expect(roadNames({ roads })).toMatch(/^NH-5 \(300\.0 km\), Circular Road/);
});
