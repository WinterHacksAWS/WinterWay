# Implementation plan: weather levels and live data

> **Status, 20 December 2026: approved by the owner, then paused. Nothing here is built.** The owner chose to deploy the current `main` first.

> **Update, 17:30 IST the same day: part of step 1 and step 2 now exists on `main` (`e0a5a9a`), built separately.** It grades with **one** rule: Moderate when snowfall is forecast, otherwise Lower. `decisions.md` records that as E7. This plan has **three** approved rules: High (≤ 0 °C and ≥ 1.0 mm), Medium (snowfall) and Medium (≤ 0 °C). The two approvals differ, and the owner has to choose. Until then, the rules on `main` are the ones in force. Reuse the new website parts (`Banner.tsx`, `Changes.tsx`, `exposure.ts`) instead of building them again, and don't use the number E7 for anything else.

## How to resume

1. Read this file, [DATA_SOURCES](DATA_SOURCES.md), [RISK_RATING](RISK_RATING.md) (screens and wording) and [decisions](decisions.md).
2. Where this file and RISK_RATING differ, **this file wins**.
3. Start a branch from the latest `main`. Run the checks in "Verification" before changing anything.
4. Do the build steps in order, one at a time, with passing tests after each.
5. The owner commits and pushes. Every AWS deployment needs its own yes.

## Context

The live site grades nothing and shows "not assessed" on every trip. The owner wants ratings by stretch and time, a date and hour grid, and data that stays current. The owner's rule of 20 December: **values must be true to the best of our knowledge, never fabricated; if there is no value, say "No data".**

Outcome: every number on the site comes from a named, dated source, refreshes by itself, and turns into "No data" when it is missing or too old.

Work happens on `feat/risk-rating` (from `main` `c1d9aa2`). The owner does all commits and pushes. Team target is 20:30 IST today.

## Decisions already made

| Decision | Answer |
|---|---|
| Meaning of the colours | **Winter weather level**, not proven road danger. Replaces D1 and E2. Record as E7 |
| **High** | Temperature ≤ 0 °C **and** precipitation ≥ 1.0 mm in the hour |
| **Medium** | Snowfall > 0 cm, **or** temperature ≤ 0 °C |
| **Low** | Neither is forecast, and all required values are present |
| **No data** | Temperature, dew point or precipitation is missing or stale |
| Removed | The "2 °C and wet" rule, because 2 °C was our own judgement |
| Grid length | Left to me: 48 hours first, then 5 days as a separate step |
| Scope | Everything on the list, in the order below, with a cut line |

**Approving this plan also approves** showing the stored 22–24 January 2026 weather publicly, always labelled "Historical example". Deployments still need a separate yes each time.

## Data sources

See [DATA_SOURCES](DATA_SOURCES.md).

## Build steps

Each step ends with passing tests and a site that still works.

### 1. Weather levels
- `config/c1_ruleset.json`: three rules with reasons and falsifying observations, `release: RULES`. Add the hash to `config/approved_rulesets.json`.
- Reuse `backend/domain/c1.py`, `assess.py`, `trip.py`. Add an `overall_level` (High, No data, Medium, Low, in that order) to the contract, then `npm run generate`.
- Replace the "not assessed" notice with the new label in `frontend/src/disclosure.ts`, `Warnings.tsx`, `Journey.tsx`, `TripSheet.tsx`.
- Update tests that expect `UNKNOWN`. Keep a test that the rule-free release still works, using a fixture.
- Record E7 in `docs/decisions.md`. Correct `docs/RISK_RATING.md` (drop the 2 °C rule, rename, recompute the examples).

### 2. Page and storm example
- Headline, "where, when and why" cards, colours on `RoadMap.tsx` and `Strips.tsx`, with words and patterns as well as colour. Road access keeps its own line.
- Mark the replay `ACCEPTED` in its manifest, update `current.json`, and add "See a storm example" with a permanent label.

### 3. Date and hour grid
- `POST /v1/matrix`, using the existing `MatrixRequest` and one `Evaluator` per request (at most 15 legs for 24 trips). Route it in `backend/api/handler.py`, `lambda_entry.py` and `infra/template.yaml`.
- New grid component, one request per day. "Better plan" picks from these answers.

### 4. Official alerts (source A)
- New `backend/io/cap_alerts.py`: read identifiers from the feed, fetch each CAP record, refuse DTDs and oversized files, keep the raw XML.
- An alert applies when its status is `Actual`, it is not cancelled or replaced, its time overlaps the trip, and its polygon meets the road **or** its area or headline names Shimla. The headline matters: the 10 December heavy-snow alert names Shimla there but not in its area list.
- New job and `AlertIngestionFn` every 30 minutes, with its own role, S3 prefix, `ALERTS#` items and failure alarm. Reuse the retry code in `ingest.py` and the store pattern of `S3DynamoStore.for_area`.
- Separate `GET /v1/alerts`, shown as "Official weather alerts".

**--- Cut line for tonight. Steps 1 to 4 are the submission. Stop here if it is past 19:00 IST or anything is failing. ---**

### 5. Longer forecast and recent snow (source B)
- `config/weather.json`: `past_hours` 4 → 24, `forecast_hours` 50 → 122. `LIVE_HORIZON` in `backend/api/context.py`: 48 h → 120 h.
- First check that stored snapshots still load, and keep the any-route forecast settings unchanged.
- Mark days 3 to 5 "less certain".

### 6. Airport reading (C), then second forecast (D), then satellite snow (E)
- Information panels only, one at a time. D needs an exception to the PRD's one-model rule, recorded in `decisions.md`.

### 7. IMD (F)
- Starts when the owner has a key. Read the Highway Warning details and terms first.

## Deployment and submission

1. Owner commits and pushes; GitHub checks pass.
2. I show the change set, and deploy only after a yes. Pass `ScheduleState`, `AllowedOrigins` and `AlarmTopicArn` every time, or they reset.
3. Run one alert fetch, then check the live site signed out on desktop and phone.
4. Update `docs/SUBMISSION.md` and record the video. Keep the schedules on until judging ends.

## Risks

| Risk | Answer |
|---|---|
| The live site may be all green; tomorrow is mild and dry | Use the labelled January example. Never adjust rules for effect |
| Low after a storm could look like a clear road | Label it as weather only. Recent-snow notice in step 5 |
| Alert feed changes format or blocks AWS | Test from AWS early. Show "couldn't be checked" |
| SACHET's terms of use were not found | Credit NDMA, poll gently, read the terms before launch |
| Only 10 Lambda runs at once | Measure the grid on AWS before recording |
| Time | The cut line. After it, only fixes |

## Verification

- `python -m pytest`; `python -m scripts.rule_review` with no problems; `python -m scripts.check_package`.
- In `frontend/`: `npm test`, `npm run build`, `npm run test:e2e`.
- Each rule fires at its limit and not one step outside. Missing values give No data, never Low.
- Every grid cell equals `POST /v1/assess` for the same trip.
- Alert tests use saved real records: active, expired, replaced, wrong district, Shimla only in the headline, broken XML, feed down.
- On AWS: the page's fetch times match S3 and the logs, one unattended run of each schedule succeeds, and the grid's response time is recorded.
- The PRD checksum is unchanged.
