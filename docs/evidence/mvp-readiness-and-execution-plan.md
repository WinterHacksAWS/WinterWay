# MVP readiness and execution plan

> **Record of 18 December 2026.** Since then the AWS code and the fog camera were merged. The
> current plan is [NEXT_STEPS](../NEXT_STEPS.md). The acceptance criteria in section C still hold.

18 December 2026. What remains to deliver a working hackathon MVP under D1,
E2 and E3. Status of everything else:
[project status and PRD gap audit](project-status-and-prd-gap-audit.md).

## A. MVP objective

A traveller opens a public web page and, for a chosen date, departure time
and stay between Shimla and Narkanda, can:

1. see the real route on a map;
2. see when they will pass each stretch going out and coming back, and when
   they get home;
3. see the official road-access state for each stretch (today: "unverified",
   because no official source exists), clearly separate from exposure;
4. read, prominently and with every result, that **winter exposure has not
   been assessed** and nothing about snow, ice or safety may be inferred;
5. see honest loading, unavailable and error states.

Not in the MVP under D1: exposure tiers, the outbound/return exposure
comparison, stay reduction (R16), delays and JRM (R09), the day outlook (R05),
the matrix, and the historical replay.

## B. Capability inventory

| Capability | State |
|---|---|
| Route, terrain, weather and official-record loading | Complete (backend) |
| Round-trip timing per stretch | Complete (backend), hand-checked on real data |
| Official access logic | Complete (backend); no source connected |
| Not-assessed responses, disclosure, withheld fields | Complete (backend, contract, TS helper) |
| Context and assessment as Python functions | Complete; served locally over HTTP |
| Live forecast fetch | One manual fetch; **no scheduled ingestion** |
| Web UI, map | Built, local only |
| AWS deployment | Missing; not authorised |
| Exposure assessment | Externally blocked (no scientific basis, D1) |
| Official road data | Externally blocked (no public source) |
| Historical replay | Blocked (cannot be accepted without rules) |

## C. M4 — Public Core

| Workstream | Work | Acceptance |
|---|---|---|
| C1 HTTP API (P0), **built 18 December**; a contract code for unexpected errors awaits the owner | FastAPI app: `GET /v1/context?mode=LIVE`, `POST /v1/assess`, calling `context_public`/`assess_public`; map `ApiError` to `ErrorResponse`; map unexpected errors (including the not-assessed guard) to a generic error without detail leakage; CORS for local dev | Contract-valid responses; error codes as in the schema; tests through the HTTP client; replay returns `REPLAY_UNAVAILABLE` |
| C2 App shell (P0), **built** | React + Vite + TypeScript using the generated types | `npm run build` passes; typecheck clean |
| C3 Map (P0), **built** over OpenFreeMap (owner decision) | MapLibre with the 40 segments from `ContextResponse.segments` | Route drawn from served geometry, waypoints labelled; tile provider and its attribution chosen and documented (owner) |
| C4 Planner (P0), **built** | Date limited to `local_dates`, departure time, stay | Past and out-of-coverage choices impossible or shown as refused by the server |
| C5 Timing (P0), **built** | Outbound and return per stretch, arrival, return departure, home arrival, in IST | Values match the API exactly; IST labels including :30 |
| C6 Disclosure (P0), **built**, component and browser tests pass | `exposure_notice` shown prominently with every result; exposure shown only as "not assessed"; withheld values shown as "not available", never 0 | Component and end-to-end tests fail if the notice is missing or a withheld value renders as a number |
| C7 Official access (P0), **built** | Per-stretch access and evidence quality, labelled separately from exposure | `UNKNOWN` access reads "unverified"; a closure (test fixture) shows `NOT_ADVISABLE_OFFICIAL` |
| C8 States (P0), **built** | Loading, unavailable (503 codes), validation errors, stale context (`CONTEXT_CHANGED`), out-of-order responses | Each state reachable in tests; the latest request wins |
| C9 Responsive (P1), **built**, checked at 375 px and 1366 px | Phone and desktop | Readable at 375 px width |
| C10 End-to-end tests (P0), **built** (`frontend/e2e/`), on Windows and Linux | Browser tests against the local API with stored data | Run in CI or locally from a clean clone |
| C11 Gate (P0, owner) | After C6 and C10 pass, the owner decides whether to open `config/release_gates.json` | Recorded decision; until then the public API refuses |

## D. M5 — Priority extras

| Extra | Viable under E3? |
|---|---|
| Timing-only views (e.g. compare two departure times by arrival) | Yes, if the owner wants them; not a PRD item |
| A01 Departure × Stay Matrix | No: needs exposure rules |
| A06 Outlook tab (R05) | No: needs rules and an approved response shape |
| R16 stay comparison, R09 JRM | No |
| O02 printable summary, O03 polish | **Built 18 December.** The printed plan carries the notice, its print time and its versions |
| O01 turnaround what-if | Not built (P2, first to be cut) |

## E. M6 — Freeze and submit

State on 18 December: [test report](m6-test-report.md), [submission pack](../SUBMISSION.md).

- Full test suite on Windows and Linux, from a clean checkout (done in CI).
- Evidence of every shipped capability; missing tests reported as unrun.
- Screenshots (done) and the demo video (PRD §17.1, 2 min 45 s) showing the
  disclosure (script written, not recorded).
- AWS deployment and an actual scheduled ingestion run (R12, R15), if
  authorised; otherwise state plainly that it is not deployed.
- Fresh signed-out browser check of the public URL.
- Submission checklist (PRD §17.2).

## F. External dependencies

| Dependency | Purpose | Status | Owner | Cost | Credentials | Work continues without it? |
|---|---|---|---|---|---|---|
| Open-Meteo forecast | Live weather | Works (free, non-commercial) | Project | Free | None | Yes, using `data/live` |
| Map tiles | Base map | OpenFreeMap public instance (owner, 18 December) | Project | Free | None | Yes, route can render without tiles in dev |
| AWS account (`ap-southeast-2`) | Deployment, scheduled ingestion | Not authorised | Owner | Low, not zero | Owner's AWS credentials (never in the repo) | Yes, until M6 |
| Official NH-5 road status | R10 evidence, D1 revisit | None public | External | — | — | Yes, access stays "unverified" |
| Exposure science | R06 and everything after | Not available (D1) | External | — | — | Yes, under E2 |
| GitHub repository | Hosting the code | Integrated into `main`; see status below. | Owner | Free | Owner's GitHub account | Yes |

**Repository and Git integration — COMPLETE**

The official WinterWay GitHub repository already exists and the local development history has been integrated into its `main` branch.

- Repository: https://github.com/WinterHacksAWS/WinterWay
- Default branch: `main`
- Integration commit: `0d9385a`
- Original GitHub commit `6bc0531` preserved.
- All 22 cleaned local commits retained.
- Total reachable commits: 24.
- Feature branch deleted after integration.

No further repository creation or history integration is required. Future development and MVP execution should continue from `main`.

This Git integration milestone does not change the product's technical readiness. The E3 scope exception, deferred requirements, and closed public release gate remain in force. M4 must still implement and test the prominent `EXPOSURE_NOT_ASSESSED` disclosure before public release.

## G. Owner approvals still needed

1. ~~Map tile provider and attribution.~~ Decided: OpenFreeMap.
2. Opening the public release gate after M4's disclosure tests pass.
3. AWS authorisation (resources, budget, account) for M6.
4. Whether to submit with exposure not assessed, and how the demo states it.
5. Outlook response shape, only if R05 is revisited.
6. Confirming the stage 3 and 5–8 readings (left unconfirmed under E3).
7. Updating `CLAUDE.md` §8.

## H. Priorities

| Priority | Items |
|---|---|
| P0 | HTTP API, app shell, map with route, planner, timing, disclosure, official access, states, end-to-end tests |
| P1 | Responsive layout, AWS deployment and scheduled ingestion, demo video |
| P2 | Printable summary, visual polish |
| OUT OF MVP | Exposure tiers, R16, R09, R05, matrix, replay demo, any threshold |

## I. Execution roadmap

| Step | Depends on | Exit criterion |
|---|---|---|
| 1 HTTP API (C1) | — | Contract tests pass through HTTP |
| 2 App shell + map (C2, C3) | 1, tile decision | Route renders from the API |
| 3 Planner + timing (C4, C5) | 2 | A trip shows correct times |
| 4 Disclosure + access + states (C6–C8) | 3 | Disclosure and error tests pass |
| 5 End-to-end tests (C10), responsive (C9) | 4 | Green from a clean clone |
| 6 Owner gate decision (C11) | 5 | Recorded |
| 7 AWS (if authorised): SAM, Lambda, S3, Scheduler, Amplify | 6, approval | Public URL works signed out; one real scheduled run |
| 8 Freeze and submit (M6) | 7 or a recorded decision not to deploy | Submission checklist complete |

## J. Risks

| Risk | Kind | Mitigation |
|---|---|---|
| The demo reads as a safety tool | Scientific | Prominent disclosure, tested; no tiers |
| Judges expect exposure results | Delivery | State D1 openly; show the evidence trail |
| No AWS authorisation in time | Delivery | Local demo with stored data; say it is not deployed |
| Stale live data in the demo | Data | Freshness labels; one approved fetch close to recording |
| Free API terms (non-commercial) | Legal | Keep the project non-commercial; attribute Open-Meteo |
| Linux differences in Lambda | Technical | Tests pass on Linux in CI; Lambda itself is untested |
| Secrets committed by mistake | Security | `.gitignore` covers `.env*`, keys; review staged files |
| Response ordering bugs in the UI | Integration | C8 tests with reversed responses (T21) |
