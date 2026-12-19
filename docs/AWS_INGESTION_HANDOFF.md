# AWS forecast ingestion: handoff

**Date:** 19 December 2026 · **Tasks 1–3:** merged into `main` through PR #1 (merge commit `09d4316`; CI passed on Linux and Windows, Python 3.13 and 3.14) · **Task 4:** committed directly on `main` as five commits after `09d4316` (developed on the local branch `feat/aws-sam-infrastructure`), validated and built locally, **not deployed**
**Git status verified** on 19 Dec 2026 with `git fetch`, `git log origin/main` and the GitHub checks API. The earlier branches `feat/forecast-ingestion-local` (merged) and `feat/aws-lambda-adapters` (empty, local only) hold no unmerged work.
**PRD:** Master PRD 3.0, §6.1, §10, §10.1, §10.2, §11.3 · **Requirements:** R03, R12, R15 · **Acceptance:** T18
**Related:** [WINTERWAY_IMPLEMENTATION_AUDIT.md](WINTERWAY_IMPLEMENTATION_AUDIT.md) (Tasks 1–5 are defined in its §11)

**Start here if you are new:** [AWS_TEAM_HANDOVER.md](AWS_TEAM_HANDOVER.md) summarises Tasks 1–4, what is not done, the continuation plan and the open decisions. This document is the detailed design.

This document is for whoever continues the AWS work. Each section marks what is **IMPLEMENTED** (built and tested locally) and what is **PROPOSED** (a design for later, not built).

---

## 0. Handover summary (read this first)

- **Built (IMPLEMENTED):**
  - `backend/jobs/ingest.py` (`ingest()`) is the complete ForecastIngestionFn business logic.
  - `backend/io/store.py` holds the storage interface (`IngestionStore`) and an in-memory implementation (`MemoryStore`).
  - `tests/test_ingest.py` has 39 tests, covering every T18 case.
- **Built in Task 3 (IMPLEMENTED, tested against moto, not deployed). Details in §16:**
  - `backend/io/aws_store.py` has `S3DynamoStore`, the AWS `IngestionStore`.
  - `backend/jobs/handler.py` has `lambda_handler`, the ForecastIngestionFn entry point.
  - `backend/api/lambda_entry.py` has `lambda_handler`, the CoreApiFn entry point for HTTP API v2.
  - There are 85 new tests. The full suite gives 2,033 passed, 1 skipped.
- **Built in Task 4 (IMPLEMENTED: validated and built locally, NOT deployed). Details in §17:**
  - `infra/template.yaml` defines the bucket, table, both functions, HTTP API, schedule (disabled), log groups, metric filters and IAM roles.
  - `scripts/build_lambda.py` stages the Lambda bundle: the package, the four static data folders and no `data/live`.
  - `infra/README.md` covers build, deploy, schedule, rollback, cleanup and cost.
  - There are 61 new tests. The full suite gives 2,094 passed, 1 skipped.
- **AWS:** none of this needs AWS, credentials or the network to run or test (except pip downloads). Nothing has been deployed, and no AWS resource was accessed or created.
- **What comes next:** deployment, once the owner approves (§17.9), then real health (Task 5). Neither the business logic nor the adapters need to change. *Update, 19 December: Task 5 is done in `lambda_entry.py`, not yet deployed. Passages below that call it unbuilt describe the earlier state; see [the approach](evidence/t5-live-status-approach.md).*
- **Layout:** the object layout and pointer are **byte-compatible with the existing `data/live/` folder and `current.json`**. This is tested. The API can download the active snapshot to `/tmp` and reuse the existing context loader unchanged.
- **Before deploying, decide:** see §15. Task 3 implemented the recommended defaults (marked *Implemented default* there); the owner still has to confirm them.

---

## 1. What was done

### Task 1: local environment and baseline (IMPLEMENTED)

| Item | Value |
|---|---|
| Python | 3.13.5, from the existing Anaconda base interpreter. No new interpreter was installed. |
| Virtual environment | `.venv/` at the repository root (ignored by `.gitignore`), created with `python -m venv` |
| Python packages | `pip install -e ".[dev,gis]"`: exactly the pinned versions in `pyproject.toml` |
| Node / npm | v22.20.0 / 10.9.3 (existing). `npm ci` reports a non-fatal engine warning: `jsdom@31.3.0` asks for Node ≥ 22.22.2. Every frontend test still passed. CI uses Node 24. Upgrading Node locally is recommended but was not done. |
| Browser for e2e | Microsoft Edge (Playwright's `msedge` channel on Windows). No browser download was needed. |
| Git | 2.47.1, new branch `feat/forecast-ingestion-local` |

**Baseline before any change, on `main` @ `8a36cdc`:**

| Command | Result | Compared with the documented baseline |
|---|---|---|
| `python -m pytest` | **1,909 passed, 1 skipped** | Identical to CI and `docs/evidence/m6-test-report.md`. The skip needs raw terrain tiles that are not in the repository. |
| `npm test` (generated-type check, typecheck, contract, components) | **9 + 22 passed** | Identical |
| `npm run test:e2e` | **32 passed, 2 skipped** | Identical. The skips are the screenshot generator, which runs only with `SCREENSHOTS=1`. |
| `python -m scripts.check_package` | Package starts: 28 modules, 38 files | Identical |

No discrepancies were found, so nothing needed investigating.

### Task 2: forecast ingestion (IMPLEMENTED)

| File | Status | Purpose |
|---|---|---|
| `backend/io/store.py` | new | `IngestionStore` protocol, `Pointer`, `AttemptStatus`, `is_newer()`, `MemoryStore`, `StoreError`, `ObjectConflict` |
| `backend/jobs/ingest.py` | new | `ingest()`, `slot_id()`, `http_fetch()`, `fetch_with_retries()`, `parse_model_runs()`, `verify_stored()`, `live_health()`, `points_from_route()` |
| `tests/test_ingest.py` | new | 39 tests (T18 and more) |
| `docs/AWS_INGESTION_HANDOFF.md` | new | This document |

No existing file was modified. `backend/domain/**`, contracts, rules, release gates, pinned data, golden fixtures and the frontend are untouched. `pyproject.toml` already lists `backend.jobs`, so the new modules ship in the wheel automatically: the package check now shows 30 modules and 40 files.

**After the change:** `python -m pytest` gives **1,948 passed, 1 skipped** (1,909 plus 39 new), and `scripts.check_package` passes.

---

## 2. Ingestion architecture and execution flow (IMPLEMENTED)

```
EventBridge Scheduler (defined in Task 4, every 3 h, disabled; not deployed)
        │  {"scheduled_time": "<aws.scheduler.scheduled-time>"}
        ▼
Lambda handler (IMPLEMENTED, Task 3) ── builds S3DynamoStore, reads points, calls ↓
        ▼
backend/jobs/ingest.py::ingest(store, points, scheduled=..., invocation_id=aws_request_id)   (IMPLEMENTED)
   1  slot_id(scheduled)            → "2026-12-19T03:00:00Z" (time floored to the 3 h cadence)
      invocation_id                 → Lambda request id (or a uuid4)
      correlation_id                → "ingest-20261219T030000Z-<first 12 of invocation id>"
   2  store.read_pointer()          → if pointer.slot_id >= slot: DUPLICATE_SLOT / SUPERSEDED, no provider call
   3  store.record_attempt(IN_PROGRESS)
   4  fetch_with_retries(forecast URL)          one five-point batch (request_url from open_meteo.py)
      fetch_with_retries(2 model-run metadata URLs)
   5  build_manifest(body, points, fetched, runs)   existing validation: normalise, hours, run times
   6  store.put_object_if_absent(live/<folder>/payload.json)
      store.put_object_if_absent(live/<folder>/manifest.json)      ← written LAST (commit marker)
   7  verify_stored(): read both back, check checksums, rebuild and compare the manifest
   8  store.publish_pointer_if_newer(Pointer)  one conditional write
   9  store.record_attempt(SUCCEEDED | FAILED, error_code)
        ▼
IngestionResult(outcome, slot_id, invocation_id, correlation_id, snapshot_id, error_code, provider_calls, pointer)
```

**Outcomes:**

| Outcome | Meaning | Pointer changed? | Status written |
|---|---|---|---|
| `PUBLISHED` | A new snapshot was stored and made active | yes | `SUCCEEDED` |
| `DUPLICATE_SLOT` | This slot is already active: a retry, a duplicate delivery, or a lost race within the same slot | no | none if stopped early; `SUCCEEDED` if it lost a race |
| `SUPERSEDED` | A later slot is already active | no | none if stopped early |
| `FAILED` | Nothing was published. `error_code` gives the reason. | no | `FAILED` |

**Reused, not rewritten:**
- `open_meteo.request_url` and `normalise` (through `snapshot.build_manifest`)
- `snapshot.build_manifest` and `oldest_run_start`
- `open_meteo.coverage`
- `domain.freshness.live_freshness` (for health)
- `config/weather.json`

Two small pieces are deliberately repeated, because `scripts/` is **not** in the deployed package and cannot be imported from Lambda:
- `parse_model_runs()` has the same fields as `scripts/probe_weather.py::run_times`.
- `http_fetch()` follows the same bounded-retry idea as `scripts/common.py::fetch`, but with Lambda-sized waits.

`scripts/live_check.py::fetch_once` is a filesystem script. Its logic is reproduced step for step by `ingest()`. `points_from_route()` is the same point lookup it uses.

**What ingestion does not do:** it stores weather only. It never classifies exposure. D1 and the `EXPOSURE_NOT_ASSESSED` release are unaffected. The test `test_assessment_never_calls_the_weather_provider` still asserts `INSUFFICIENT_DATA`.

---

## 3. The storage interface (IMPLEMENTED)

`backend/io/store.py::IngestionStore` is a `typing.Protocol`, so an implementation only needs these methods. It does not have to inherit anything.

| Method | Contract | AWS call (IMPLEMENTED in Task 3, §16.2) |
|---|---|---|
| `put_object_if_absent(key, data) -> bool` | Immutable write. Returns True if written, False if identical bytes were already there. Raises `ObjectConflict` if different bytes are there. Never overwrites. | S3 `PutObject` with `IfNoneMatch="*"`. On `412 PreconditionFailed`, `GetObject` and compare bytes. |
| `get_object(key) -> bytes \| None` | Read back, or None if absent | S3 `GetObject`; `NoSuchKey` → None |
| `read_pointer() -> Pointer \| None` | Consistent read of the active pointer | DynamoDB `GetItem(ConsistentRead=True)` on `pk = "LIVE#POINTER"` |
| `publish_pointer_if_newer(pointer) -> bool` | **Atomic** conditional replace. The condition is `store.is_newer()`. False means refused. | DynamoDB `PutItem` with the conditions in §7. `ConditionalCheckFailedException` → False. |
| `read_status() -> AttemptStatus \| None` | Latest attempt | DynamoDB `GetItem(ConsistentRead=True)` on `pk = "LIVE#ATTEMPT"` |
| `record_attempt(status) -> bool` | Write unless a *later* slot is already recorded. The same slot may update (IN_PROGRESS → FAILED/SUCCEEDED, or a retry). | DynamoDB `PutItem`, condition `attribute_not_exists(pk) OR slot_id <= :slot` |

Errors raise `StoreError(code)` with a short, safe code. The job turns that into `FAILED` with that code. If writing the **status** fails, publication still goes ahead (tested), because the pointer is the source of truth.

**Data records (IMPLEMENTED, frozen dataclasses):**
- `Pointer`: `folder`, `manifest_sha256`, `slot_id`, `snapshot_id`, `model_id`, `fetched_utc`, `model_run_started_utc`, `coverage_start_utc`, `coverage_end_utc`, `invocation_id`, `correlation_id`, `published_utc`. `as_current_json()` returns exactly the two fields `data/live/current.json` holds. `as_item()` returns all fields for DynamoDB.
- `AttemptStatus`: `slot_id`, `status` (`IN_PROGRESS` | `SUCCEEDED` | `FAILED`, the contract's `last_attempt_status` values), `attempt_utc`, `invocation_id`, `correlation_id`, `error_code`, `snapshot_id`.

## 4. Local fake storage (IMPLEMENTED)

`MemoryStore` is a dict-backed store guarded by one `threading.Lock`, so every method is atomic within a process. That is the property DynamoDB conditional writes give across processes. Test helpers that are not part of the interface:
- `MemoryStore(fail_on_put={n})`: the n-th object write raises `StoreError("OBJECT_WRITE_FAILED")`, which simulates an interrupted upload.
- `keys()`, `corrupt(key, data)`, and the `pointer_writes` counter.

It is not safe across processes. That does not matter for tests, and AWS replaces it.

## 5. S3 and DynamoDB mapping (IMPLEMENTED in Task 3, §16.2; not deployed)

| Data | Store | Why |
|---|---|---|
| Forecast payload (raw provider bytes) and manifest | S3, private bucket, immutable keys | PRD §10: "private immutable … forecast bundles" |
| Active pointer (last valid published snapshot) | DynamoDB item `LIVE#POINTER` | Conditional, consistent, atomic (PRD §10.1 step 2) |
| Last attempt status | DynamoDB item `LIVE#ATTEMPT` | Tracked separately from the successful context (PRD §10.1) |
| Replay assets | S3 under `replay/` (later) | Never read by ingestion or `live_health` |

## 6. Snapshot object-key structure (IMPLEMENTED; S3 bucket defined in Task 4, not deployed)

```
live/<snapshot_id>/<fetched_utc with ':' removed>/payload.json
live/<snapshot_id>/<fetched_utc with ':' removed>/manifest.json

e.g. live/gfs_global-20261218T11Z-d56f89d1d4df/2026-12-18T152514Z/manifest.json
```

- `snapshot_id` names the **content** (`open_meteo.snapshot_id`). Identical data refetched later keeps its name, and only the fetch-time folder differs (tested). Refetching therefore never looks like a newer model issue.
- The folder is exactly what `snapshot.write_snapshot` produces, and the manifest bytes are identical to what it writes (tested). An S3 prefix synced to a local folder plus `current.json` loads with `backend.io.snapshot.current_snapshot` (tested in `test_the_published_snapshot_loads_through_the_existing_context_code`).
- The constant is `ingest.LIVE_PREFIX = "live"`.

## 7. DynamoDB pointer and status items (IMPLEMENTED in Task 3 code and the Task 4 table; not deployed)

Table `WinterWayMeta`: on-demand billing, partition key `pk` (String), no sort key, point-in-time recovery optional.

```jsonc
// pk = "LIVE#POINTER"   (attributes = Pointer.as_item())
{ "pk": "LIVE#POINTER", "folder": "gfs_global-…/2026-12-19T044109Z", "manifest_sha256": "…64 hex…",
  "slot_id": "2026-12-19T03:00:00Z", "snapshot_id": "gfs_global-20261219T00Z-…", "model_id": "gfs_global",
  "fetched_utc": "2026-12-19T04:41:09Z", "model_run_started_utc": "2026-12-18T18:00:00Z",
  "coverage_start_utc": "…", "coverage_end_utc": "…", "invocation_id": "…", "correlation_id": "ingest-…",
  "published_utc": "…" }

// pk = "LIVE#ATTEMPT"   (attributes = AttemptStatus.as_item())
{ "pk": "LIVE#ATTEMPT", "slot_id": "2026-12-19T06:00:00Z", "status": "FAILED", "attempt_utc": "…",
  "invocation_id": "…", "correlation_id": "ingest-…", "error_code": "PROVIDER_HTTP_ERROR", "snapshot_id": null }
```

**Pointer condition.** This must equal `store.is_newer()`. Choose the variant by whether the new pointer's run is known. All timestamps are ISO-8601 `…Z` strings, so string comparison is time order.

```
# new model_run_started_utc is known
attribute_not_exists(pk) OR (slot_id < :slot AND (attribute_not_exists(model_run_started_utc)
    OR attribute_type(model_run_started_utc, :null_type) OR model_run_started_utc <= :run))
#   :slot = new slot_id, :run = new model_run_started_utc, :null_type = "NULL"

# new model_run_started_utc is null
attribute_not_exists(pk) OR slot_id < :slot
```

**Attempt condition:** `attribute_not_exists(pk) OR slot_id <= :slot`.

## 8. Idempotency and conditional publication (IMPLEMENTED)

| Situation | What happens | Test |
|---|---|---|
| The same slot runs again after success (scheduler or Lambda retry, duplicate delivery) | Early check: `DUPLICATE_SLOT`, **0 provider calls**, nothing written | `test_a_duplicate_slot_is_a_no_op_and_calls_no_provider` |
| An older slot arrives after a newer one published | Early check: `SUPERSEDED`, 0 calls, no status written | `test_an_older_late_run_cannot_replace_a_newer_pointer` |
| An older slot passes the early check, then a newer one publishes mid-run | The conditional write refuses it: `SUPERSEDED`, pointer unchanged | `test_an_older_run_that_loses_the_race_mid_flight_changes_nothing` |
| 8 concurrent invocations of one slot | Exactly one `PUBLISHED`, 7 `DUPLICATE_SLOT`, one pointer write | `test_concurrent_invocations_of_one_slot_publish_exactly_once` |
| 6 slots racing in reverse order | The final pointer is the newest slot | `test_concurrent_invocations_of_different_slots_leave_the_newest` |
| A newer slot carries an older model run | `FAILED` with `MODEL_RUN_REGRESSED`; the pointer is kept | `test_a_model_run_going_backwards_is_refused_and_the_pointer_kept` |
| A slot failed earlier | It may run again and publish (PRD §10.1: "A retry of an unsuccessful slot can succeed") | `test_a_failed_slot_can_be_retried_and_then_succeeds` |
| The same key already holds different bytes | `FAILED` with `OBJECT_CONFLICT`; never overwritten | `test_an_existing_key_with_different_bytes_is_never_overwritten` |

A partially written snapshot cannot become active for three reasons:
1. The manifest is written after the payload.
2. Both are read back and re-validated (`verify_stored`).
3. Only then is the pointer written.

See `test_an_interrupted_write_never_becomes_active` (failing on the 1st and on the 2nd write) and `test_a_snapshot_that_does_not_read_back_intact_is_not_published`. Orphaned objects can remain, but nothing references them. See §15 for clean-up.

**Mutation check.** I deliberately broke each guard: the pointer condition, the early check, the degraded state, read-back verification and the retry limit. The suite caught every one, and the code was then restored byte for byte.

## 9. Failures and retries (IMPLEMENTED)

- **Bounded retries:** at most `attempts` calls per provider URL (default `DEFAULT_ATTEMPTS = 3`), with waits of `BACKOFF_SECONDS = (2, 8)` seconds and a 30 s socket timeout per call. `sleep` and `fetch` are injectable, so tests take no real time.
- **Retried:** network errors and timeouts (`PROVIDER_UNREACHABLE`), HTTP 5xx and 429 (`PROVIDER_HTTP_ERROR`, transient).
- **Not retried:** HTTP 4xx other than 429, and any validation failure (`WeatherError`). A wrong shape is deterministic.
- **Error codes recorded:**
  - From `WeatherError`: `MALFORMED`, `PROVIDER_ERROR`, `WRONG_LOCATION_COUNT`, `WRONG_PERIOD`, `WRONG_UNITS`, `GRID_TOO_FAR`, `NO_COMMON_COVERAGE`, `BAD_TIMES`, and the rest.
  - From the job: `RUN_METADATA_UNREADABLE`, `OBJECT_WRITE_FAILED`, `OBJECT_CONFLICT`, `SNAPSHOT_VERIFY_FAILED`, `MODEL_RUN_REGRESSED`, `INTERNAL_ERROR`.

  Only the code is stored and logged. Provider text and exception messages are never stored or logged as the reason (tested).
- **Run-metadata failure fails the slot.** Publishing without model-run times would make the app's freshness `INSUFFICIENT` and push out a still-fresh earlier forecast.
- **`ingest()` never raises** for an expected failure. It returns `FAILED`. It raises only for programming errors: a non-UTC scheduled time, `attempts < 1`, or a replay source.
- **Structured logging:** logger `winterway.ingest`, one JSON object per line. Events are `started`, `fetch_failed`, `published`, `finished`, `status_write_failed`, `status_not_recorded_newer_slot_exists` and `unexpected_error`. Every line carries `slot_id`, `invocation_id`, `correlation_id` and `model_id`. No URLs, coordinates or payloads are logged (tested).
- **Health (`live_health(store, now)`):** returns the contract's `LivePipelineHealth` and validates against `ww.v1`.

  | Status | When |
  |---|---|
  | `UNAVAILABLE` | No live pointer |
  | `STALE` | The pointer fails the approved freshness rule (7 h after fetch, 18 h after model run) |
  | `DEGRADED` | The latest attempt is a newer slot that FAILED ("showing the earlier forecast") |
  | `OK` | Otherwise |

  It reads only the live pointer and status, so replay data cannot appear (tested). It is served in the LIVE context by `backend/api/lambda_entry.py` (Task 5, 19 December).

## 10. Running the tests locally

```powershell
# once
& "$env:USERPROFILE\anaconda3\python.exe" -m venv .venv     # or any Python 3.13+
.venv\Scripts\python.exe -m pip install -e ".[dev,gis]"
cd frontend; npm ci; cd ..

# ingestion only (≈2 s; no network, no AWS)
.venv\Scripts\python.exe -m pytest tests/test_ingest.py -v

# everything
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe -m scripts.check_package
cd frontend; npm test
$env:PYTHON = "$PWD\..\.venv\Scripts\python.exe"; npm run test:e2e
```

Expected: `tests/test_ingest.py` 39 passed. Full suite 1,948 passed, 1 skipped. Frontend 9 + 22 passed. E2E 32 passed, 2 skipped.

## 11. Configuration (IMPLEMENTED in the Task 4 template, §17.3; not deployed)

| Name | Where | Value / note |
|---|---|---|
| `WW_BUCKET` | Lambda env, both functions | Private S3 bucket name (stack output) |
| `WW_TABLE` | Lambda env, both functions | `WinterWayMeta` table name (stack output) |
| `WW_FETCH_ATTEMPTS` | Ingestion env (optional) | Defaults to 3. Pass it to `ingest(attempts=…)`. |
| `AWS_REGION` | Set by Lambda | `ap-southeast-2` (owner decision 17 Dec). Keep it a SAM parameter. |
| Scheduler input | ScheduleV2 target `Input` | `{"scheduled_time": "<aws.scheduler.scheduled-time>"}` |
| Schedule | ScheduleV2 | `rate(3 hours)` (owner decision 18 Dec) |
| Unchanged, in the package | `config/weather.json` | Endpoint, model `gfs_global`, `past_hours` 4, `forecast_hours` 50, run-metadata URLs |

No API key is needed. Open-Meteo's free API takes none. No secret is involved.

## 12. AWS permissions (IMPLEMENTED in the Task 4 template, matrix in §17.4; not deployed)

**ForecastIngestionFn role**

| Action | Resource |
|---|---|
| `s3:PutObject`, `s3:GetObject` | `arn:aws:s3:::<bucket>/live/*` |
| `dynamodb:GetItem`, `dynamodb:PutItem` | the table ARN. Optionally restrict with a `dynamodb:LeadingKeys` condition to `LIVE#POINTER` and `LIVE#ATTEMPT`. |
| CloudWatch Logs | `AWSLambdaBasicExecutionRole` (or SAM's default) |
| Outbound HTTPS | default Lambda networking (no VPC) |

**No** `s3:DeleteObject`, **no** `s3:ListBucket`, and no other prefixes.

**CoreApiFn role (Task 3):**
- `s3:GetObject` on `live/*`, plus route, terrain and evidence prefixes if they move to S3
- `dynamodb:GetItem` on the table

It writes nothing.

**Bucket:**
- Block Public Access on, SSE-S3, `BucketOwnerEnforced`.
- Versioning optional: keys are already immutable.
- No public policy.

## 13. Deliberately NOT implemented (per instructions)

- *(Done in Task 3, §16)* the Lambda adapters and `S3DynamoStore`. Still not built: everything below.
- *(Done in Task 4, §17)* the SAM template that defines the API Gateway, S3 bucket, DynamoDB table and EventBridge schedule. **None of these resources exists in AWS:** nothing was deployed.
- Serving `live_health` from `backend/api/context.py`, which still returns `UNAVAILABLE`
- Amplify, frontend changes, public deployment, the release gate (still closed)
- A command-line entry point that fetches live data. Live fetches need owner approval each time (`docs/decisions.md`, 18 Dec), and `scripts/refresh_forecast.py` remains the approved manual path.

No AWS resource was accessed and no credentials were requested.

## 14. Next steps

### Task 3: Lambda adapters and the S3/DynamoDB store (IMPLEMENTED)

Done. §16 describes what was built, how it behaves and how to test it. Nothing in Task 3 needs AWS.

### Task 4: SAM template (IMPLEMENTED locally; NOT deployed)

Done up to the deployment gate. §17 describes the template, packaging, permissions, validation results and the exact deployment steps. Deploying needs the owner's approval (§17.9).

### Task 5: serve real health (done 19 December, in `lambda_entry.py` rather than `context.py`)

In `backend/api/context.py`, replace the hard-coded `live_pipeline_health` block (around line 256) with `ingest.live_health(store, now)` when the context is LIVE. In Lambda, the store is the `S3DynamoStore` that `lambda_entry` already keeps per container (`_container.store`). `load_context` does not receive a store today, so passing one in is the design decision for Task 5. Keep `UNAVAILABLE` when the store is unreachable or empty, and never in replay mode. `live_health` already returns the exact contract shape and is validated in tests. **Coordinate with the engine owner before editing `context.py`.** The contract needs no change.

## 15. Unresolved decisions (need teammate or owner approval)

1. **Where Lambda reads the five weather points.** The options:
   - (a) Package `data/route/<version>/` with the function and call `points_from_route()`.
   - (b) Read the route mapping from S3.
   - (c) Put the five points in `config/weather.json`.

   Recommendation: (a) for ingestion. It is small, versioned with the code, and identical to what the stored snapshots were requested with. Option (c) would duplicate route data.
   *Implemented default:* (a). `WW_STATIC_DATA` (default `/var/task/data`) names the folder. CoreApiFn uses the same bundle for route, terrain, evidence and replay. **Owner to confirm.**
2. **Lambda timeout versus retry budget.** The worst case is 3 URLs × 3 attempts × 30 s, plus waits of 10 s per URL: about 300 s. Either set the timeout to ≥ 330 s, or lower `FETCH_TIMEOUT_SECONDS` and `attempts` through parameters.
   *Implemented default:* `WW_FETCH_ATTEMPTS`, from 1 to 5, default 3. The recommended timeout is 360 s (§16.3). **Owner to confirm.**
3. **Should a FAILED result raise in Lambda?** Raising triggers scheduler or async retries. Those are safe (same slot, idempotent), but they spend more provider calls. Recommendation: return without raising, set scheduler `MaximumRetryAttempts: 0`, and let the next 3-hourly slot recover. A CloudWatch metric filter on `"outcome": "FAILED"` provides alerting.
   *Implemented default:* the handler never raises for an expected failure, including a bad event or bad configuration. **Owner to confirm,** together with retries set to 0 in Task 4.
4. **Orphaned objects** from failed or lost runs (about 25 KB each). Options: keep them as an audit trail, or add an S3 lifecycle rule later. Never delete the object the pointer references.
   *Decided in Task 4:* keep them. There is no expiry rule, because an age-based rule could delete the active snapshot. Only incomplete multipart uploads are aborted.
5. **Model-run regression policy.** It is refused only when both runs are known. A new snapshot with unknown run times is allowed, because the slot decides. Confirm, or make unknown runs fail too.
6. **Health coverage fields** use the data's usable-hour bounds (`open_meteo.coverage`), not the 48 h offered window. Confirm with the owner.
7. **`boto3` / `moto` as `[dev]` dependencies** for testing the AWS store.
   *Implemented:* `boto3==1.45.4` and `moto[s3,dynamodb]==5.2.7` are pinned in `[dev]` only, as the Task 3 request asked. Neither is a runtime dependency. The tests skip cleanly if they are absent. **Owner to confirm** the new dev pins (CI installs `[dev]`).
8. **The first real run.** Each live fetch needs owner approval (decision of 18 Dec). Enabling the schedule is that approval in standing form.
9. **Node upgrade locally** to ≥ 22.22.2 or 24, to match `jsdom`'s engine range and CI.
10. **New in Task 3: the CORS allowlist.** `WW_ALLOWED_ORIGINS` must name the Amplify origin. That URL exists only after Task 4/M5, so it needs the owner.
11. **New in Task 3: CoreApiFn checks the pointer on every request.** That is one consistent DynamoDB `GetItem` per request, about US$0.25 per million reads in on-demand mode. It is what makes a newer or withdrawn snapshot take effect at once. The alternative is a short TTL. Confirm.

---

## 16. Task 3 implementation (IMPLEMENTED, tested locally; not deployed)

### 16.1 What exists and what does not

| | Status |
|---|---|
| `S3DynamoStore`, both Lambda entry points, 85 tests | **IMPLEMENTED**: tested with moto (in-process fakes of S3 and DynamoDB) and botocore `Stubber` |
| Bucket, table, functions, HTTP API, schedule, IAM roles, log groups | **REQUIRES DEPLOYMENT** (Task 4). None exist yet. |
| Data bundle in the Lambda zip | **REQUIRES DEPLOYMENT**: a build step (§16.5) |
| Real `live_pipeline_health` | **Built and tested with stand-ins** (19 December, `lambda_entry.py`; `context.py` untouched). Unproven on AWS |
| Proof on real AWS (412 on S3, condition expressions, IAM) | **NOT VERIFIED**. moto's behaviour was checked; real AWS was not. |

No existing file changed except `pyproject.toml` (the two dev pins). `backend/api/handler.py`, `context.py`, `backend/domain/**`, the config, the contracts and the frontend are unchanged.

### 16.2 `backend/io/aws_store.py`: `S3DynamoStore(bucket, table, *, s3=None, dynamodb=None, region=None)`

`S3DynamoStore.from_environment()` reads `WW_BUCKET` and `WW_TABLE`, and raises `ValueError` if either is missing. boto3 is imported only when a client is first needed, so importing the module never loads boto3; a test proves this. Clients use `Config(retries={"total_max_attempts": 3, "mode": "standard"}, connect_timeout=5, read_timeout=10)`.

| Method | AWS call | Behaviour |
|---|---|---|
| `put_object_if_absent(key, data)` | `PutObject` with `IfNoneMatch="*"`, `ContentType=application/json` and `ServerSideEncryption=AES256` | Returns True if written. On 412 or 409 it reads the object back: identical bytes return False, different bytes raise `ObjectConflict`. It never overwrites. |
| `get_object(key)` | `GetObject` | Returns bytes, or None for `NoSuchKey`. Anything over 5 MiB raises `OBJECT_TOO_LARGE`. |
| `read_pointer()` / `read_status()` | `GetItem`, `ConsistentRead=True`, `pk = LIVE#POINTER` / `LIVE#ATTEMPT` | Returns `Pointer` / `AttemptStatus`, or None. A malformed item raises `POINTER_CORRUPT` / `STATUS_CORRUPT`. |
| `publish_pointer_if_newer(p)` | `PutItem`, with the §7 condition chosen by whether `p.model_run_started_utc` is null | `ConditionalCheckFailedException` returns False. |
| `record_attempt(s)` | `PutItem` with `attribute_not_exists(pk) OR slot_id <= :slot` | A refused older slot returns False. |

Items are stored as `S` strings, with `NULL` for None, exactly the `as_item()` fields, plus `pk`.

**Error mapping.** Every failure becomes a `StoreError` with a fixed code. The AWS exception is discarded (`from None`), so its message, request ID and ARNs cannot reach a log or traceback. Tests inject AWS errors that contain an access-key-like string and an ARN, and assert that neither appears.

| Code | When |
|---|---|
| `S3_ERROR` / `DYNAMODB_ERROR` | AWS answered with an error (AccessDenied, throttling, missing table, etc.) |
| `AWS_UNAVAILABLE` | no answer: endpoint, timeout, or no credentials (`BotoCoreError`) |
| `OBJECT_CONFLICT` | different bytes already at an immutable key |
| `POINTER_CORRUPT`, `STATUS_CORRUPT`, `OBJECT_TOO_LARGE` | unexpected stored data |

`ingest()` records these as the attempt's `error_code` and returns FAILED, as for any `StoreError`.

### 16.3 `backend/jobs/handler.py`: `lambda_handler(event, context)`

- **Event.** `{"scheduled_time": "...Z"}` (scheduler input) or `{"time": "...Z"}` (an EventBridge rule event). The time must carry a UTC offset. A naive time, an offset time, a missing value or garbage gives FAILED `INVALID_EVENT` with no provider call. There is **no** fallback to the clock, so a redelivered event is always the same slot.
- **Invocation ID.** `context.aws_request_id`, or a random hex ID when there is no context (local runs).
- **Points.** `points_from_route(WW_STATIC_DATA)`, which must give exactly five, cached per container. A missing route gives `ROUTE_UNAVAILABLE`.
- **Configuration.** `WW_BUCKET`/`WW_TABLE` missing, or `WW_FETCH_ATTEMPTS` outside 1–5, gives `CONFIG_INVALID`.
- **Result.** It returns `{"outcome", "slot_id", "invocation_id", "correlation_id", "snapshot_id", "error_code", "provider_calls"}`. It never raises for an expected failure. All logic is in `ingest()`; `run()` is the same function with injectable dependencies for tests.
- **Timeout.** The worst case is 3 URLs × (3 × 30 s + 10 s of backoff) = 300 s, plus S3 and DynamoDB calls (at most about 15 s each with the SDK limits). Use **360 s**. With `WW_FETCH_ATTEMPTS=1` the worst case is about 90 s.
- **Logs.** JSON lines from `winterway.ingest`, as before, plus `invocation_refused`. `WW_LOG_LEVEL` sets the level.

### 16.4 `backend/api/lambda_entry.py`: `lambda_handler(event, context)`

- **Translation.** It takes `requestContext.http.method`, then `rawPath` (removing a named stage prefix; `$default` has none), `queryStringParameters` (missing means `{}`) and `body` (base64 decoded when `isBase64Encoded`). It calls the unchanged `handler.handle(method, path, query, body, data, now=None)`. The public service and release gate apply, so the public API still answers 503 `RULES_NOT_PUBLISHABLE` until the owner opens the gate.
- **Response.** `{"statusCode", "headers", "body", "isBase64Encoded": false}`. The headers are always `Content-Type: application/json`, `Cache-Control: no-store` and `X-Correlation-Id` (the body's `correlation_id`, otherwise `req-<request id>`).
- **Bad bodies.** Undecodable base64 gives 400 `VALIDATION_ERROR`. Oversized bodies and invalid JSON are refused by `handle()` with 400.
- **CORS.** An `Origin` listed exactly in `WW_ALLOWED_ORIGINS` is echoed, with `Vary: Origin`, methods `GET, POST, OPTIONS`, header `Content-Type`, `X-Correlation-Id` exposed, and max-age 600. With nothing configured, no CORS headers are sent. `OPTIONS` answers 204 without loading data. Keep HTTP API CORS **off**, so there is one source of truth.
- **Data folder.** The first request in a container copies `route`, `terrain`, `evidence` and `replay` from `WW_STATIC_DATA` to `WW_CACHE_DIR/data` (default `/tmp/winterway/data`). It never copies `live`. Then, on **every** request:
  1. It reads the DynamoDB pointer.
  2. If the pointer names the cached snapshot, it does nothing more. This is the warm path, tested: only one `GetItem`, no S3.
  3. If the pointer changed, it downloads `manifest.json` and `payload.json` and checks the SHA-256 of the manifest against the pointer and of the payload against the manifest. It writes both atomically, then writes `current.json` from `pointer.as_current_json()`, then deletes older cached snapshots.
  4. If there is no pointer, a store error, missing configuration, a non-`gfs_global` model, a folder that fails the `<snapshot_id>/<fetched>` pattern, missing objects or a checksum mismatch, it removes `current.json`. LIVE then answers 503 `WEATHER_UNAVAILABLE` through the existing code, and a snapshot the pipeline no longer stands behind is never served. The cause is logged as a safe code (`live_snapshot_unavailable`).
- **No provider calls.** Assessment reads only the cache. A test blocks sockets, `urlopen` and `http_fetch`, and context plus assess still answer 200.
- **Errors.** An unexpected adapter error gives 500 `{"message", "correlation_id"}`, the same shape as `handle()`'s 500. Only the exception type is logged. Request logs are JSON lines with `request_id`, `correlation_id`, `status`, and the path only when it is a known route (otherwise `other`).

### 16.5 Packaging for Task 4

The wheel stays as it is: `check_package` passes with 33 modules, and every new module imports without boto3. The Lambda bundle needs:

```
/var/task/backend/...            the package (pip install . -t build/)
/var/task/data/route/...          copied from the repository
/var/task/data/terrain/...
/var/task/data/evidence/...
/var/task/data/replay/...
                                  NOT data/live
```

boto3 is provided by the Lambda Python runtime. Do not bundle it unless a pinned version is wanted. The three `data` folders together are about 0.5 MB.

### 16.6 IAM (unchanged from §12, now confirmed by the code)

- **ForecastIngestionFn:** `s3:PutObject` and `s3:GetObject` on `live/*`, and `dynamodb:GetItem` and `dynamodb:PutItem` on the table.
- **CoreApiFn:** `s3:GetObject` on `live/*` and `dynamodb:GetItem` on the table. It never writes to AWS, only to `/tmp`.

Neither function lists, deletes or reads other prefixes. Route, terrain and evidence are bundled, so CoreApiFn needs no other S3 prefix.

### 16.7 Environment variables

| Name | Function | Default | Note |
|---|---|---|---|
| `WW_BUCKET`, `WW_TABLE` | both | none, required | stack outputs |
| `WW_STATIC_DATA` | both | `/var/task/data` | the bundled data folder |
| `WW_FETCH_ATTEMPTS` | ingestion | 3 | 1–5 |
| `WW_CACHE_DIR` | API | `/tmp/winterway` | writable |
| `WW_ALLOWED_ORIGINS` | API | empty: no CORS | comma-separated exact origins |
| `WW_LOG_LEVEL` | both | `INFO` | |

No credentials or keys are involved. Lambda supplies its role's temporary credentials to boto3.

### 16.8 Testing (no AWS, no network)

```powershell
.venv\Scripts\python -m pip install -e ".[dev,gis]"
.venv\Scripts\python -m pytest tests/test_aws_store.py tests/test_ingest_handler.py tests/test_api_lambda.py -q
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m scripts.check_package
```

`tests/moto_aws.py` starts `moto.mock_aws()`, sets fake credentials, points the AWS config files at the null device, and creates the bucket and table. A mistake cannot reach real AWS. botocore `Stubber` injects AWS error codes. Checked on 19 Dec 2026, Windows, Python 3.13.5:

| File | Tests | Covers |
|---|---|---|
| `test_aws_store.py` | 23 | immutable, duplicate and conflicting writes; the item shape; pointer conditions (same, older, regressed, null runs); status ordering; corrupt items; T18 scenarios on S3 and DynamoDB; error mapping with no leak; lazy boto3 |
| `test_ingest_handler.py` | 25 | publish via the handler; redelivery as a no-op; event shapes; bad events; configuration; the retry setting; missing route; points cache; logs |
| `test_api_lambda.py` | 37 | gate; context and assess; identical answers to `handle()`; 404/405; stage; base64; bad bodies; safe 500; logs; CORS; preflight; no-store; no pointer; bundled live ignored; corrupt or missing snapshot; bad pointer; store down; warm cache; newest pointer wins; withdrawal; cold start; layout; no network |

Full suite: **2,033 passed, 1 skipped**, against 1,948 before Task 3. Mutation checks: same-slot pointer, run regression, ignored conflict, older status, no checksum (×2), no withdrawal, no warm cache, bundled live copied, no pruning, and any origin were each caught by at least one test.

### 16.9 Exact continuation

**Task 4 (needs owner approval to deploy):**
1. Write `infra/template.yaml` per §14 Task 4, with the bundle build step in §16.5.
2. Run `sam validate --lint` and `sam build`, then check that `.aws-sam/build/*/data/` has no `live` folder.
3. After approval, deploy with `ScheduleEnabled=DISABLED`.
4. Invoke ingestion once with `{"scheduled_time": "<a recent slot>Z"}`. Collect the `published` log line, the DynamoDB `LIVE#POINTER` item and the two S3 objects as T18/R15 evidence.
5. Call `GET /v1/context?mode=LIVE`. While the gate is closed, expect 503 `RULES_NOT_PUBLISHABLE`. That proves the path, not the data.
6. Enable the schedule only when the owner approves standing live fetches.

**Task 5:** see §14 Task 5. Use `lambda_entry._container.store` for the store. Do not change the contract.

---

## 17. Task 4 implementation: AWS SAM infrastructure (IMPLEMENTED locally; NOT deployed)

### 17.1 What exists and what does not

| | Status |
|---|---|
| `infra/template.yaml`, `scripts/build_lambda.py`, `infra/README.md`, 61 tests | **IMPLEMENTED**: `sam validate --lint` passes; `sam build` succeeds; artifacts inspected |
| Stack, bucket, table, functions, API, schedule, roles, log groups in AWS | **NOT CREATED**. No `sam deploy` was run, no AWS account was accessed, and no credentials exist on the build machine. |
| A true import on the Linux Lambda image | **NOT DONE**. It needs Docker Desktop running (§17.6). |
| The boto3 version in the deployed runtime | **NOT VERIFIED**. It needs AWS or the Docker image (§17.7). |
| Metric filters against real CloudWatch | **NOT VERIFIED** in AWS. They were tested against real log lines locally (§17.5). |

Files added: `infra/template.yaml`, `scripts/build_lambda.py`, `tests/test_build_lambda.py`, `tests/test_infra_template.py` and `tests/test_lambda_artifact.py`.
Also added: `docs/AWS_TEAM_HANDOVER.md` (the team handover).
Files changed: `infra/README.md` (the placeholder replaced), `pyproject.toml` (`pyyaml==6.0.5` pinned in `[dev]`) and `.gitignore` (`.venv-sam/`).
No code in `backend/`, the contracts, the config, the release gate, the scientific rules or the frontend changed.

### 17.2 Approved settings, as built

| # | Setting | In the template |
|---|---|---|
| 1–3 | Python 3.13, x86_64, `ap-southeast-2` | `Globals.Function`; a `Rules` assertion refuses any other region |
| 4–5 | Ingestion: 360 s, 256 MB | `ForecastIngestionFn` |
| 6–7 | API: 15 s, 1024 MB (19 December) | `CoreApiFn` |
| 8–9 | `rate(3 hours)`, disabled by default | SAM `ScheduleV2` event `Every3Hours` on `ForecastIngestionFn` (19 December), `State: !Ref ScheduleState` (default `DISABLED`) |
| 10–11 | Async retries 0, scheduler retries 0 | `EventInvokeConfig.MaximumRetryAttempts: 0`; `Target.RetryPolicy.MaximumRetryAttempts: 0` |
| 12–17 | Generated bucket name, table `WinterWayMeta`, both retained, no versioning, abort multipart uploads, Block Public Access and HTTPS only | `SnapshotBucket`, `SnapshotBucketPolicy`, `MetaTable` |
| 18 | DynamoDB limited to the two items | `dynamodb:LeadingKeys`: ingestion `LIVE#POINTER` and `LIVE#ATTEMPT`; API `LIVE#POINTER` and `LIVE#ATTEMPT`, read only |
| 19 | 5 req/s, burst 10, parameters `ApiRateLimit`, `ApiBurstLimit` (19 December) | `HttpApi.DefaultRouteSettings` |
| 20 | 14-day retention, configurable | `LogRetentionDays` on all three log groups |
| 21, 25 | No reserved concurrency, no X-Ray | Absent (a test checks) |
| 22 | No HTTP API CORS | No `CorsConfiguration`; `WW_ALLOWED_ORIGINS` from `AllowedOrigins` |
| 23 | Two failure filters | `IngestionFailedOutcomeFilter`, `IngestionRefusedFilter` feed `WinterWay/IngestionFailures` |
| 24 | PyYAML pinned | `pyyaml==6.0.5` in `[dev]` |

Additions within the approved design:
- **Explicit IAM roles.** SAM's default role would attach `AWSLambdaBasicExecutionRole`, which allows logging to any log group (`*`). With explicit roles, each function may write only to its own log group.
- **The schedule is a plain `AWS::Scheduler::Schedule`** with its own role, not a SAM event, so it is visible and testable as one resource.
- **An HTTP API access log** in its own log group.
- **A `project: winterway` tag** on the functions, bucket and table, for cost tracking.

### 17.3 Parameters, environment and outputs

| Parameter | Default | Becomes |
|---|---|---|
| `ScheduleState` | `DISABLED` | schedule state |
| `TableName` | `WinterWayMeta` | table name |
| `FetchAttempts` | 3 (1–5) | ingestion `WW_FETCH_ATTEMPTS` |
| `AllowedOrigins` | empty | API `WW_ALLOWED_ORIGINS` |
| `LogLevel` | `INFO` | `WW_LOG_LEVEL` for both functions |
| `LogRetentionDays` | 14 | all log groups |

Both functions get `WW_BUCKET`, `WW_TABLE` and `WW_STATIC_DATA=/var/task/data`; the API also gets `WW_CACHE_DIR=/tmp/winterway`. These equal the code's own defaults, and a test checks this.

Outputs: bucket, table, API URL, both function names, schedule name and state, the three log group names and the failure metric.

### 17.4 Permission matrix (least privilege)

| Principal | Allowed | On | Not allowed |
|---|---|---|---|
| `ForecastIngestionRole` | `s3:PutObject`, `s3:GetObject` | `<bucket>/live/*` | `s3:DeleteObject`, `s3:ListBucket`, any other prefix |
| | `dynamodb:GetItem`, `dynamodb:PutItem` | the table, keys `LIVE#POINTER` and `LIVE#ATTEMPT` only | Delete, Update, Query, Scan, other keys |
| | `logs:CreateLogStream`, `logs:PutLogEvents` | its own log group | `logs:CreateLogGroup`, other groups |
| `CoreApiRole` | `s3:GetObject` | `<bucket>/live/*` | any write, `s3:ListBucket` |
| | `dynamodb:GetItem` | the table, keys `LIVE#POINTER` and `LIVE#ATTEMPT` only | any write |
| | `logs:CreateLogStream`, `logs:PutLogEvents` | its own log group | other groups |
| `IngestionSchedulerRole` | `lambda:InvokeFunction` | `ForecastIngestionFn` only | anything else. Trusted only by `scheduler.amazonaws.com` from this account (`aws:SourceAccount`). |
| HTTP API | invoke `CoreApiFn` | the three routes (SAM-generated `AWS::Lambda::Permission`) | |
| Bucket policy | (deny only) | denies every request that is not HTTPS | grants nothing |

Neither role has a managed policy, a `*` action or resource, or any IAM permission. No function runs in a VPC. No credential, account ID or ARN is written in the template; tests check all of this.

**Missing objects without `s3:ListBucket`.** S3 answers AccessDenied (403) instead of NoSuchKey (404) for a key that does not exist. `S3DynamoStore` therefore raises `S3_ERROR` instead of returning None.
- **API:** the outcome is unchanged. A missing snapshot is withdrawn and LIVE answers 503 `WEATHER_UNAVAILABLE`. Only the logged code reads `S3_ERROR` instead of `SNAPSHOT_MISSING`.
- **Ingestion:** it never reads a key it has not just written, except after a 412, when the key exists. So nothing changes in practice.

### 17.5 Logs and failure metrics

- **Log format.** Both functions use Lambda's `Text` log format. Each line is `[LEVEL]\t<time>\t<request id>\t<our JSON>`, and the JSON part is what the code has always written.
- **Metric filters.** Both filters are quoted-phrase patterns, so they match inside that prefix:
  - `"\"outcome\": \"FAILED\""` matches the `finished` line of a failed run.
  - `"\"event\": \"invocation_refused\""` matches a refused event or configuration, which has no `outcome` field.
- **Local test.** `test_the_filters_match_real_failure_lines_and_nothing_else` runs the real handler (published, failed and refused runs) and checks every line it writes. Successful runs match neither filter; a failed or refused run matches exactly once.
- **To confirm in AWS after deploying:** `aws logs test-metric-filter`.

### 17.6 Packaging, as built and inspected

`python -m scripts.build_lambda` writes `build/lambda/` (git-ignored, 839 KB, 53 files):
- **Package:** `backend/` installed from the wheel, which resolves the `contracts/` and `config/` layout (Phase 0 finding). They land at `backend/contracts` and `backend/config`, where `backend.resources` looks.
- **Data:** the git-tracked files of `data/{route,terrain,evidence,replay}` (13 files).
- **Requirements:** `requirements.txt` with `jsonschema==4.26.0` only.
- **Build record:** `winterway-build.json`, with the commit, a dirty flag and SHA-256 of every file.

It refuses to write outside `build/`, and checks the result: required files present, and no `data/live`, tests, scripts, frontend, venvs, `node_modules`, `.git`, `__pycache__` or keys.

`sam build` (SAM CLI 1.175.0, no Docker) produced two identical artifacts, `.aws-sam/build/ForecastIngestionFn` and `.aws-sam/build/CoreApiFn`, each 3.0 MB. Inspected on 19 Dec 2026:

| Check | Result |
|---|---|
| Required modules and both handlers | present: `backend/jobs/handler.py`, `backend/api/lambda_entry.py` and all 33 package modules |
| Static data | `data/route` (5 files), `data/terrain` (3), `data/evidence` (2), `data/replay` (3) |
| `data/live` | **absent** in both |
| Installed packages | `attrs`, `jsonschema`, `jsonschema_specifications`, `referencing`, `rpds_py` only. **No boto3, botocore, moto, pytest, fastapi, numpy or PyYAML.** |
| Native extension | `rpds/rpds.cpython-313-x86_64-linux-gnu.so`: a 64-bit ELF, machine x86-64, from wheel tags `cp313-cp313-manylinux_2_17_x86_64` / `manylinux2014_x86_64`. python3.13 runs on Amazon Linux 2023 (glibc 2.34), which meets manylinux_2_17. |
| Handler import (Windows) | Both handlers, `backend`, `jsonschema`, `referencing`, `attrs` and `jsonschema_specifications` import **from the artifact**. Windows cannot load the Linux `rpds` library, so the venv's copy stands in for that one module during this check only. |
| Bundled data use | From the artifact, `weather_points()` returns the five points and `load_context(…, "HISTORICAL_REPLAY")` loads route, terrain, evidence and replay |
| `/tmp` cache | `lambda_entry.prepare_data` builds `<WW_CACHE_DIR>/data` with the four folders plus an empty `live/` when there is no pointer |
| Not stale | Every packaged file equals today's source |

The real-Linux import check (Docker, `public.ecr.aws/lambda/python:3.13`) is in `infra/README.md`. It was not run, because Docker Desktop is stopped.

### 17.7 Decisions still open (need the owner)

1. **AWS account and region.** Which account, and confirm `ap-southeast-2`. The template enforces that region.
2. **Budget.** Set an AWS Budget and alert before deploying. The estimate is well under US$1/month at hackathon scale, and abuse costs are modelled in `docs/evidence/aws-deployment-architecture-review.md`. Exclude credits from the budget.
3. **Deployment approval:** `sam deploy` with `ScheduleState=DISABLED`. That also creates SAM's artifact bucket stack (`--resolve-s3`).
4. **First real forecast fetch.** One manual invoke after deployment (decision of 18 Dec: each live fetch needs approval).
5. **Schedule activation.** `ScheduleState=ENABLED` is standing approval for 8 fetches a day.
6. **Allowed browser origin** (`AllowedOrigins`), once Amplify hosting exists.
7. **Bundle boto3?** AWS's Lambda documentation recommends including the SDK in the deployment package rather than relying on the runtime copy, whose version it does not state and updates periodically. `S3DynamoStore` needs a botocore recent enough for `PutObject(IfNoneMatch=…)`.
   - The handoff decision was to use the runtime copy, and the template follows it.
   - The alternative is adding `boto3==1.45.4` to the bundle's requirements (only for the Lambda bundle, not as a package dependency). That adds roughly 20 MB to each artifact.
   - At the least, check `boto3.__version__` in the deployed runtime (or the Docker image) before the first real fetch.
8. **Schedule alignment.** `rate(3 hours)` counts from when the schedule is created or enabled; runs land at a fixed minute inside each slot, and each slot is fetched once. `cron(0 0/3 * * ? *)` would start runs at slot boundaries. Kept as approved.

### 17.8 Validation results (19 Dec 2026, Windows 11, Python 3.13.5)

| Check | Result |
|---|---|
| `sam validate --lint --template infra/template.yaml --region ap-southeast-2` | "is a valid SAM Template", no lint findings |
| `sam build --template infra/template.yaml --build-dir .aws-sam/build` | Build Succeeded (`PythonPipBuilder`, no container) |
| `tests/test_build_lambda.py` | 19 passed |
| `tests/test_infra_template.py` | 29 passed |
| `tests/test_lambda_artifact.py` | 13 passed (skipped in CI, which has no SAM build) |
| Full suite `pytest` | **2,094 passed, 1 skipped** (raw terrain tiles absent, as before) |
| `python -m scripts.check_package` | 33 modules, 43 files, OK |
| Frontend `npm test`, `npm run test:e2e` | pass; 32 passed, 2 skipped (unchanged) |

Mutation checks were caught by the tests: staging `data/live`, dropping the forbidden-file check, not staging `config/`, a schedule enabled by default, adding `s3:DeleteObject`, scheduler retries above 0, and a filter phrase without the space.

### 17.9 Exact continuation

**Deployment (only after the owner approves §17.7 items 1–3):**
1. Install AWS CLI v2. Sign in with SSO (`aws configure sso --profile winterway`). Check `aws sts get-caller-identity`.
2. Rebuild: `python -m scripts.build_lambda`, then `sam build --template infra/template.yaml --build-dir .aws-sam/build`. Run `pytest tests/test_lambda_artifact.py`.
3. Create a change set and review it: `sam deploy --template-file .aws-sam/build/template.yaml --stack-name winterway --region ap-southeast-2 --profile winterway --capabilities CAPABILITY_IAM --resolve-s3 --parameter-overrides ScheduleState=DISABLED --no-execute-changeset`.
4. Execute it with the same command without `--no-execute-changeset`.
5. Record the stack outputs.
6. With approval (item 4), invoke ingestion once and collect the `published` log line, the `LIVE#POINTER` item and the two S3 objects. That is the T18/R15 evidence in PRD §10.2.
7. Check that `GET <ApiUrl>/v1/context?mode=LIVE` answers 503 `RULES_NOT_PUBLISHABLE` while the gate is closed. Check the boto3 version and the metric filters (`aws logs test-metric-filter`).
8. Enable the schedule only with approval (item 5).

**Task 5:**
- Wire `live_health` into `context.py` (§14 Task 5).
- Add `LIVE#ATTEMPT` to `CoreApiRole`'s `dynamodb:LeadingKeys`; `test_the_api_is_read_only` must be updated with it.
