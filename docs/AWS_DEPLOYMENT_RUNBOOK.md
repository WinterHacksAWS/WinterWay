# WinterWay AWS deployment runbook

The exact order for deploying WinterWay to AWS. It is a checklist: tick each box as you go, and fill in the evidence table in section 12.

**Status when written:** nothing is deployed. Every command below is taken from `infra/README.md`, `docs/AWS_TEAM_HANDOVER.md` and `docs/NEXT_STEPS.md`, and checked against `infra/template.yaml` on `main`. None of it has been run against AWS. The Lambda packaging, IAM rules, conditional writes and metric filters have only been tested locally (moto, stubs). Expect to debug the first deploy.

**Rules for everyone using this file**

- Run everything from the repository root in PowerShell.
- Never put AWS keys, tokens or account secrets in the repository, `samconfig.toml`, `.env`, a screenshot or a chat message. Sign in with SSO.
- Region is always `ap-southeast-2` (Sydney). The template refuses any other region.
- Every step marked **[APPROVAL]** needs the project owner's yes first, from the owner and not from a document.
- Do not claim a step is done without the evidence in section 12 (CLAUDE.md: "Never claim deployment or testing without actual evidence").
- The public release gate stays **closed**. Only the owner opens it (section 10).

## Contents

0. Decisions the owner must make first
1. Install the tools
2. Build and check locally (no AWS cost)
3. Deploy the backend with the schedule off
4. Verify what was created
5. One approved manual ingestion
6. Collect the evidence
7. Host the website on Amplify
8. Let the website call the API
9. Turn on the schedule
10. Open to the public (owner only)
11. Rollback, cleanup and cost
12. Evidence table
13. Troubleshooting
14. Known risks

---

## 0. Decisions the owner must make first

Nothing is created until these are settled.

| # | Decision | Default in the repo | Owner's answer | Date |
|---|---|---|---|---|
| 0.1 | AWS account to use (a dedicated or sandbox account) | none chosen | | |
| 0.2 | Region | `ap-southeast-2` (fixed) | | |
| 0.3 | Budget alert amount | none set. Normal cost is under about US$1 a month; about US$100 if the API throttle were saturated all month | | |
| 0.4 | **[APPROVAL]** Deploy the stack | not deployed | | |
| 0.5 | **[APPROVAL]** First real weather fetch from Open-Meteo | not run | | |
| 0.6 | Alert email for failed ingestion | none | | |
| 0.7 | Bundle boto3, or rely on the Lambda runtime's copy | runtime copy (not bundled) | | |
| 0.8 | **[APPROVAL]** Standing fetches every 3 hours (schedule ON) | `DISABLED` | | |
| 0.9 | Schedule style: `rate(3 hours)` or fixed `cron(0 0/3 * * ? *)` | `rate(3 hours)` | | |
| 0.10 | Confirm defaults: 360 s timeout, 3 fetch attempts, 0 retries, bundled route data | as listed | | |
| 0.11 | Numeric exposure thresholds (decision D1) | none; every exposure grade is UNKNOWN | | |
| 0.12 | Opening the public release gate | closed | | |

- [ ] 0.1 to 0.7 answered before section 3
- [ ] 0.8 to 0.10 answered before section 9
- [ ] 0.11 and 0.12 answered before section 10

---

## 1. Install the tools (once, on the deploying machine)

Python 3.13 environment for the project (skip if `.venv` already exists):

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev,gis]"
```

A separate environment for the SAM CLI:

```powershell
py -3.13 -m venv .venv-sam
.venv-sam\Scripts\python -m pip install "aws-sam-cli==1.175.0"
```

AWS CLI v2: install from AWS's MSI, then:

```powershell
aws --version
```

Sign in with SSO (this stores no long-lived keys in the repo):

```powershell
aws configure sso --profile winterway
```

```powershell
aws sso login --profile winterway
```

```powershell
aws sts get-caller-identity --profile winterway
```

- [ ] `aws --version` prints version 2
- [ ] `get-caller-identity` shows the **account the owner approved in 0.1**. If it shows another account, stop.
- [ ] `.venv-sam\Scripts\sam --version` prints 1.175.0

---

## 2. Build and check locally (no AWS cost)

Use SAM from the SAM environment and switch its telemetry off:

```powershell
$env:SAM_CLI_TELEMETRY = "0"; $env:PATH = "$PWD\.venv-sam\Scripts;$env:PATH"
```

Stage the Lambda bundle:

```powershell
.venv\Scripts\python -m scripts.build_lambda
```

Validate the template:

```powershell
sam validate --lint --template infra/template.yaml --region ap-southeast-2
```

Build both functions:

```powershell
sam build --template infra/template.yaml --build-dir .aws-sam/build
```

Run the packaging and template tests:

```powershell
.venv\Scripts\python -m pytest tests/test_build_lambda.py tests/test_infra_template.py tests/test_lambda_artifact.py -q
```

Run the whole suite and the package check:

```powershell
.venv\Scripts\python -m pytest -q
```

```powershell
.venv\Scripts\python -m scripts.check_package
```

- [ ] `sam validate --lint` says the template is valid
- [ ] `sam build` says "Build Succeeded"
- [ ] the three packaging tests and the full suite pass
- [ ] If `test_the_artifact_is_not_stale` fails, the build is old: repeat `scripts.build_lambda` and `sam build`, then run the test again

**Docker check (recommended, never run so far).** Start Docker Desktop, then run the real-Linux import check and the runtime boto3 version check. The exact command is in `infra/README.md`, in the section on the optional Docker check.

- [ ] Docker check run. Result and the runtime's boto3 version: ______________
- [ ] If that boto3 is too old for the S3 "write only if absent" check, tell the owner and settle decision 0.7 before section 5

---

## 3. Deploy the backend with the schedule off

**3a. Optional alert topic.** The stack can notify an existing SNS topic when ingestion fails. Without one, the alarms only change state and nobody is told.

```powershell
aws sns create-topic --name winterway-alerts --region ap-southeast-2 --profile winterway
```

```powershell
aws sns subscribe --topic-arn <TopicArn> --protocol email --notification-endpoint <alert email> --region ap-southeast-2 --profile winterway
```

Click the confirmation link that arrives by email. If you create a topic, add `AlarmTopicArn=<TopicArn>` to **every** `--parameter-overrides` below. A deploy that leaves a parameter out resets it to its default.

- [ ] topic created and email confirmed, or "no topic" recorded here: ______________

**3b. Review the change set.** This creates nothing. Read the list of resources it would create.

```powershell
sam deploy --template-file .aws-sam/build/template.yaml --stack-name winterway --region ap-southeast-2 --profile winterway --capabilities CAPABILITY_IAM --resolve-s3 --parameter-overrides ScheduleState=DISABLED --no-execute-changeset
```

`--resolve-s3` also creates a small SAM-managed bucket for the code upload. That is expected.

- [ ] The change set lists: one S3 bucket and policy, one DynamoDB table, three log groups, two metric filters, three alarms, three IAM roles, two Lambda functions, one HTTP API, one schedule
- [ ] The schedule is `DISABLED`
- [ ] Nothing unexpected appears, such as a second table, a public bucket or an IAM user

**3c. Deploy. [APPROVAL: decision 0.4]**

```powershell
sam deploy --template-file .aws-sam/build/template.yaml --stack-name winterway --region ap-southeast-2 --profile winterway --capabilities CAPABILITY_IAM --resolve-s3 --parameter-overrides ScheduleState=DISABLED
```

**3d. Record the outputs.**

```powershell
aws cloudformation describe-stacks --stack-name winterway --region ap-southeast-2 --profile winterway --query "Stacks[0].Outputs"
```

- [ ] Stack status is `CREATE_COMPLETE`
- [ ] Outputs copied into section 12: `ApiUrl`, `SnapshotBucketName`, `MetaTableName`, `ForecastIngestionFunctionName`, `CoreApiFunctionName`, the three log group names

---

## 4. Verify what was created (still no live data)

| Check | Expected | Done |
|---|---|---|
| S3 bucket | Block Public Access on, encryption on | [ ] |
| DynamoDB `WinterWayMeta` | exists, on demand | [ ] |
| Both Lambda functions | Python 3.13, handlers and timeouts as in `docs/AWS_INGESTION_HANDOFF.md` §17.2 | [ ] |
| `IngestionScheduleState` output | `DISABLED` | [ ] |
| Three CloudWatch alarms | exist (failure, error, missing) | [ ] |

Call the API:

```powershell
Invoke-WebRequest -Uri "<ApiUrl>/v1/context?mode=LIVE" -UseBasicParsing -SkipHttpErrorCheck
```

(On Windows PowerShell 5.1, which has no `-SkipHttpErrorCheck`, use `curl.exe -i "<ApiUrl>/v1/context?mode=LIVE"`.)

- [ ] The answer is **503 with code `RULES_NOT_PUBLISHABLE`**. This is correct while the release gate is closed. A 5xx with any other code means something is wrong: see section 13.

---

## 5. One approved manual ingestion (first real data)

**[APPROVAL: decision 0.5]** This makes a real call to Open-Meteo. Do not retry blindly: every attempt is a real fetch.

Work out the current 3-hour UTC slot and write the payload to a file (this avoids PowerShell quoting problems):

```powershell
$h = [int]([DateTime]::UtcNow.Hour / 3) * 3; $slot = [DateTime]::UtcNow.Date.AddHours($h).ToString("yyyy-MM-ddTHH:00:00Z"); '{"scheduled_time":"' + $slot + '"}' | Set-Content -Encoding ascii payload.json
```

Invoke the ingestion function:

```powershell
aws lambda invoke --function-name <ForecastIngestionFunctionName> --payload file://payload.json --cli-binary-format raw-in-base64-out --region ap-southeast-2 --profile winterway out.json
```

```powershell
Get-Content out.json
```

- [ ] `out.json` contains `"outcome": "PUBLISHED"`
- [ ] If it says `FAILED` or `REFUSED`, read the ingestion log group first (section 13), fix the cause, and only then invoke again
- [ ] Delete `payload.json` and `out.json` afterwards, or keep them only in `docs/evidence/`. They hold no secrets.

---

## 6. Collect the evidence

Save every item below in `docs/evidence/` with the date.

1. **Logs.** The `started`, `published` and `finished` lines from the ingestion log group (section 12 has its name).
2. **Pointer.** The DynamoDB pointer item:

```powershell
aws dynamodb get-item --table-name WinterWayMeta --key '{\"pk\":{\"S\":\"LIVE#POINTER\"}}' --region ap-southeast-2 --profile winterway
```

3. **Objects.** The two objects under `live/` in the bucket:

```powershell
aws s3 ls s3://<SnapshotBucketName>/live/ --region ap-southeast-2 --profile winterway
```

4. **Metric filter.** Prove the failure filter matches a real failure line:

```powershell
aws logs test-metric-filter --filter-pattern '"\"outcome\": \"FAILED\""' --log-event-messages "<a logged line>" --region ap-southeast-2 --profile winterway
```

5. **Alarms.** A screenshot or CLI output of the three alarms in state `OK` or `INSUFFICIENT_DATA`.
6. **API.** The 503 `RULES_NOT_PUBLISHABLE` answer from section 4, with its time.

- [ ] all six saved
- [ ] No file contains a key, token or password (search before committing)

---

## 7. Host the website on Amplify

The repository already has `amplify.yml` and `customHttp.yml`. The build produces both pages: the trip planner and the fog camera.

1. In the Amplify console choose **Host web app**, then **GitHub**, then `WinterHacksAWS/WinterWay`, branch `main`.
2. Tick **monorepo** and set the app root to `frontend`.
3. Set the environment variable `VITE_API_BASE` to the stack's `ApiUrl`, **without a trailing slash**. It is read when the site is built, so rebuild whenever it changes.
4. Use Amplify **Hosting**, not the newer "AWS Amplify" product, because the newer one ignores `customHttp.yml`, which holds the fog camera's required headers.
5. Save, deploy, and note the address, for example `https://main.<id>.amplifyapp.com`.

- [ ] The build succeeded in Amplify
- [ ] Amplify address recorded in section 12
- [ ] Check 8.8 in `docs/CHECKS_AND_AUDITS.md` run: the fog camera's headers arrive

---

## 8. Let the website call the API

Without this step browsers block the API. Redeploy the stack with the website's origin. Keep the schedule off, and add `AlarmTopicArn` if you used one.

```powershell
sam deploy --template-file .aws-sam/build/template.yaml --stack-name winterway --region ap-southeast-2 --profile winterway --capabilities CAPABILITY_IAM --resolve-s3 --parameter-overrides ScheduleState=DISABLED AllowedOrigins=https://<amplify-origin>
```

- [ ] Open the Amplify address in a private window. It shows **"WinterWay isn't open to the public yet"**. That is correct while the gate is closed.
- [ ] The browser console shows no CORS errors
- [ ] The fog camera page at `/fog-camera/` loads

---

## 9. Turn on the schedule

**[APPROVAL: decisions 0.8, 0.9, 0.10]** Every run fetches real weather, every 3 hours, until switched off.

```powershell
sam deploy --template-file .aws-sam/build/template.yaml --stack-name winterway --region ap-southeast-2 --profile winterway --capabilities CAPABILITY_IAM --resolve-s3 --parameter-overrides ScheduleState=ENABLED AllowedOrigins=https://<amplify-origin>
```

- [ ] Output `IngestionScheduleState` is `ENABLED`
- [ ] After the next 3-hour slot, one scheduled run is in the log with `PUBLISHED`, and the pointer's time has moved on
- [ ] Alarms are still `OK`

To switch it off again, repeat the same command with `ScheduleState=DISABLED`.

---

## 10. Open to the public (owner only)

1. The owner approves the numeric exposure thresholds (decision D1). Until then **every exposure grade stays UNKNOWN**, and no real segment may be classified.
2. The owner changes `config/release_gates.json` in a pull request.
3. Redeploy the backend, then rebuild the website.
4. Run the browser tests against the live site and save the results in `docs/evidence/`.

- [ ] Owner's written approval of the thresholds attached
- [ ] Pull request merged by the owner
- [ ] Live-site tests pass

---

## 11. Rollback, cleanup and cost

- **Roll back a bad deploy:** redeploy the last good build, or delete the stack:

```powershell
sam delete --stack-name winterway --region ap-southeast-2 --profile winterway
```

- **Kept on purpose:** the S3 bucket and DynamoDB table survive `sam delete`, so data is not lost by accident. Delete them by hand only when you are sure.
- **Also delete** the SAM-managed upload bucket and the SNS topic if you created them, when the project is finished.
- **Emergency stop for the API:** deploy with `ApiRateLimit=0 ApiBurstLimit=0`. That blocks every request.
- **Cost:** under about US$1 a month in normal use. Set the budget alert (decision 0.3) before deploying.

More detail is in `infra/README.md`.

---

## 12. Evidence table

Fill this in as you go. Do not paste secrets.

| Item | Value | Date | Who |
|---|---|---|---|
| AWS account ID | | | |
| Stack name | `winterway` | | |
| Region | `ap-southeast-2` | | |
| `ApiUrl` | | | |
| `SnapshotBucketName` | | | |
| `MetaTableName` | `WinterWayMeta` | | |
| `ForecastIngestionFunctionName` | | | |
| `CoreApiFunctionName` | | | |
| Ingestion log group | | | |
| API log group | | | |
| Amplify address | | | |
| Runtime boto3 version | | | |
| First ingestion outcome | | | |
| Pointer item saved at | | | |
| Schedule turned on | | | |
| Release gate opened | | | |

---

## 13. Troubleshooting

| Symptom | Likely cause and what to do |
|---|---|
| `sam deploy` says the template refuses the region | You are not on `ap-southeast-2`. Pass `--region ap-southeast-2` and use a profile for that account. |
| `AccessDenied` on deploy | The SSO role lacks CloudFormation, IAM, Lambda, S3, DynamoDB, Scheduler or API Gateway rights. Ask the account admin. |
| Stack already exists in `ROLLBACK_COMPLETE` | Delete it with `sam delete`, then deploy again. The fixed table name allows only one stack per account and region. |
| Ingestion: `FAILED` | Read the ingestion log group. Typical causes: Open-Meteo unreachable, an unexpected provider answer, or a boto3 too old for the conditional write. Fix, then invoke once more. |
| Ingestion log says `S3_ERROR` for a missing object | The role deliberately has no `s3:ListBucket`, so a missing object is reported as `S3_ERROR`. Check the object name. |
| API returns 503 `RULES_NOT_PUBLISHABLE` | Correct while the release gate is closed. |
| API returns 5xx with another code | Read the API log group and the access log group, and compare with `docs/AWS_INGESTION_HANDOFF.md` §17. |
| API returns 429 | The throttle (`ApiRateLimit`, `ApiBurstLimit`) is working. |
| API Gateway answers 404 with a short body | The route is not one of `GET /v1/context` or `POST /v1/assess`. |
| Website shows a network error | `AllowedOrigins` does not match the site's address exactly (scheme and host, no slash at the end), or `VITE_API_BASE` was wrong when the site was built. Fix and rebuild. |
| Fog camera does not work | `customHttp.yml` headers were not applied. You may be on the newer "AWS Amplify" and not Amplify Hosting. |
| `test_the_artifact_is_not_stale` fails | The built package is old. Repeat `scripts.build_lambda` and `sam build`. |
| After a deploy, a setting went back to its default | A parameter was left out of `--parameter-overrides`. Repeat the deploy with all of them. |

---

## 14. Known risks

- **Never run on AWS.** Everything here was verified locally only. Expect to debug the first deploy.
- **Docker import check not run** on Linux yet.
- **Runtime boto3 version unverified.** Check it in section 2.
- **Conditional writes** (S3 "write only if absent", DynamoDB) were tested with moto only.
- **One stack per account and region**, because the table name is fixed.
- **Not built or not proven yet:** the public replay, delay and shorter-stay comparisons on real data, and real tier distances (deferred by owner exception E3).
- **Exposure stays UNKNOWN** until the owner approves numeric thresholds (D1). Do not work around this.
- **`docs/PROJECT_HANDOFF.md` §J** describes AWS from before Tasks 3 and 4 and is out of date. Prefer this runbook, `infra/README.md` and `docs/AWS_TEAM_HANDOVER.md`.
