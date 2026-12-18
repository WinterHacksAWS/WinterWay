# M3 under owner decision D1 (all exposure UNKNOWN)

18 December 2026. D1 is recorded in `docs/decisions.md`. This page lists what
the decision blocks and why. Nothing here works around it.

## What the system does now

Checked by `tests/test_d1_all_unknown.py`:

- Every segment's exposure is `UNKNOWN`, explained by `NO_RULES_CONFIGURED`.
- Every trip is `INSUFFICIENT_DATA`, `model_pass` false. No metre is LOW,
  MODERATE, ELEVATED or HIGH.
- Access is judged separately; with no official records it is `UNKNOWN`,
  never `OPEN`.
- **The public API serves nothing**: `GET /v1/context` and `POST /v1/assess`
  refuse with `503 RULES_NOT_PUBLISHABLE`, in LIVE and in replay. PRD §7.1 says
  a release rule file must contain rules, and the loader enforces it, so a file
  with no rules can never be published.

## M3 requirements (PRD §16.2) and requirement register

| Requirement | State under D1 | Why |
|---|---|---|
| "Connect the approved rules" | **Blocked** | There are no approved rules, by decision. |
| C1 connected | Done mechanically | The evaluator runs and correctly returns `UNKNOWN`. |
| C2 timing, C3 official access | Done | Independent of exposure. No official feed exists, so access is `UNKNOWN`. |
| Coverage boundaries, traces | Done | Tested. |
| R05 day outlook (kilometres per tier per hour) | **Blocked twice** | The response shape is not approved, and every kilometre would be `UNKNOWN`. |
| R06 qualitative exposure rules | **Not met** | P0 requirement; D1 leaves it empty. |
| Tier distances, JRM (R09), R16 stay search on real data | **Cannot be shown** | Tested on fixtures only. On real data every distance is `UNKNOWN`, JRM has no failure to measure and R16 always returns `INSUFFICIENT_DATA`. |
| "At least one genuine end-to-end trip" | **Blocked** | A real trip runs privately but classifies nothing; the replay cannot be accepted without approved rules (PRD §6.4), and the public API refuses. |
| R14 replay demo, R07 map and strips (M4) | **Blocked downstream** | Nothing can be served publicly. |

**M3 is PARTIAL and cannot be completed under D1 as the PRD stands.**
Stages 1 to 7 complete; stage 8 partial (outlook response); stages 9, 10 and
11 blocked.

## What is not blocked

- D13 (one live forecast fetch from this PC) would still prove the live data
  path: freshness, coverage, past-departure refusal.
- Confirming the readings recorded per stage in `docs/decisions.md`.
- The outlook response shape can be approved and built; it would show
  `UNKNOWN` kilometres.
- Owner-gated infrastructure work outside M3 (M2's scheduled AWS run).

## How D1 could later be revisited

Only with new outcome evidence, such as official daily NH-5 road status for
several winters, including open days. The calibration protocol and the
ten-winter dataset are ready for it.

## Update: exception E2 implemented

An approved `EXPOSURE_NOT_ASSESSED` release can now serve timing and official
access with exposure withheld (`docs/decisions.md`, E2). It is **not public**:
`config/release_gates.json` stays closed until a public frontend shows the
disclosure and is tested (M4). It satisfies none of R05, R06, R09, R14, R16 or
the M3 exit; M3 stays PARTIAL.

