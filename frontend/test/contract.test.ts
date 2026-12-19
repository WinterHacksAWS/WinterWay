// Proves the TypeScript client reads the same contract the Python engine writes.
// The golden files are produced by Python (python -m tests.update_golden).
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { Ajv2020 } from "ajv/dist/2020.js";
import type { AssessRequest, AssessResponse } from "../src/contract/ww.v1.ts";
import "./solar-proposal.test.ts"; // Runs with npm test.
import "./daylight.test.ts";
import "./disclosure.test.ts"; // Runs with npm test.

type Fixture<T> = Omit<T, "mode"> & { mode: "TEST_FIXTURE" };

const read = (path: string) =>
  JSON.parse(readFileSync(new URL(`../../${path}`, import.meta.url), "utf8"));

const request: unknown = read("tests/fixtures/two_segment.request.json");
const response: unknown = read("tests/fixtures/two_segment.response.json");

function validatorFor<T>(definition: string, modes?: string[]) {
  const { $defs } = read("contracts/ww.v1.schema.json");
  if (modes) $defs.PublicMode.enum = modes;
  const ajv = new Ajv2020({ strict: false, formats: { date: true } });
  return ajv.compile<T>({ $defs, $ref: `#/$defs/${definition}` });
}

test("the Python response satisfies the contract and the generated types", () => {
  const isResponse = validatorFor<Fixture<AssessResponse>>("AssessResponse", ["TEST_FIXTURE"]);
  assert.ok(isResponse(response), JSON.stringify(isResponse.errors));

  assert.equal(response.status, "HIGH_EXPOSURE");
  assert.equal(response.exposure_assessment, "ASSESSED");
  assert.equal(response.exposure_notice, null);
  assert.equal(response.jrm?.state, "INFEASIBLE_AT_BASELINE");
  assert.equal(response.adjustment?.candidate?.stay_minutes, 105);
  assert.equal(response.adjustment?.overrun_result?.status, "HIGH_EXPOSURE");
  assert.equal(response.adjustment?.earlier_option?.stay_minutes, 90);
  assert.equal(response.adjustment?.earlier_option?.overrun_model_pass, true);
  assert.equal(response.access_summary, "UNKNOWN");

  const stretch = response.segment_pairs.find((p) => p.segment_id === response.comparison_segment_id);
  assert.equal(stretch?.outbound_tier, "LOW");
  assert.equal(stretch?.return_tier, "HIGH");
});

test("the public contract rejects fixture requests and responses", () => {
  assert.equal(validatorFor<AssessRequest>("AssessRequest")(request), false);
  assert.equal(validatorFor<AssessResponse>("AssessResponse")(response), false);
  const isFixture = validatorFor<Fixture<AssessRequest>>("AssessRequest", ["TEST_FIXTURE"]);
  assert.ok(isFixture(request), JSON.stringify(isFixture.errors));
});
