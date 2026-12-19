# AWS deployment readiness

19 December 2026, evening IST. Supersedes the earlier version of this file. Rationale, costs and findings: [aws-deployment-architecture-review.md](aws-deployment-architecture-review.md). **Nothing is deployed, and no AWS call was made to prepare this.** Every AWS command below runs only after the owner's explicit approval (section 10).

## 1. Fixed for this deployment
| Item | State | Enforced by |
|---|---|---|
| Region | `ap-southeast-2` | A template rule refuses any other |
| Schedule | `DISABLED` | Template default, also passed explicitly |
| Release gate | Closed | Packaged in the bundle; the public API refuses trips with 503 `RULES_NOT_PUBLISHABLE` |
| Forecast fetch | None | Nothing invokes ingestion with a real slot |
| Amplify | Not created | A separate approval |

## 2. Prerequisites
1. **Commit and merge to `main`, with CI green** (check 5.2). Deploy only a reviewed commit.
2. **The owner checks in the AWS console** (not something an agent does):
   - the account number to use;
   - Billing → Credits: the credits' **expiry date** and **which services they cover**;
   - whether the account is on the **free plan or a paid plan**;
   - that the account's region-deny policy exempts global services (IAM, Budgets, Cost Explorer).
3. **The owner creates the budget** (section 5) and turns on Cost Anomaly Detection.
4. Local tools: AWS CLI v2 (present), SAM CLI 1.175.0 (present), Docker Desktop running, Python 3.13 available as `py -3.13`.

## 3. What gets created

Stack `winterway`; a first deployment modifies nothing that already exists.

| Resource | Purpose |
|---|---|
| S3 bucket and bucket policy | Private, encrypted, HTTPS-only live forecast snapshots. Kept on stack deletion, removed on a failed first create |
| DynamoDB table `WinterWayMeta` (on demand) | Pointer to the active snapshot, and the last attempt. Same retention rule |
| Lambda `ForecastIngestionFn`, 256 MB, 360 s, with its async settings (no retries) | Fetch and publish one slot |
| Lambda `CoreApiFn`, 1024 MB, 15 s | `GET /v1/context`, `POST /v1/assess`; read-only |
| HTTP API, `$default` stage, 5 req/s, burst 10, and three Lambda invoke permissions | Public endpoint: two routes plus CORS preflight |
| EventBridge Scheduler schedule (SAM `ScheduleV2`), `rate(3 hours)`, **DISABLED** | Scheduled ingestion, later |
| 3 IAM roles | Ingestion, API, scheduler |
| 3 log groups (14 days), 2 metric filters (`WinterWay/IngestionFailures`), 2 alarms | Logs and failure alerts. A third alarm, for missing runs, exists only when the schedule is enabled |

**Outside the stack:**

| Resource | Note |
|---|---|
| `aws-sam-cli-managed-default` stack | Its versioned artifact bucket holds the deployment bundle (`--resolve-s3`), about 3 MB per deployment |
| The budget and anomaly monitor | Created by the owner |
| An SNS topic, optional | Only if alarm emails are wanted, passed as `AlarmTopicArn` |

## 4. Permissions and security

**The deploying identity** (temporary console session, never root) needs:
- CloudFormation: stacks, change sets.
- IAM: create, delete, tag, put and delete role policies, `PassRole` for this stack's roles; `CAPABILITY_IAM`.
- Lambda: functions, permissions, event invoke config.
- API Gateway v2.
- S3: this bucket and the SAM artifact bucket.
- DynamoDB, EventBridge Scheduler.
- CloudWatch: alarms and metric filters.
- CloudWatch Logs: log groups, plus what **HTTP API access logging** needs: `CreateLogDelivery`, `PutResourcePolicy`, `UpdateLogDelivery`, `DeleteLogDelivery`, `GetLogDelivery`, `ListLogDeliveries`, `DescribeResourcePolicies`, `DescribeLogGroups`.

A console user with administrator rights has all of these. Runtime roles and the security assessment are in the architecture review, section 5.

## 5. Budget (owner, in the console, before deploying)
Billing and Cost Management → Budgets → Create budget → Customize → Cost budget:

| Setting | Value |
|---|---|
| Period | Monthly, recurring |
| Amount | US$20 |
| Scope | All services |
| Advanced options | **Untick Credits** (and Refunds), so usage paid by credits still counts |
| Alerts | Actual 25% (US$5), actual 50% (US$10), actual 100% (US$20), forecasted 80% (US$16), to an email that someone reads |

Also: Cost Anomaly Detection (free) with a daily email, and Billing preferences → Free Tier usage alerts. Budgets without actions are free. Budget data can lag by up to about a day.

## 6. Commands (PowerShell, from the repository root)

### 6.1 Local preparation (no AWS)
```powershell
Set-Location "C:\Users\ANSH DARJI\Downloads\WinterWay"
git status --short                     # must print nothing
git log -1 --format="%h %s"            # the merged, reviewed commit
$env:SAM_CLI_TELEMETRY = "0"
$env:PATH = "$(py -3.13 -c 'import sys,os;print(os.path.dirname(sys.executable))');$env:PATH"
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m scripts.build_lambda
sam validate --lint --template infra/template.yaml --region ap-southeast-2
sam build --template infra/template.yaml --build-dir .aws-sam/build
.venv\Scripts\python -m scripts.build_lambda --check-built .aws-sam/build/ForecastIngestionFn
.venv\Scripts\python -m scripts.build_lambda --check-built .aws-sam/build/CoreApiFn
.venv\Scripts\python -m pytest tests/test_build_lambda.py tests/test_infra_template.py tests/test_lambda_artifact.py -q -rs
docker run --rm --entrypoint python -v "${PWD}\.aws-sam\build\CoreApiFn:/var/task:ro" public.ecr.aws/lambda/python:3.13 -c "import backend.jobs.handler, backend.api.lambda_entry, rpds, boto3; print('ok', boto3.__version__)"
```
**Pass:** no failures, **no skips** in the three bundle files, and `ok` from Docker.

### 6.2 Sign in and confirm identity (approval item A3 onward)
```powershell
aws login --profile winterway
aws sts get-caller-identity --profile winterway   # Account = the approved number; Arn must not end in :root
```
If SAM later fails to read the console session, put temporary credentials in **this window only**, use the commands below without `--profile`, and close the window afterwards:
```powershell
aws configure export-credentials --profile winterway --format powershell | Invoke-Expression
```

### 6.3 Deploy (schedule disabled, gate closed)
```powershell
sam deploy --template-file .aws-sam/build/template.yaml --stack-name winterway --region ap-southeast-2 --profile winterway --capabilities CAPABILITY_IAM --resolve-s3 --tags project=winterway --parameter-overrides ScheduleState=DISABLED ApiRateLimit=5 ApiBurstLimit=10 --confirm-changeset
```
SAM prints the change set and asks before executing. **Answer `y` only if** it lists only the resources in section 3, every action is `Add`, and `ScheduleState` is `DISABLED`.

Give every parameter on **every** later deployment, because omitted ones fall back to template defaults.

### 6.4 Verify (read-only and plain HTTP; no fetch)
```powershell
$o = @{}
aws cloudformation describe-stacks --stack-name winterway --region ap-southeast-2 --profile winterway --query "Stacks[0].Outputs" --output json | ConvertFrom-Json | ForEach-Object { $o[$_.OutputKey] = $_.OutputValue }
$o.IngestionScheduleState                                                                                                  # DISABLED
aws scheduler get-schedule --name $o.IngestionScheduleName --region ap-southeast-2 --profile winterway --query State --output text   # DISABLED (6.2)
aws s3api get-public-access-block --bucket $o.SnapshotBucketName --region ap-southeast-2 --profile winterway                  # four true (6.1)
aws apigatewayv2 get-stage --api-id $o.HttpApiId --stage-name '$default' --region ap-southeast-2 --profile winterway --query DefaultRouteSettings   # 5 and 10
curl.exe -s -i "$($o.ApiUrl)/v1/context?mode=LIVE"                       # 503 RULES_NOT_PUBLISHABLE (6.3)
curl.exe -s -i "$($o.ApiUrl)/v1/context?mode=HISTORICAL_REPLAY"          # 503 RULES_NOT_PUBLISHABLE
curl.exe -s -i -H "Origin: https://example.com" "$($o.ApiUrl)/v1/context?mode=LIVE" | Select-String "Access-Control"   # no output (6.5)
curl.exe -s -o NUL -w "%{http_code} %{time_total}`n" "$($o.ApiUrl)/v1/context?mode=LIVE"   # first call after deploy: cold path to the refusal
$role = aws lambda get-function-configuration --function-name $o.CoreApiFunctionName --region ap-southeast-2 --profile winterway --query Role --output text
aws iam simulate-principal-policy --policy-source-arn $role --action-names s3:PutObject s3:DeleteObject dynamodb:PutItem dynamodb:Scan --profile winterway --query "EvaluationResults[].[EvalActionName,EvalDecision]" --output text   # implicitDeny x4 (6.4)
aws logs filter-log-events --log-group-name $o.CoreApiLogGroupName --filter-pattern REPORT --region ap-southeast-2 --profile winterway --query "events[].message" --output text   # real durations and memory used
```
Then read both function log groups (check 6.7): one JSON record per line, no secrets.

**Optional, separate approval A6: ingestion with an empty event.** It contacts no weather service.
```powershell
aws lambda invoke --function-name $o.ForecastIngestionFunctionName --payload '{}' --cli-binary-format raw-in-base64-out --region ap-southeast-2 --profile winterway out.json; Get-Content out.json
```
**Expected:** `FAILED`, `INVALID_EVENT`, `"provider_calls": 0`. The failure metric rises and the alarm fires, then clears (6.12, 6.13).

### 6.5 Kill switch (stops all API traffic)
- **Fast:** `aws apigatewayv2 update-stage --api-id $o.HttpApiId --stage-name '$default' --default-route-settings ThrottlingRateLimit=0,ThrottlingBurstLimit=0 --region ap-southeast-2 --profile winterway`
- **Lasting:** the 6.3 command with `ApiRateLimit=0 ApiBurstLimit=0`. Without it, the next deployment restores the limits.

## 7. Rollback and cleanup

### Rollback
| Situation | Action |
|---|---|
| A failed first create | Rolls back automatically, and `RetainExceptOnCreate` removes the new bucket and table. Then `sam delete --stack-name winterway --region ap-southeast-2 --profile winterway --no-prompts` and retry |
| A failed update | Rolls back automatically. If stuck: `aws cloudformation continue-update-rollback --stack-name winterway --region ap-southeast-2 --profile winterway` |
| Bad code | Check out the previous commit, repeat 6.1 and 6.3 |
| Abuse or an unexpected cost | Kill switch (6.5) at once, then investigate |

### Cleanup (destroys evidence: save logs and items first)
```powershell
aws logs filter-log-events --log-group-name $o.CoreApiLogGroupName --region ap-southeast-2 --profile winterway > core-api-logs.json
sam delete --stack-name winterway --region ap-southeast-2 --profile winterway --no-prompts
aws s3 rb "s3://$($o.SnapshotBucketName)" --force --region ap-southeast-2 --profile winterway
aws dynamodb delete-table --table-name WinterWayMeta --region ap-southeast-2 --profile winterway
```
Save the ingestion log group the same way before deleting the stack.

Then, if no other SAM project uses it: empty the **versioned** `aws-sam-cli-managed-default` bucket in the S3 console (Empty, which removes all versions), and delete that stack. Remove the Amplify app and SNS topic if they were created. Delete the budget last.

## 8. The 11 AWS-dependent items

Steps, each a separate approval:
- **A** deploy (this request)
- **B** one real fetch
- **C** Amplify hosting
- **D** owner opens the gate
- **E** owner enables the schedule

| Item | A gives | Verification needed | Complete when |
|---|---|---|---|
| R03 ingestion | Function, bucket, table | B: `PUBLISHED`, then the same slot and an older slot refused (6.9–6.11) | B |
| R04 coverage | — | B + D: the API shows the fetched window | E: rolling coverage from scheduled runs |
| R12 deployment, schedule, hosted UI | Stack | B, C, D | C + D + E, with one unattended run |
| R13 failures, demo | Closed-gate answers | C + D: signed-out public flow | C + D |
| R15 real status | Metric and alarms | B + D: status in the context | E: status and logs of one scheduled run |
| T13 cold LIVE flow | — | C + D | **Stays partial:** delays are withheld (E2); needs a real phone |
| T18 real run | — | B: run, duplicate, older slot | E (interrupted publication stays tested with stand-ins) |
| S23 components | Most | C adds Amplify | C **and** the static-data decision (architecture review §6) |
| S24 two-step publication | — | B: objects and pointer agree (6.14) | B |
| S25 run proof | — | B + D | E |
| S26 guardrails | IAM, private bucket, CORS, throttle checked | D: real latency and payloads | D |

**T12** (deployed end to end, not started) completes at C + D. **A alone completes nothing**; after A to E and a commit, at most about 36 of 70 applicable items are complete.

**Still partial or blocked after every AWS step:**
- Exposure items blocked by D1: R06, R09, R16 and their tests and screens.
- Deferred by decision: R05, R14.
- Owner decisions: R02 and T02 (D4, D5); S27 and S28 (contract).
- No official source: R10.
- People and devices: T13, S30, S32.
- Submission: S33.
- The 429 answer without CORS: S29.

## 9. Independent review
Pending: the architecture reviewer and QA review this document, the architecture review and the template changes. Their findings and resolutions will be recorded here.

## 10. Owner approval checklist
| # | Decision | Who acts |
|---|---|---|
| A0 | Commit and merge; CI green | Owner |
| A1 | Account number confirmed; credits' expiry, coverage and account plan checked; region-deny policy exempts global services | Owner, in the console |
| A2 | Budget (section 5), anomaly detection and free-tier alerts created | Owner, in the console |
| A3 | **Approve:** deploy stack `winterway` to `ap-southeast-2` in account ______ with profile `winterway`, schedule `DISABLED`, gate closed, limit 5 per second and burst 10, no forecast fetch | Owner says yes; agent runs 6.2–6.3 |
| A4 | **Approve:** the read-only verification in 6.4 | Same |
| A5 | **Static data:** record option A as an exception, or choose B | Owner |
| A6 | Optional: the empty-event ingestion invoke | Owner |
| Later | One fetch (B), Amplify (C), open the gate (D), enable the schedule (E), an SNS topic for alarms | Each separately |
