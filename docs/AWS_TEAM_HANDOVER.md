# WinterWay AWS work: team handover (Tasks 1–4)

**Date:** 19 December 2026 · **Author of Tasks 1–4:** Swastik Gupta · **Branch:** `main`
**Read with:**
- [`AWS_INGESTION_HANDOFF.md`](AWS_INGESTION_HANDOFF.md): detailed design (§16 Task 3, §17 Task 4)
- [`../infra/README.md`](../infra/README.md): build, deploy and cleanup commands
- [`decisions.md`](decisions.md): owner decisions
- [`WINTERWAY_IMPLEMENTATION_AUDIT.md`](WINTERWAY_IMPLEMENTATION_AUDIT.md): R01–R16 status before this work
- [`NEXT_STEPS.md`](NEXT_STEPS.md): where these AWS steps fit in the whole project's plan
- [`CHECKS_AND_AUDITS.md`](CHECKS_AND_AUDITS.md): checks before and after deploying

This page says what exists, what does not, and what to do next. The specification is still Master PRD 3.0 (§6.1, §10, §10.1, §10.2, §11.3).

> **Nothing is deployed.** No AWS stack, bucket, table, function, API or schedule exists. No forecast has been ingested in AWS. Every real fetch and the deployment itself need the project owner's approval.

---

## 1. Completed work (Tasks 1–4)

| Task | What | Files |
|---|---|---|
| 1. Environment | Python 3.13 venv with `.[dev,gis]` and `npm ci`. Baseline: full suite, frontend and browser tests, and `check_package` all pass. | `pyproject.toml`, `frontend/package-lock.json` |
| 2. Forecast ingestion | `ingest()`: an idempotent per-slot fetch of the PRD §6.1 request. Writes immutable snapshot objects, then a conditional pointer; records attempt status; computes health (`live_health`). Storage sits behind an interface, with an in-memory fake for tests. | `backend/jobs/ingest.py`, `backend/io/store.py`, `tests/test_ingest.py` |
| 3a. S3/DynamoDB store | `S3DynamoStore`: S3 `PutObject` with If-None-Match; DynamoDB conditional pointer (never older, never a regressed model run) and status; AWS errors become safe codes. | `backend/io/aws_store.py`, `tests/test_aws_store.py`, `tests/moto_aws.py` |
| 3b. Ingestion Lambda | `lambda_handler`: reads the scheduled time, `aws_request_id` and the bundled route points, then calls `ingest()`. Never raises for FAILED. | `backend/jobs/handler.py`, `tests/test_ingest_handler.py` |
| 3c. API Lambda | HTTP API v2 to the unchanged `handle()`. Checks the pointer on every request, verifies checksums and caches the snapshot in `/tmp`. Handles CORS allowlist, `no-store` and safe errors. | `backend/api/lambda_entry.py`, `tests/test_api_lambda.py` |
| 4a. Packaging | Stages `build/lambda`: the wheel layout (`backend/config` and `backend/contracts` in place), `data/{route,terrain,evidence,replay}`, and `jsonschema` only. **Never `data/live`.** | `scripts/build_lambda.py`, `tests/test_build_lambda.py` |
| 4b. Infrastructure | SAM template: private S3 bucket, DynamoDB `WinterWayMeta`, both functions, HTTP API (3 routes, 10 req/s), EventBridge Scheduler `rate(3 hours)` **disabled**, three log groups (14 days), two failure metric filters and three least-privilege roles. Only `ap-southeast-2` is allowed. | `infra/template.yaml`, `tests/test_infra_template.py`, `tests/test_lambda_artifact.py` |
| 4c. Documentation | Deployment, rollback, cleanup, cost and troubleshooting; design, IAM matrix and validation results | `infra/README.md`, `docs/AWS_INGESTION_HANDOFF.md`, this file |

**Configuration** (all in the template; handoff §17.3):
- **S3:** SSE-S3, Block Public Access, BucketOwnerEnforced, HTTPS-only policy, no versioning, abort incomplete uploads after 1 day, **retained** on stack deletion.
- **DynamoDB:** on demand, key `pk` (String), items `LIVE#POINTER` and `LIVE#ATTEMPT`, **retained**.
- **Lambda:** Python 3.13, x86_64. Ingestion 360 s / 256 MB with async retries 0; API 15 s / 512 MB. No VPC, no reserved concurrency, no X-Ray.
- **API Gateway:** HTTP API, payload 2.0, `GET /v1/context`, `POST /v1/assess`, `OPTIONS /{proxy+}`. No gateway CORS: the function owns it (`AllowedOrigins`).
- **EventBridge Scheduler:** input `{"scheduled_time": "<aws.scheduler.scheduled-time>"}`, retries 0, state from the `ScheduleState` parameter (default `DISABLED`).
- **CloudWatch:** `/winterway/<stack>/forecast-ingestion`, `/core-api` and `/http-api-access`. The metric `WinterWay/IngestionFailures` comes from `"outcome": "FAILED"` and `"event": "invocation_refused"`.

**IAM** (matrix in handoff §17.4):
- Ingestion: `s3:PutObject`/`GetObject` on `live/*`, and `dynamodb:GetItem`/`PutItem` on the two items.
- API: `s3:GetObject` on `live/*`, and `dynamodb:GetItem` on `LIVE#POINTER` and `LIVE#ATTEMPT` only.
- Scheduler: `lambda:InvokeFunction` on ingestion only.
- Each role may log only to its own group. No deletes, no `s3:ListBucket`, no wildcards, no managed policies.

## 2. Status by level

| Level | Items |
|---|---|
| **Implemented and tested locally** | Everything in §1. That covers ingestion logic, store, both handlers, packaging, template structure and IAM, all tested with moto, botocore Stubber and template parsing. `sam validate --lint` passes and `sam build` succeeds. Results are in §7. |
| **Built but not verified against real AWS** | Live update status (Task 5, done 19 December in `backend/api/lambda_entry.py`), including the API role reading `LIVE#ATTEMPT`. S3 conditional writes and DynamoDB condition expressions (moto only). IAM policies in practice. Metric filter patterns on CloudWatch. **boto3 in the deployed runtime:** it is not bundled, and AWS does not document the runtime's version. **The import on real Linux:** the Docker check was not run (§7). |
| **Not implemented** | Frontend hosting (Amplify) and a public URL. Historical replay is not public: the replay is `CANDIDATE`, there is no UI, and the API answers `REPLAY_UNAVAILABLE`. The delay (JRM) and shorter-stay comparisons work on the test fixture but are withheld on real data under E2, with no frontend controls. The Outlook route (R05) does not exist. |
| **Requires owner approval** | Deploying. The first real forecast fetch. Enabling the schedule. The CORS origin. Budget. Bundling boto3. Numeric exposure thresholds (D1: all exposure stays `UNKNOWN`). Opening the release gate: `config/release_gates.json` is closed, so the public API answers 503 `RULES_NOT_PUBLISHABLE`. |

## 3. Continuation plan for the teammate

Run everything from the repository root in PowerShell. Never put keys in the repository, `samconfig.toml` or `.env`. Each step that touches AWS needs the approval named in §4.

1. **Read** this file, handoff §17 and `infra/README.md`.
2. **Set up the tools.**
   - Project venv: `py -3.13 -m venv .venv` (or any Python 3.13), then `.venv\Scripts\python -m pip install -e ".[dev,gis]"`.
   - SAM CLI in its own venv: create it from any Python 3.13 with `-m venv .venv-sam`, then run `.venv-sam\Scripts\python -m pip install "aws-sam-cli==1.175.0"`.
   - AWS CLI v2: the MSI from AWS. Check with `aws --version`.
   - SSO sign-in:
     ```powershell
     aws configure sso --profile winterway
     aws sso login --profile winterway
     aws sts get-caller-identity --profile winterway
     ```
3. **Confirm with the owner** the account, the region `ap-southeast-2` (the template refuses any other) and a **budget alert**.
4. **Build and check locally:**
   ```powershell
   $env:SAM_CLI_TELEMETRY = "0"; $env:PATH = "$PWD\.venv-sam\Scripts;$env:PATH"
   .venv\Scripts\python -m scripts.build_lambda
   sam validate --lint --template infra/template.yaml --region ap-southeast-2
   sam build --template infra/template.yaml --build-dir .aws-sam/build
   .venv\Scripts\python -m pytest tests/test_build_lambda.py tests/test_infra_template.py tests/test_lambda_artifact.py -q
   ```
   Optionally, with Docker running, do the real-Linux import check and print the runtime boto3 version (command in `infra/README.md`).
5. **Review the change set** (nothing is created yet):
   ```powershell
   sam deploy --template-file .aws-sam/build/template.yaml --stack-name winterway --region ap-southeast-2 --profile winterway --capabilities CAPABILITY_IAM --resolve-s3 --parameter-overrides ScheduleState=DISABLED --no-execute-changeset
   ```
6. **Deploy with the schedule disabled:** the same command without `--no-execute-changeset`. Record the stack outputs: `aws cloudformation describe-stacks --stack-name winterway --profile winterway --query "Stacks[0].Outputs"`.
7. **Check the resources:**
   - the bucket has Block Public Access on
   - the `WinterWayMeta` table exists
   - both functions show the Python 3.13 runtime, the handlers and timeouts in handoff §17.2
   - the schedule shows `DISABLED`
   - `GET <ApiUrl>/v1/context?mode=LIVE` answers **503 `RULES_NOT_PUBLISHABLE`** while the gate is closed
8. **One approved manual ingestion.** This is a real Open-Meteo fetch. Use the current 3-hour slot in UTC:
   ```powershell
   aws lambda invoke --function-name <ForecastIngestionFunctionName> --payload '{"scheduled_time":"<YYYY-MM-DDTHH:00:00Z>"}' --cli-binary-format raw-in-base64-out --profile winterway out.json
   ```
   Expect `"outcome": "PUBLISHED"`.
9. **Collect the evidence** (PRD §10.2, T18, R15):
   - the `started`, `published` and `finished` lines in the ingestion log group
   - `aws dynamodb get-item --table-name WinterWayMeta --key '{"pk":{"S":"LIVE#POINTER"}}' --profile winterway`
   - the two objects under `live/` in the bucket
   - a metric filter check: `aws logs test-metric-filter --filter-pattern '"\"outcome\": \"FAILED\""' --log-event-messages "<a logged line>"`
10. **Task 5: live pipeline health. Done 19 December** in `backend/api/lambda_entry.py`; see [the approach](evidence/t5-live-status-approach.md). The notes below are the original task.
    - Wire `ingest.live_health(store, now)` into the LIVE context in `backend/api/context.py` (handoff §14).
    - Add `LIVE#ATTEMPT` to `CoreApiRole`'s `dynamodb:LeadingKeys` in `infra/template.yaml`, and update `test_the_api_is_read_only`.
    - Coordinate with the engine owner before editing `context.py`. The contract does not change.
    - Change the website's sentence with it. `frontend/src/Result.tsx` says "Automatic forecast updates are not running" for every status except `OK`. That would be wrong for `STALE` and `DEGRADED`, and `OK` hides it after one manual run even if the schedule is off.
11. **Enable the schedule only after explicit approval.** Use a stack update: repeat step 6 with `ScheduleState=ENABLED`. Disable it the same way.
12. **Frontend hosting and end-to-end:**
    - Host on Amplify.
    - Redeploy with `AllowedOrigins=https://<amplify-origin>`.
    - Point the frontend at `ApiUrl`: set `VITE_API_BASE` when building, without a slash at the end.
    - Run the browser tests against the deployed site once the owner opens the release gate.

Rollback, cleanup and troubleshooting are in `infra/README.md`. The bucket and table are retained after `sam delete` and must be deleted by hand.

## 4. Unresolved decisions

| Decision | Current implementation or default | Who approves | Resolve by |
|---|---|---|---|
| AWS account and region | None chosen; template enforces `ap-southeast-2` | Project owner | Before step 5 |
| Budget and cost alert | None set. Estimate: under US$1/month normally, about US$100 if the throttle were saturated all month | Project owner | Before step 6 |
| Deploy the stack | Not deployed | Project owner | Step 6 |
| Bundle boto3 or rely on the runtime copy | Runtime copy (not bundled) | Project owner, with the teammate checking the version | Before step 8 |
| First real forecast fetch | Not run | Project owner (each live fetch, decision of 18 Dec) | Step 8 |
| Enable the schedule | `DISABLED` | Project owner | Step 11 |
| Schedule alignment | `rate(3 hours)`: fixed minute inside each slot; `cron(0 0/3 * * ? *)` is the alternative | Project owner | Before step 11 |
| Allowed browser origin | Empty (no CORS) | Teammate proposes, owner confirms | Step 12 |
| API reads the pointer on every request | Yes (one DynamoDB read per request) | Project owner | Any time; affects cost only |
| Timeout, retries, don't raise on FAILED, points from bundled route | 360 s, `FetchAttempts` 3, retries 0, bundled `data/route` | Project owner (confirmation of defaults) | Before step 11 |
| Numeric exposure thresholds | None; all `UNKNOWN` (D1) | Project owner | Product decision, open |
| Public release gate | Closed (`config/release_gates.json`) | Project owner | Before public launch |
| Accepted replay | `CANDIDATE`; not public | Project owner | Before the replay demo |

## 5. Ownership

| Work | Owner |
|---|---|
| Tasks 1–4 (§1): code, tests, template, packaging, docs | **Done by Swastik Gupta** |
| Steps 2–9 and 11 of §3: AWS setup, deploy, first ingestion, evidence, schedule | **Teammate** |
| Step 10 (Task 5) and step 12 (hosting, CORS, end-to-end) | **Teammate, coordinating with Swastik** (template and adapter questions) **and the engine/frontend owners** |
| Every decision in §4 | **Project owner**, with the teammate bringing the evidence |

## 6. Known risks

- **boto3 version.** `S3DynamoStore` needs a botocore that supports `PutObject(IfNoneMatch=…)`. Check `boto3.__version__` in the runtime, or bundle `boto3==1.45.4`, before the first fetch.
- **Missing S3 objects log `S3_ERROR`, not `SNAPSHOT_MISSING`,** because `s3:ListBucket` is deliberately not granted. The API still answers 503 as designed.
- **The artifact test fails when `.aws-sam/build` is stale.** Rebuild after any change to `backend/` or `data/`.
- **Only one stack per account and region,** because of the fixed table name `WinterWayMeta`.
- **API Gateway answers unknown routes itself:** `GET /v1/assess` gets 404, not 405.
- The current live snapshot in `data/live` is old and is never packaged. LIVE in AWS depends entirely on the pointer.

## 7. Verification on 19 December 2026 (Windows 11, Python 3.13.5)

See `AWS_INGESTION_HANDOFF.md` §17.8 for the full table. Summary:
- `sam validate --lint` passes; `sam build` succeeds without Docker.
- Both artifacts hold the four data folders and **no `data/live`**, and their one native extension is a Linux x86-64 `manylinux_2_17` build.
- The full Python suite, package check, frontend tests and browser tests all pass.
- The Docker-based Linux import check was **not run**: Docker Desktop's engine was not running on the build machine.
