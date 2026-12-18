// The disclosure building block for the public frontend (M4), and the contract
// rules that stop an unassessed response from looking like an exposure result.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { Ajv2020 } from "ajv/dist/2020.js";
import type { AssessResponse } from "../src/contract/ww.v1.ts";
import { exposureDisclosure, isWithheld } from "../src/disclosure.ts";

const read = (path: string) => JSON.parse(readFileSync(new URL(`../../${path}`, import.meta.url), "utf8"));
const assessed: AssessResponse = read("tests/fixtures/two_segment.response.json");
const unassessed: AssessResponse = read("tests/fixtures/two_segment.not_assessed.response.json");

function isFixtureResponse(value: unknown): boolean {
  const { $defs } = read("contracts/ww.v1.schema.json");
  $defs.PublicMode.enum = ["TEST_FIXTURE"];
  const ajv = new Ajv2020({ strict: false, formats: { date: true } });
  return ajv.compile({ $defs, $ref: "#/$defs/AssessResponse" })(value) as boolean;
}

test("an unassessed response always yields its disclosure", () => {
  const text = exposureDisclosure(unassessed);
  assert.ok(text && text.startsWith("Winter exposure has not been assessed"));
  assert.equal(exposureDisclosure(assessed), null);
  assert.throws(() => exposureDisclosure({ ...unassessed, exposure_notice: null }));
  assert.throws(() => exposureDisclosure({ ...unassessed, exposure_notice: "  " }));
});

test("withheld values are null, never zero, and never a pass", () => {
  assert.ok(isFixtureResponse(unassessed));
  for (const field of ["distance_by_tier_m", "new_high_on_return_m", "unknown_pair_m", "jrm", "overrun_result", "adjustment"] as const) {
    assert.equal(unassessed[field], null, field);
    assert.ok(isWithheld(unassessed, field));
  }
  assert.equal(unassessed.model_pass, false);
  assert.ok(["INSUFFICIENT_DATA", "NOT_ADVISABLE_OFFICIAL"].includes(unassessed.status));
});

test("the contract refuses responses that mix the two modes", () => {
  assert.equal(isFixtureResponse({ ...assessed, exposure_assessment: "EXPOSURE_NOT_ASSESSED" }), false);
  assert.equal(isFixtureResponse({ ...unassessed, exposure_assessment: "ASSESSED" }), false);
  assert.equal(isFixtureResponse({ ...unassessed, unknown_pair_m: 0 }), false);
  assert.equal(isFixtureResponse({ ...unassessed, model_pass: true }), false);
});
