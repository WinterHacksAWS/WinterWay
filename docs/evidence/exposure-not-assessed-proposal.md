# Proposal: the EXPOSURE_NOT_ASSESSED public mode

**Status: approved by the owner and implemented, 18 December 2026 (exception E2 in `docs/decisions.md`). Public release gate closed.**
The owner approved option B in principle with nine conditions; this page shows
the exact contract, rules-file and behaviour changes, the tests, and the PRD
requirements that stay unmet. The Master PRD is not edited.

## 1. Why a change is needed at all

Today, with no approved rules, every public request is refused
(`503 RULES_NOT_PUBLISHABLE`). Under the empty rules the private engine
already gives `UNKNOWN` everywhere and `INSUFFICIENT_DATA`, but it also returns
fields that would look like results if served:

| Field today | Value | Problem against the conditions |
|---|---|---|
| `distance_by_tier_m` | LOW 0, …, UNKNOWN 60,640 m | Exposure distances presented as numbers (condition 6) |
| `new_high_on_return_m` | 0.0 | Reads as "no new HIGH on return" (conditions 2, 6) |
| `delay_cases`, `jrm` | statuses per delay, margin null | Resilience analysis that cannot exist (condition 6) |
| `overrun_result`, `adjustment` | `INSUFFICIENT_DATA`, `OUTBOUND_UNRESOLVED` | A stay analysis with a misleading reason (condition 6) |
| `warnings` | `DATA_MISSING` per leg | Does not say exposure was not assessed (condition 5) |
| `critical_segment` | `r1.s001`, `DATA_MISSING` | Points at an arbitrary segment |

## 2. Rules file (`config/c1_ruleset.json`) and loader

New required field `release`:

```json
"release": "DRAFT" | "EXPOSURE_NOT_ASSESSED" | "RULES"
```

| `release` | `publishable` | Rules | Loader accepts when |
|---|---|---|---|
| `DRAFT` | false | any | always (today's file) |
| `EXPOSURE_NOT_ASSESSED` | true | **must be empty** | `approval` names the owner and a date, and the file's SHA-256 is in `config/approved_rulesets.json` |
| `RULES` | true | at least one | as today (rationale, falsifier, approval, hash) |

A file with `release: EXPOSURE_NOT_ASSESSED` and any rule is refused, so the
exception can never carry a rule. `Ruleset` gains `exposure_assessment`
(`ASSESSED` for `RULES`, `EXPOSURE_NOT_ASSESSED` otherwise). Approval is your
act: you approve the file's exact bytes, and its hash goes on the list.

## 3. Contract changes (`contracts/ww.v1.schema.json`)

Schema name stays `ww.v1` (no external client exists; your call, as in D11).

**New definitions**

```json
"ExposureAssessment": {
  "description": "ASSESSED: approved exposure rules ran. EXPOSURE_NOT_ASSESSED: owner exception to PRD 7.1 of 18 December 2026; no exposure rule exists, every exposure value is UNKNOWN or withheld.",
  "enum": ["ASSESSED", "EXPOSURE_NOT_ASSESSED"]
},
"WithheldField": {
  "description": "A response field left null or empty because exposure was not assessed.",
  "enum": ["distance_by_tier_m", "contiguous_ranges", "new_high_on_return_m", "unknown_pair_m",
           "delay_cases", "jrm", "overrun_result", "adjustment"]
}
```

**Changed enum:** `WarningCode` gains `"EXPOSURE_NOT_ASSESSED"` (one per leg,
`distance_m` = the leg's length).

**`ContextResponse`**, two new required properties:

```json
"exposure_assessment": {"$ref": "#/$defs/ExposureAssessment"},
"exposure_notice": {"type": ["string", "null"]}
```

with: if `EXPOSURE_NOT_ASSESSED` then `exposure_notice` is a non-empty string
and `capabilities.outlook` is false; if `ASSESSED` then `exposure_notice` is
null.

**`AssessResponse`**, three new required properties:

```json
"exposure_assessment": {"$ref": "#/$defs/ExposureAssessment"},
"exposure_notice": {"type": ["string", "null"]},
"withheld_fields": {"type": "array", "uniqueItems": true, "items": {"$ref": "#/$defs/WithheldField"}}
```

and these become nullable (`anyOf [existing, null]`): `distance_by_tier_m`,
`new_high_on_return_m`, `unknown_pair_m`, `jrm`, `overrun_result`,
`adjustment`.

**Conditional rules in the schema**

If `exposure_assessment` is `EXPOSURE_NOT_ASSESSED`:

| Field | Must be |
|---|---|
| `status` | `NOT_ADVISABLE_OFFICIAL` or `INSUFFICIENT_DATA` |
| `model_pass`, `complete` | false |
| `distance_by_tier_m`, `new_high_on_return_m`, `unknown_pair_m`, `jrm`, `overrun_result`, `adjustment`, `comparison_segment_id` | null |
| `delay_cases`, `contiguous_ranges` | empty |
| `withheld_fields` | all eight names |
| `exposure_notice` | non-empty |
| every traversal's `exposure_tier`, both legs | `UNKNOWN` |
| every segment pair | both tiers `UNKNOWN`, `new_high_on_return` false |
| `critical_segment` | null, or an official issue (`OFFICIAL_BLOCK`, `RESTRICTION_UNRESOLVED`) |

If `ASSESSED`: `exposure_notice` null, `withheld_fields` empty, and the six
nullable fields non-null, exactly as today.

**Unchanged:** `outbound`/`return` timing (entry, passage, exit, arrival,
home arrival), `segment_pairs` passage times, `official_records`,
`blocking_record_ids`, `access_summary`, traversal `accessibility` and
`evidence_quality`, `traces` (effect `UNKNOWN`, no threshold tests), errors.
Access `UNKNOWN` (no official evidence) and exposure `UNKNOWN` (not assessed)
stay in different fields with different reasons.

**Proposed notice text** (you may change it):
"Winter exposure has not been assessed. WinterWay has no approved exposure
rules, so it says nothing about snow, ice or whether the road is safe. Journey
times and official road access are shown separately."

## 4. Engine behaviour in this mode

- C1 is still run, with the empty rules, so traces show why each segment is
  `UNKNOWN`. Nothing in C1 changes.
- The trip status keeps PRD §8.2 precedence with exposure removed: a verified
  official block gives `NOT_ADVISABLE_OFFICIAL`; anything else gives
  `INSUFFICIENT_DATA`. Never `HIGH_EXPOSURE` or a model pass.
- Delay cases, JRM, the overrun check and the stay search are **not run**;
  their fields are withheld.
- `missing` keeps genuine data gaps; the per-segment `NO_RULES_CONFIGURED`
  entries move to the traces only, replaced by the notice.
- `source_limitations` starts with the notice.
- LIVE context: served when the approved `EXPOSURE_NOT_ASSESSED` file is
  packaged. HISTORICAL_REPLAY: see section 6.

## 5. Tests to add (condition 8)

| Test | Mode |
|---|---|
| Not-assessed file with a rule is refused; without approval or hash refused | loader |
| Response validates against the schema; every conditional holds | LIVE, replay |
| Every traversal and pair `UNKNOWN`; no metre of any tier; no LOW; `model_pass` false | LIVE, replay |
| Withheld fields null or empty; `withheld_fields` lists all eight | LIVE, replay |
| No official records: access `UNKNOWN`, `ACCESS_UNVERIFIED` warning present, exposure notice present, both distinct | LIVE, replay |
| Verified official closure: status `NOT_ADVISABLE_OFFICIAL`, blocking IDs and critical segment official; still no exposure values | LIVE (test-only notice in a temporary folder), replay (simulated, labelled) |
| Official records unreadable: `ROUTE_UNAVAILABLE` as today | LIVE |
| Draft file still refuses with `RULES_NOT_PUBLISHABLE` | LIVE, replay |
| An `ASSESSED` ruleset (test rules) still produces today's full response | LIVE |
| Context response carries the mode and notice; outlook capability false | LIVE, replay |
| Frontend: generated types match; a type test that the notice and withheld fields exist | TypeScript |

The frontend has no user interface yet (M4). Condition 5 for the frontend is
met at contract level now; the visible disclosure becomes an M4 requirement,
recorded in the M4 checklist.

## 6. Questions this raises for you

1. **Replay in this mode.** A public replay must be `ACCEPTED`, and PRD §6.4
   accepts a replay only after approved rules run on it. So under this
   exception the replay would still answer `503 REPLAY_UNAVAILABLE`, and the
   replay-mode tests would run through the private path. Extending the
   exception to serve the unaccepted replay, labelled `CANDIDATE`, is a second
   PRD exception. **Recommendation: do not extend it now.**
2. **Approving the release file.** After implementation you approve the exact
   `EXPOSURE_NOT_ASSESSED` file; its hash is then listed.
3. **Schema name** `ww.v1` kept (recommended).

## 7. PRD requirements that stay unmet

The exception changes what is served, not what is satisfied.

| Requirement | Why unmet |
|---|---|
| R06, T06: qualitative exposure rules | D1: no rules |
| R05, T05: corridor day outlook | Shape not approved; every kilometre would be `UNKNOWN` |
| §5.3 tier distances, paired strips by tier | Withheld |
| R09, T09: initial delays and JRM | Withheld |
| R16, T15–T16: stay comparison and overrun test | Withheld |
| R14, T17: replay demo | Replay cannot be accepted without rules |
| R07: map and journey strips | M4 not started; their exposure layer would be empty |
| R10 in practice | Built and tested, but no official source is connected, so access is always `UNKNOWN` in LIVE |
| R12, R15, M2 exit: AWS deployment and scheduled ingestion | Deferred by you |
| M3 exit (§16.2): approved rules and a genuine end-to-end trip | D1; **M3 stays PARTIAL** |

## 8. How the exception is recorded

A new section in `docs/decisions.md`, "Owner exceptions to the frozen PRD",
listing: the calibration exception (already approved) and this one, with the
§7.1 sentence it departs from, the nine conditions, and the fact that it does
not constitute M3 acceptance. The PRD file stays byte-identical.
