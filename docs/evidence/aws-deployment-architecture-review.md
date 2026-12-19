# AWS deployment: architecture review

19 December 2026, evening IST. Independent review of the earlier readiness plan against Master PRD 3.0 (§3, §10, §10.1–10.3, §11.3, §15.1), `docs/decisions.md`, `infra/template.yaml` and the code. **No AWS call of any kind was made.** Prices come from AWS's public, unauthenticated price-list files for `ap-southeast-2`, downloaded 19 December 2026 (`pricing.us-east-1.amazonaws.com/offers/v1.0/aws/<service>/current/ap-southeast-2/index.json`). Companion: [aws-deployment-readiness.md](aws-deployment-readiness.md).

## 1. Verdict
The architecture is sound and small: two Lambda functions, one HTTP API, one private bucket, one on-demand table, one schedule, least-privilege roles. Normal operation costs well under US$1 a month. **The real financial risk is abuse of the public API once the release gate is open**, because answers are large and data transfer dominates. The earlier plan understated that risk and had a budget that would not have warned in time. Both are fixed below.

## 2. Findings on the earlier plan

| # | Severity | Finding | Resolution |
|---|---|---|---|
| 1 | High | A default budget measures cost **after** credits. With US$100 of credits the bill stays at US$0, so the alert fires only once the credits are gone | Budget must **exclude credits** (§5 of the readiness document) |
| 2 | High | Abuse cost was modelled loosely. Sydney prices: HTTP API US$1.29 per million, logs US$0.67 per GB, data out US$0.114 per GB. An uncompressed assessment is 223 KB; at the old limit of 10 requests a second per route, an open gate could cost about **US$25 a day**, using the credits in about 4 days | Throttle lowered to 5 per second, burst 10, as parameters; a tested kill switch; tighter budget (§4) |
| 3 | Medium | It suggested reserved concurrency as a cap. A new account can have a total concurrency limit of 10, and any reservation then fails the deployment. It also does not cap data transfer | Removed |
| 4 | Medium | The deployer permission list missed what HTTP API access logging needs: `logs:CreateLogDelivery`, `PutResourcePolicy`, `UpdateLogDelivery`, `DeleteLogDelivery`, `GetLogDelivery`, `ListLogDeliveries`, `DescribeResourcePolicies`, `DescribeLogGroups` | Added |
| 5 | Medium | Bucket and table were `Retain`, and the table has a fixed name, so a failed first deployment leaves a table that blocks every retry | `RetainExceptOnCreate` |
| 6 | Medium | The schedule used plain `AWS::Scheduler::Schedule`; PRD §10 names SAM `ScheduleV2` | Converted to a `ScheduleV2` event, same behaviour (§6) |
| 7 | Medium | The local profile uses an `aws login` console session. SAM CLI's bundled SDK may not read that credential type, and no fallback was given | `aws configure export-credentials` fallback |
| 8 | Low | `AllowedOrigins=""` in PowerShell does not pass an empty value cleanly | Omitted (the default is empty) |
| 9 | Low | The `{}` ingestion invoke was bundled into the deployment approval. It contacts no weather service, but it does invoke ingestion | A separate approval line |
| 10 | Low | Normal cost was overstated (US$1–3). CloudWatch's always-free tier covers 10 custom metrics and 10 alarms; Lambda and 100 GB of transfer have always-free allowances | Corrected to about US$0.25–1 |
| 11 | Low | Only functions were tagged | `--tags project=winterway` at deploy, for cost tracking |
| 12 | Low | Cleanup missed that SAM's artifact bucket is versioned, so `aws s3 rm --recursive` does not empty it | Cleanup corrected |
| 13 | Low | The API function had 512 MB. It is CPU-bound: at 1024 MB it runs about twice as fast for about the same cost per request | 1024 MB; confirm from real REPORT lines after deployment |
| 14 | Info | The account's policy denies other regions. If it does not exempt global services (IAM, Budgets), role or budget creation fails | Check before deploying (owner checklist) |
| 15 | Info | Compression cannot be checked while the gate is closed: error replies are not compressed | Check at the gate-opening stage |
| 16 | Info | AWS WAF does not attach to HTTP APIs, so throttling is the only built-in rate defence | Accepted; documented |

## 3. Optimised architecture
| Component | Setting | Why |
|---|---|---|
| `CoreApiFn` | Python 3.13, x86_64, **1024 MB**, 15 s, no reservation | CPU-bound; lower latency at the same cost. x86 kept: the native `rpds` library is built and Linux-tested for x86, and arm64 would save cents |
| `ForecastIngestionFn` | 256 MB, 360 s, no retries | Network-bound; covers 3 provider attempts |
| HTTP API | Default route limit **5 per second, burst 10**, parameters `ApiRateLimit`, `ApiBurstLimit`; 0 shuts it | Demo traffic needs far less; halves worst-case abuse; one-step stop |
| S3 bucket | Private, SSE-S3, TLS only, owner-enforced, `RetainExceptOnCreate` | Unchanged except safe retries |
| DynamoDB | On demand, two items, `RetainExceptOnCreate` | Pennies; safe retries |
| Schedule | SAM `ScheduleV2` on the ingestion function, `rate(3 hours)`, **DISABLED**, existing scheduler role | PRD wording; same resource underneath |
| Logs | Text format, 14 days | The failure metric filters match text lines; JSON format would escape them |
| Alarms | Failed or refused run; timeout or crash; missing runs only when the schedule is on | Within the 10-alarm free tier |
| Static data | Bundled in the Lambda package | See §6; an owner decision |

Rejected as not worth it now: reserved concurrency, arm64, a WAF (not available), a custom domain, versioned buckets, S3 for static data (§6).

## 4. Cost model (Sydney, 30-day month)

Unit prices from the price list: Lambda US$0.20 per million requests and US$0.0000166667 per GB-second; HTTP API US$1.29 per million; CloudWatch logs US$0.67 per GB ingested, metrics US$0.30, alarms US$0.10 each; DynamoDB US$0.1425 per million read units, US$0.71 per million write units; S3 US$0.025 per GB-month, US$0.0055 per 1,000 writes; data out US$0.114 per GB beyond the 100 GB free; Scheduler US$1.20 per million beyond 14 million free; Amplify build US$0.01 per minute, served US$0.15 per GB, stored US$0.023 per GB.

**Assumed, to be measured after deployment:** a refused request takes about 25 ms and an assessment about 100 ms at 1024 MB; about 1 KB of logs per request.

### Normal use
| Phase | Monthly estimate |
|---|---|
| Deploy and test, gate closed (a few hundred requests, a handful of deployments) | under US$0.10 |
| Live: schedule on (240 runs), gate open, 1,000 site visits (about 6,000 API calls, compressed) | about US$0.25 |
| Same, if the account's CloudWatch free tier is already used elsewhere | about US$0.90 (1 metric, 3 alarms) |
| Amplify within the above: 5 builds of 3 minutes, 0.5 GB served | about US$0.25 |

**Credits:** at this rate US$100 lasts far beyond the event. **The real limits are the credits' expiry date, which services they cover, and abuse.**

### Abuse at the limit
Cost per million requests: refused (gate closed) **US$2.73**; compressed assessment **US$6.25**; uncompressed assessment **US$29.39**, of which US$25.42 is data transfer; uncompressed context **US$11.40**.

| Scenario, sustained | Per day at 5/s (new) | US$100 lasts | Per day at 10/s (old) |
|---|---|---|---|
| Gate closed, one route | US$1.18 | about 85 days | US$2.36 |
| Gate closed, both routes | US$2.36 | about 42 days | US$4.72 |
| Gate open, compressed assessments | US$2.70 | about 37 days | US$5.40 |
| Gate open, uncompressed assessments | US$12.70 | **about 8 days** | US$25.40 |
| Gate open, both routes uncompressed | US$17.60 | **about 6 days** | US$35.20 |

"Both routes" assumes the limit applies to each route separately (AWS's documentation does not say). Throttles are best-effort targets, not guarantees. Free tiers are ignored, which makes these figures conservative.

**Controls, in order:** lower limits (done); a budget that excludes credits; free Cost Anomaly Detection; the kill switch (`ApiRateLimit=0`, or the one-line CLI change in the readiness document). Budget data lags by up to about a day, so the limit is what keeps one unnoticed day cheap.

**If the account is on AWS's free account plan** (offered to new accounts since July 2025) rather than a paid plan, AWS stops services rather than billing when credits run out, which would also stop the demo. Check the plan and credit expiry in Billing before approving.

## 5. Security assessment
| Area | Assessment |
|---|---|
| Exposure | Public, unauthenticated API with no personal data, accounts or writes. The gate refuses trips before reading weather data |
| IAM | Ingestion: read and write `live/*`, two table items, own logs. API: read only. Scheduler: invoke ingestion only, trusted only from this account. No wildcards, deletes or listing (tested) |
| Data | Encrypted at rest; TLS enforced on the bucket; immutable snapshot keys; checksums verified before use; the pointer never moves backwards |
| Tampering | Only the ingestion role can write the pointer; the API refuses unknown folders and checksum mismatches (503) |
| Rate abuse | Best-effort throttle and kill switch; no WAF possible |
| Logs | No request bodies; the access log omits client IP (privacy, but harder abuse forensics; add `$context.identity.sourceIp` if needed) |
| CORS | Exact-origin allow-list in the function. Gateway-generated 429 answers carry no CORS header (known) |
| Supply chain | One pinned runtime dependency; `boto3` comes from the Lambda runtime (1.43.127 in the Linux image; confirm on AWS) |
| Credentials | Temporary console session, not root by the local setting; nothing stored in the repository |
| Amplify, later | Limit the GitHub app to this repository; add security headers in Amplify's custom headers after testing that the map still loads |

## 6. Departures from the PRD
### Scheduler type: resolved
The template now uses a SAM `ScheduleV2` event, as PRD §10 names it. Underneath it is the same `AWS::Scheduler::Schedule`, with the same role, retries, input and `DISABLED` default. No owner acceptance is needed. The cadence stays `rate(3 hours)`, counted from when the schedule is enabled. `cron(0 0/3 * * ? *)` would align runs to slot starts; that is optional.

### Static data in the Lambda package: owner decision
PRD §3 and §10 put route and terrain objects, their manifest and the replay assets in private S3. Today they are bundled in the function package, with checksums verified at load and recorded in `winterway-build.json`.

| Option | Effect | Cost and risk |
|---|---|---|
| **A. Record an exception (recommended)** | Static data versioned with the code; no S3 reads at cold start; the API role reads only `live/*` | The PRD text differs; changing the route needs a redeployment (route versions change rarely) |
| B. Move static data to S3 | Matches the PRD | An upload step SAM does not provide, a wider API role, slower cold starts, new failure modes, about half a day of work and tests, just before deployment |
| C. Copy to S3 as a record only | Looks compliant | Two copies that can diverge; misleading. Not recommended |

**Not accepted on your behalf.** Choosing A means one entry in `docs/decisions.md`.

## 7. What deployment actually completes
**Deployment alone completes none of the 11 AWS-dependent items.** It proves the infrastructure exists and refuses correctly. Each item needs further, separately approved steps (readiness document, section 8). After every step, R06, R09, R16 and the other evidence-blocked items stay unmet.

## 8. Independent review
The architecture reviewer and QA checked this document, the readiness document and the template changes. Their findings and resolutions are recorded in section 9 of the readiness document.
