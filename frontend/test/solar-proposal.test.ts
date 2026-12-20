// The proposed D11 contract types, checked in TypeScript with the same cases as
// tests/test_solar_proposal.py. Not yet part of contracts/.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { Ajv2020 } from "ajv/dist/2020.js";

interface Case {
  name: string;
  type: string;
  value: unknown;
  valid: boolean;
  group: string;
  midpoint_group?: string;
}

const proposal = JSON.parse(
  readFileSync(new URL("../../tests/fixtures/solar_terrain.proposal.json", import.meta.url), "utf8"),
) as { $defs: Record<string, unknown>; cases: Case[] };
const ajv = new Ajv2020({ strict: false, formats: { date: true } });
const checks = new Map<string, (value: unknown) => boolean>();

function valid(c: Case): boolean {
  let check = checks.get(c.type);
  if (check === undefined) {
    const compiled = ajv.compile({ $defs: proposal.$defs, $ref: `#/$defs/${c.type}` });
    check = (value: unknown) => compiled(value);
    checks.set(c.type, check);
  }
  return check(c.value);
}

test("every proposed D11 case gets the same answer as in Python", () => {
  const wrong = proposal.cases.filter((c) => valid(c) !== c.valid).map((c) => `${c.type}: ${c.name}`);
  assert.deepEqual(wrong, []);
  const types = new Set(proposal.cases.map((c) => c.type.split("/")[0]));
  for (const name of ["SourcePoint", "ThresholdTest", "SolarTerrain", "EvidenceFreshness", "OfficialRecord", "Trace", "ErrorResponse"]) {
    assert.ok(types.has(name), name);
  }
});

test("the midpoint never changes the result in TypeScript either", () => {
  const groups = new Map<string, Set<boolean>>();
  for (const c of proposal.cases) {
    if (c.midpoint_group === undefined) continue;
    const seen = groups.get(c.midpoint_group) ?? new Set<boolean>();
    seen.add(valid(c));
    groups.set(c.midpoint_group, seen);
  }
  assert.equal(groups.size, 18);
  for (const seen of groups.values()) assert.equal(seen.size, 1);
});

test("ThresholdTest input names and reasons are the approved ones (N1 to N4)", () => {
  const generic = ["SOURCE_UNAVAILABLE", "NOT_IMPLEMENTED"];
  const weather = ["PROVIDER_VALUE_MISSING", "NOT_PROVIDED_BY_MODEL", "MISSING_HOUR", "OUTSIDE_DATA_COVERAGE", ...generic];
  const shade = ["TERRAIN_SAMPLES_INVALID", "SOLAR_CALCULATION_UNAVAILABLE", "NO_DAYLIGHT", "NO_SAMPLE_IN_DAYLIGHT", ...generic];
  const approved: Record<string, string[]> = {};
  for (const name of ["temperature_2m", "dew_point_2m", "precipitation", "snowfall", "dew_point_depression", "temperature_change_3h"]) approved[name] = weather;
  for (const name of ["shade_fraction", "recent_shade_fraction"]) approved[name] = shade;
  const accepts = (input: string, reason: string) =>
    valid({ name: "", group: "", valid: true, type: "ThresholdTest", value: { rule_id: "r", input, value: null, operator: "<=", threshold: 1, unit: "u", met: null, absence_reason: reason } });
  const reasons = (proposal.$defs.AbsenceReason as { enum: string[] }).enum;
  for (const input of [...Object.keys(approved), "recent_daylight_support", "future_input"]) {
    const allowed = reasons.filter((reason) => accepts(input, reason));
    assert.deepEqual(allowed.sort(), [...(approved[input] ?? generic)].sort(), input);
  }
});

// Decision E6 (docs/decisions.md) later added exactly these error codes, at the end, and nothing else.
const E6_ERROR_CODES = ["OUTSIDE_AREA", "NO_ROAD_NEARBY", "NO_ROUTE_FOUND", "TRIP_LENGTH_UNSUPPORTED", "AREA_UNAVAILABLE"];

test("the contract file holds exactly the approved D11 definitions, with E6's error codes", () => {
  const { $defs } = JSON.parse(readFileSync(new URL("../../contracts/ww.v1.schema.json", import.meta.url), "utf8")) as {
    $defs: Record<string, unknown>;
  };
  for (const name of ["AbsenceReason", "AbsentValue", "SourcePoint", "ThresholdTest", "SolarTerrain", "EvidenceFreshness", "VehicleApplicability", "OfficialRecord", "Trace", "ErrorResponse"]) {
    const expected = structuredClone(proposal.$defs[name]) as { properties?: { code?: { enum: string[] } } };
    if (name === "ErrorResponse") expected.properties!.code!.enum.push(...E6_ERROR_CODES);
    assert.deepEqual($defs[name], expected, name);
  }
});
