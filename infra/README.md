# WinterWay infrastructure (AWS SAM)

`template.yaml` defines the whole AWS side of WinterWay: forecast ingestion, storage and the core API.
**Deployed since 20 December 2026** as the stacks `winterway` and `winterway-web` ([evidence](../docs/evidence/aws-deploy-2026-12-20.md)). Every new deployment needs the owner's approval (`docs/decisions.md`) and must pass `ScheduleState`, `AllowedOrigins` and `AlarmTopicArn`: a parameter left out returns to its default.

Design and decisions: [`docs/AWS_INGESTION_HANDOFF.md`](../docs/AWS_INGESTION_HANDOFF.md), §17 for this template. Team status, continuation plan and open decisions: [`docs/AWS_TEAM_HANDOVER.md`](../docs/AWS_TEAM_HANDOVER.md).

## What it creates

| Resource | What | Notes |
|---|---|---|
| `SnapshotBucket` | Private S3 bucket for `live/<snapshot>/<fetched>/{payload,manifest}.json` | Generated name, SSE-S3, Block Public Access, BucketOwnerEnforced, HTTPS only, no versioning, **retained** on stack deletion (and on replacement; a failed first create is rolled back) |
| `MetaTable` | DynamoDB `WinterWayMeta` (parameter), key `pk` (String), on demand | Holds `LIVE#POINTER` and `LIVE#ATTEMPT`. **Retained** on stack deletion (and on replacement; a failed first create is rolled back). |
| `ForecastIngestionFn` | `backend.jobs.handler.lambda_handler`, Python 3.13, x86_64, 360 s, 256 MB | Async retries 0 |
| `Every3Hours` (a `ScheduleV2` event on `ForecastIngestionFn`) | EventBridge Scheduler `rate(3 hours)`. SAM makes the resource `ForecastIngestionFnEvery3Hours`, unnamed, using `IngestionSchedulerRole`. | **DISABLED** by default, retries 0, input `{"scheduled_time": "<aws.scheduler.scheduled-time>"}` |
| `CoreApiFn` | `backend.api.lambda_entry.lambda_handler`, Python 3.13, x86_64, 15 s, 2048 MB | Read-only. Caches the active snapshot in `/tmp/winterway`. |
| `HttpApi` | HTTP API, payload 2.0: `GET /v1/context`, `POST /v1/assess`, `OPTIONS /{proxy+}` | 5 req/s, burst 10 (parameters; 0 blocks all requests). **No API Gateway CORS**: the function answers CORS from `AllowedOrigins`. |
| 3 log groups | `/winterway/<stack>/forecast-ingestion`, `/core-api`, `/http-api-access` | 14-day retention (parameter). Deleted with the stack. |
| 2 metric filters | `WinterWay/IngestionFailures` | One counts `"outcome": "FAILED"`, the other counts `"event": "invocation_refused"` |
| 3 IAM roles | One per function, plus one for the scheduler | Least privilege; see the matrix in the handoff, §17.4 |

The template refuses any region other than `ap-southeast-2` (a `Rules` assertion).

### Parameters

| Parameter | Default | Meaning |
|---|---|---|
| `ScheduleState` | `DISABLED` | `ENABLED` starts a real fetch every 3 h. Needs owner approval. |
| `TableName` | `WinterWayMeta` | A fixed name allows one stack per account and region |
| `FetchAttempts` | `3` | Calls per provider URL (1–5). The 360 s timeout covers 3. |
| `AllowedOrigins` | empty | Comma-separated exact browser origins, such as the Amplify URL. Empty means no CORS. |
| `LogLevel` | `INFO` | `DEBUG`, `INFO`, `WARNING` or `ERROR` |
| `LogRetentionDays` | `14` | CloudWatch retention for all three log groups |
| `ApiRateLimit` | `5` | Requests per second the HTTP API accepts. `0` blocks every request (a kill switch). |
| `ApiBurstLimit` | `10` | Burst size. `0` blocks every request. |
| `AlarmTopicArn` | empty | Existing SNS topic for the ingestion alarms: a failed or refused run, a timeout or crash and, with the schedule enabled, no run for 4 hours. Empty means they notify nobody. |

### Outputs

`SnapshotBucketName`, `MetaTableName`, `ApiUrl`, `ForecastIngestionFunctionName`, `CoreApiFunctionName`, `IngestionScheduleName`, `IngestionScheduleState`, `IngestionLogGroupName`, `CoreApiLogGroupName`, `HttpApiAccessLogGroupName`, `IngestionFailureMetric` and `HttpApiId`.

## Prerequisites

| Tool | Needed for | Check |
|---|---|---|
| Python 3.13 project venv (`.venv`, `pip install -e ".[dev,gis]"`) | staging the bundle, tests | `.venv\Scripts\python --version` |
| AWS SAM CLI 1.175.0 in `.venv-sam` | `sam validate`, `sam build`, later `sam deploy` | `.venv-sam\Scripts\sam --version` |
| Internet access | pip fetching setuptools and the Linux wheels | |
| AWS CLI v2 | **deployment only**. Not needed to validate or build. | `aws --version` |
| Docker Desktop | optional: a true Linux import check, or `sam build --use-container` | `docker info` |

### SAM CLI (installed locally in `.venv-sam`)

AWS's own Windows installer is an MSI. This project keeps a pinned copy in its own git-ignored venv, built from a Python 3.13 interpreter so the venv's `python` matches the Lambda runtime:

```powershell
& "$env:USERPROFILE\anaconda3\python.exe" -m venv .venv-sam
.venv-sam\Scripts\python -m pip install "aws-sam-cli==1.175.0"
.venv-sam\Scripts\sam --version
```

### AWS CLI and sign-in (at deployment time only)

1. Install AWS CLI v2 for Windows from AWS's MSI (`https://awscli.amazonaws.com/AWSCLIV2.msi`), then run `aws --version`.
2. Prefer IAM Identity Center (SSO) to long-lived access keys. Never put keys in the repository, `samconfig.toml` or `.env`:

   ```powershell
   aws configure sso --profile winterway
   aws sso login --profile winterway
   aws sts get-caller-identity --profile winterway
   aws configure set region ap-southeast-2 --profile winterway
   ```

3. The deploying identity needs to create and update CloudFormation stacks using the services in "What it creates" above: CloudFormation, IAM (create, pass and delete roles), Lambda, API Gateway v2, S3, DynamoDB, CloudWatch Logs and alarms, and EventBridge Scheduler. It also needs S3 access to the SAM artifact bucket (`--resolve-s3` creates the `aws-sam-cli-managed-default` stack once). Use a deployment role scoped to these services, not the root user.

## Build and validate (local, no AWS account)

Run from the repository root in PowerShell:

```powershell
$env:SAM_CLI_TELEMETRY = "0"
$env:PATH = "$PWD\.venv-sam\Scripts;$env:PATH"
.venv\Scripts\python -m scripts.build_lambda
sam validate --lint --template infra/template.yaml --region ap-southeast-2
sam build --template infra/template.yaml --build-dir .aws-sam/build
.venv\Scripts\python -m scripts.build_lambda --check-built .aws-sam/build/ForecastIngestionFn
.venv\Scripts\python -m scripts.build_lambda --check-built .aws-sam/build/CoreApiFn
.venv\Scripts\python -m pytest tests/test_build_lambda.py tests/test_infra_template.py tests/test_lambda_artifact.py -q
```

What each step does:

- **`scripts.build_lambda`** stages `build/lambda/`. It builds the wheel (so `contracts/` and `config/` land at `backend/contracts` and `backend/config`), copies the git-tracked files of `data/route`, `data/terrain`, `data/evidence` and `data/replay`, and writes `requirements.txt` with only the runtime dependencies (`jsonschema==4.26.0`). It writes `winterway-build.json` (commit and checksums), then checks the result.
  - **`data/live` is never staged:** the live forecast comes only from S3 through the pointer.
  - It never stages tests, scripts, the frontend, venvs, `node_modules`, `.git` or keys.
- **`sam build`** copies that folder for each function, and installs the requirements as **Linux** wheels for CPython 3.13 (`manylinux_2_17_x86_64`) even on Windows. That is why Python 3.13 must be first on PATH. Docker is not needed. `rpds-py`, the only compiled dependency, ends up as `rpds/rpds.cpython-313-x86_64-linux-gnu.so`.
- **`tests/test_lambda_artifact.py`** inspects `.aws-sam/build`:
  - the files, no `data/live`, and the ELF and wheel tags of the native extension
  - both handlers importing from the artifact
  - that the artifact matches today's source

  **Rebuild after any change to `backend/` or `data/`**, or this test reports the artifact as stale. It is skipped when there is no build, as in CI.

boto3 is **not** bundled: the Lambda Python runtime provides it. That is the handoff decision; see the open decision in the handoff, §17.7.

### Optional: import check on real Linux (needs Docker)

Windows cannot load the Linux `rpds` library, so the local import test substitutes the venv's copy for that one module. To import the artifact on the real runtime image (it downloads `public.ecr.aws/lambda/python:3.13`):

```powershell
docker run --rm --entrypoint python -v "${PWD}\.aws-sam\build\CoreApiFn:/var/task:ro" public.ecr.aws/lambda/python:3.13 -c "import backend.jobs.handler, backend.api.lambda_entry, rpds, boto3; print('ok', boto3.__version__)"
```

## Deploy (only after the owner approves; not done)

```powershell
sam deploy --template-file .aws-sam/build/template.yaml --stack-name winterway --region ap-southeast-2 --profile winterway --capabilities CAPABILITY_IAM --resolve-s3 --parameter-overrides ScheduleState=DISABLED --no-execute-changeset
```

Review the change set it prints (or in the CloudFormation console), then run the same command without `--no-execute-changeset`. **The schedule stays DISABLED.** Add `AllowedOrigins=https://<amplify-origin>` to `--parameter-overrides` once hosting exists.

### After the first deploy (each step needs approval)

1. **One manual ingestion run.** This is a real Open-Meteo fetch, so it needs the owner's approval:

   ```powershell
   aws lambda invoke --function-name <ForecastIngestionFunctionName> --payload '{"scheduled_time":"2026-12-19T03:00:00Z"}' --cli-binary-format raw-in-base64-out --profile winterway out.json
   ```

   Use the current slot time in UTC. Expect `"outcome": "PUBLISHED"`.
2. **Collect the evidence:**
   - the `published` and `finished` lines from the ingestion log group
   - `aws dynamodb get-item --table-name WinterWayMeta --key '{"pk":{"S":"LIVE#POINTER"}}'`
   - the two objects under `live/` in the bucket
3. **Call the API:** `GET <ApiUrl>/v1/context?mode=LIVE` should answer **503 `RULES_NOT_PUBLISHABLE`** while the release gate is closed. That proves the path, not the data.
4. **Check the failure filters** against real lines: `aws logs test-metric-filter --filter-pattern '"\"outcome\": \"FAILED\""' --log-event-messages "<a logged line>"`.

### Enable the schedule (only with the owner's approval of standing fetches)

Use a stack update, not a console toggle, so the stack does not drift:

```powershell
sam deploy --template-file .aws-sam/build/template.yaml --stack-name winterway --region ap-southeast-2 --profile winterway --capabilities CAPABILITY_IAM --resolve-s3 --parameter-overrides ScheduleState=ENABLED
```

To stop it, run the same command with `ScheduleState=DISABLED`.

**Timing:** `rate(3 hours)` counts from when the schedule is created or enabled, not from midnight. Runs fall at a fixed minute offset within each 3-hour slot (for example 02:41, 05:41 and so on). The handler floors each run's time to its slot (`00`, `03`, `06` … UTC), so each slot is fetched once. If runs should start at slot boundaries, `cron(0 0/3 * * ? *)` does that; changing it is an owner decision.

## Rollback

- **A failed deploy** is rolled back by CloudFormation automatically. If a stack is stuck in `UPDATE_ROLLBACK_FAILED`, use `aws cloudformation continue-update-rollback`.
- **Bad code:** check out the previous commit, rebuild, and deploy it again.
- **Stop ingestion immediately:** deploy with `ScheduleState=DISABLED`.
- **The pointer never goes backwards by design** (a conditional write), so a rollback cannot restore an older snapshot. To withdraw a bad snapshot, an administrator deletes the `LIVE#POINTER` item. The API then answers LIVE with 503 `WEATHER_UNAVAILABLE` until the next good run. Neither function's role can do this.

## Cleanup

`sam delete --stack-name winterway --region ap-southeast-2 --profile winterway` removes the functions, API, schedule, roles, log groups (and their logs) and metric filters.

**The bucket and table are retained** (`DeletionPolicy: RetainExceptOnCreate`), so the run evidence survives. Deleting them is permanent:

```powershell
aws s3 rm s3://<SnapshotBucketName> --recursive --profile winterway
aws s3api delete-bucket --bucket <SnapshotBucketName> --profile winterway
aws dynamodb delete-table --table-name WinterWayMeta --profile winterway
```

`--resolve-s3` also leaves the `aws-sam-cli-managed-default` stack and its artifact bucket. Empty and delete them if no other SAM project uses them.

## Cost

The rough monthly cost is **well under US$1** at hackathon scale. Assumptions: 240 ingestion runs (every 3 h) at about 10 s and 256 MB, 10,000 API requests at about 200 ms and 1024 MB, about 15 MB of logs, and about 12 MB of new snapshots a month. The one custom metric and the alarms fit CloudWatch's always-free allowance unless other work in the account already uses it. Lambda, HTTP API, DynamoDB on-demand, S3 and Scheduler each cost cents or less at these volumes.

The default throttle (5 req/s, burst 10, per route) limits abuse but does not cap spending. With the release gate closed, a month of sustained abuse costs roughly US$35 to 70. With the gate open and uncompressed answers it can reach about US$13 to 18 a day, mostly data transfer. `ApiRateLimit=0` stops it at once. Sydney prices, assumptions and controls: [aws-deployment-architecture-review.md](../docs/evidence/aws-deployment-architecture-review.md). Create a budget that **excludes credits** before deploying.

These are approximate list prices; check them in the AWS Pricing Calculator for `ap-southeast-2`.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `sam build`: "Binary validation failed for python… python3.13" | Python 3.13 is not first on PATH. Put `.venv-sam\Scripts` first. A stale `python3.13` alias (e.g. one pointing to `C:\python313`) is skipped once a working one is found. |
| `scripts.build_lambda`: pip wheel failed | It needs internet access for setuptools. |
| Deploy fails on the `SydneyOnly` rule | The deploy targets the wrong region. Use `--region ap-southeast-2`. |
| `test_lambda_artifact.py` says the artifact is stale | Re-run `scripts.build_lambda` and `sam build`. |
| `GET /v1/assess` answers 404, not 405 | API Gateway answers routes it does not have; only the three routes reach the function. |
| LIVE answers 503 `RULES_NOT_PUBLISHABLE` | Expected: the public release gate is closed (`config/release_gates.json`). |
| LIVE answers 503 `WEATHER_UNAVAILABLE` | There is no pointer yet, or the snapshot failed its checks. The `live_snapshot_unavailable` log line gives the code. |
| The log says `S3_ERROR` for an object that is simply missing | Without `s3:ListBucket` (deliberately not granted), S3 answers AccessDenied, not NoSuchKey, for a missing key. The API still answers 503 as designed. |
| CORS errors in the browser | Set `AllowedOrigins` to the exact origin (scheme, host, port). Do not enable CORS on the HTTP API as well. |
