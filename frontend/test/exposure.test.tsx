// The assessed path, on PRD 14's worked example: high exposure on the way back, no margin for a later start, and a
// shorter stay that passes. The API decides all of it; these check the words and the buttons only.
import { readFileSync } from "node:fs";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { Banner } from "../src/Banner.tsx";
import { Changes } from "../src/Changes.tsx";
import type { AssessResponse, ContextResponse, Jrm, RouteFacts } from "../src/contract/ww.v1.ts";
import { both, distances, headline, jrmText, onTheWay } from "../src/exposure.ts";

const example: AssessResponse = JSON.parse(readFileSync("../tests/fixtures/two_segment.response.json", "utf8"));
const waypoints = [{ waypoint_id: "START", name: "Start", chainage_m: 0 }, { waypoint_id: "END", name: "End", chainage_m: 2800 }];
const context = { waypoints } as ContextResponse;
const flat = (text: string | null) => text!.replace(/\s/g, " ");
afterEach(cleanup);

test("the worked example leads with high exposure on the way back, apart from access", () => {
  const said = headline(example, waypoints);
  expect(said).toMatchObject({ title: "High modelled exposure on the way back", access: "Road access unverified", tone: "high" });
  expect(flat(said.detail)).toMatch(/^1\.4 km between Start and End coming back, passed about \d+:\d\d [ap]m\.$/);
  expect(distances(both(example.distance_by_tier_m!))).toBe("High on 1.4 km");
});

test("a trip without a warning tier is lower, in plain words, and never 'safe'", () => {
  const calm: AssessResponse = { ...example, status: "MODEL_CHECKS_PASS_ACCESS_UNVERIFIED", contiguous_ranges: [], complete: true };
  expect(headline(calm, waypoints)).toEqual({
    title: "Lower modelled exposure", access: "Road access unverified", tone: "low", note: null,
    detail: expect.stringMatching(/^No snowfall is forecast for the hours you drive\./),
  });
  // A pass over 3,000 m must not look like a good answer: the owner's notice leads (AD-6).
  const facts = { high_road: true, high_road_notice: "This road climbs to 3,968 m at Rohtang Pass." } as RouteFacts;
  expect(headline(calm, waypoints, facts)).toMatchObject({ title: "High road: ask if it is open", tone: "caution", note: facts.high_road_notice });
  expect(headline(example, waypoints, facts)).toMatchObject({ tone: "high", note: facts.high_road_notice }); // A grade keeps its place.
  render(<Banner trip={calm} context={{ ...context, route_summary: { facts } } as ContextResponse} />);
  expect(screen.getByText(facts.high_road_notice!)).toBeTruthy();
  expect(screen.getByText(/Ice, snow already on the road and closures are not checked\./)).toBeTruthy();
});

test("the banner says how much is in the dark and the coldest air, from the API's own traces", () => {
  const legs = ["OUTBOUND", "RETURN"].map((leg, i) => ({ trace_id: `t${i}`, length_m: 1500, start_chainage_m: 0, end_chainage_m: 400, passage_utc: `2026-12-21T1${i}:00:00Z`, leg }));
  const trip = { ...example, outbound: { ...example.outbound, departure_utc: "2026-12-21T09:30:00Z", traversals: [legs[0]] }, return: { ...example.return, traversals: [legs[1]] },
    traces: [["DAYLIGHT", 4], ["NIGHT", -1.26]].map(([light, value], i) => ({ trace_id: `t${i}`, solar_terrain: { light }, inputs: [{ name: "temperature_2m", value }] })) } as unknown as AssessResponse;
  expect(flat(onTheWay(trip, waypoints))).toBe("1.5 km of the drive is in the dark. Coldest air on the way: -1.3 °C near Start, 4:30 pm.");
  expect(onTheWay({ ...trip, traces: [] }, waypoints)).toBe(""); // Nothing known, nothing said.
});

test("moderate going, a missing stretch and an official block each lead in turn", () => {
  const moderate = { ...example.contiguous_ranges[0]!, leg: "OUTBOUND" as const, tier: "MODERATE" as const };
  expect(headline({ ...example, contiguous_ranges: [moderate] }, waypoints).title).toBe("Moderate exposure on the way there");
  const gap = { ...example, complete: false, contiguous_ranges: [], distance_by_tier_m: { ...example.distance_by_tier_m!, return: { ...example.distance_by_tier_m!.return, UNKNOWN: 700 } } };
  expect(headline(gap, waypoints)).toMatchObject({ title: "Assessment incomplete", detail: "Data needed for the assessment is missing on 0.7 km of the trip." });
  expect(headline({ ...example, status: "NOT_ADVISABLE_OFFICIAL", access_summary: "CLOSED" }, waypoints))
    .toMatchObject({ title: "Official restriction applies", access: "Official closure applies", tone: "block" });
});

test("an assessed answer without its distances or checks is refused", () => {
  for (const field of ["distance_by_tier_m", "jrm", "overrun_result", "adjustment"] as const)
    expect(() => headline({ ...example, [field]: null }, waypoints), field).toThrow();
});

test.each([
  [{ state: "CAPPED", margin_min: 180 }, "Leaving home up to 3 h later still passes the model checks. Later starts were tested every 15 minutes up to that limit."],
  [{ state: "LIMITED", margin_min: 45, limiting_offset_min: 60, limiting_status: "HIGH_EXPOSURE" }, "Leaving home up to 45 min later still passes the model checks. 1 h later it doesn't: high modelled exposure."],
  [{ state: "ZERO_SLACK", limiting_status: "INSUFFICIENT_DATA" }, "Leaving home even 15 minutes later no longer passes the model checks: data needed for the assessment is missing."],
  [{ state: "INSUFFICIENT_DATA", observed_lower_bound_min: 30 }, "Starts up to 30 min later passed, then the data ran out, so no margin is claimed."],
] as const)("the margin for a later start is said in words: %j", (change, words) => {
  const jrm = { ...example.jrm!, margin_min: null, limiting_offset_min: null, limiting_status: null, observed_lower_bound_min: null, ...change } as Jrm;
  expect(jrmText(jrm)).toBe(words);
});

test("the banner shows the outcome, the access line and what the rules don't assess", () => {
  render(<Banner trip={{ ...example, source_limitations: ["Ice and frost are not assessed."] }} context={context} />);
  const heading = screen.getByRole("heading", { level: 2 });
  expect(flat(heading.textContent)).toBe("High modelled exposure on the way back · Road access unverified");
  expect(heading.closest("section")!.className).toBe("notice verdict high");
  expect(screen.getByText("Ice and frost are not assessed.")).toBeTruthy();
});

test("plans changing: no margin, the late leave, and a shorter stay that can be used and undone", () => {
  const onStay = vi.fn(), act = vi.fn();
  render(<Changes trip={example} context={context} onStay={onStay} restore={{ stay: 120, act }} />);
  expect(screen.getByText("The trip as planned doesn't pass the model checks, so no later start is offered as a margin.")).toBeTruthy();
  const rows = screen.getAllByRole("row").slice(1).map((r) => flat(r.textContent));
  expect(rows).toHaveLength(3);
  expect(rows[0]).toMatch(/^9:30 am as planned11:42 amHigh modelled exposureHigh on 1\.4 km$/);
  expect(rows[2]).toMatch(/60 min later.*Passes the model checks · road access unverifiedLower all the way$/);
  expect(screen.getByRole("heading", { name: "Leaving End 15 minutes late" })).toBeTruthy();
  expect(screen.getByText("A shorter stay passes the model checks.")).toBeTruthy();
  const [shorter, earlier] = screen.getAllByRole("button", { name: "Use this plan" });
  expect(flat(shorter!.closest(".option")!.textContent)).toContain("Stay 1 h 45 min, 15 min less.");
  expect(flat(earlier!.closest(".option")!.textContent)).toContain("Also passed the 15-minute overrun test.");
  fireEvent.click(shorter!);
  fireEvent.click(earlier!);
  expect(onStay.mock.calls).toEqual([[105], [90]]);
  fireEvent.click(screen.getByRole("button", { name: "Restore original stay (2 h)" }));
  expect(act).toHaveBeenCalledOnce();
});

test("nothing about later starts or stays is said where exposure was not assessed", () => {
  const unassessed: AssessResponse = JSON.parse(readFileSync("../tests/fixtures/two_segment.not_assessed.response.json", "utf8"));
  const { container } = render(<Changes trip={unassessed} context={context} />);
  expect(container.textContent).toBe("");
});
