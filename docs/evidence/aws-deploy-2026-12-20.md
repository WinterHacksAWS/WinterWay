# AWS deployment evidence, 20 December 2026 (IST)

Runbook sections 2 to 4. Code at `4fa0345`. Deployed with `ScheduleState=DISABLED`; no weather has been fetched.

## Outputs

| Item | Value |
|---|---|
| AWS account ID | `795161838952` |
| Stack | `winterway`, `ap-southeast-2`, `CREATE_COMPLETE` |
| `ApiUrl` | `https://b5iwp03pi5.execute-api.ap-southeast-2.amazonaws.com` |
| `SnapshotBucketName` | `winterway-snapshotbucket-scubjzpeb6go` |
| `MetaTableName` | `WinterWayMeta` |
| `ForecastIngestionFunctionName` | `winterway-ForecastIngestionFn-05QWVrIYiXXz` |
| `CoreApiFunctionName` | `winterway-CoreApiFn-dQNMdvarO1C0` |
| Ingestion log group | `/winterway/winterway/forecast-ingestion` |
| API log group | `/winterway/winterway/core-api` |
| Access log group | `/winterway/winterway/http-api-access` |
| Alarm email topic | none; alarms change state and nobody is told |

## Checks

- Before deploying: template valid, build succeeded, 2169 tests and the package check passed.
- Bucket: all four Block Public Access settings on, AES256 encryption, no objects.
- Table: `ACTIVE`, on demand.
- Functions: Python 3.13. Ingestion 360 s / 256 MB, API 15 s / 1024 MB.
- Schedule: `DISABLED`, `rate(3 hours)`.
- Alarms: failure and error, both `OK`. The missing-run alarm is only created when the schedule is on.
- `GET /v1/context?mode=LIVE` at 2026-12-20T01:40 IST: 503 `RULES_NOT_PUBLISHABLE`, correlation id `err-bbcb368a9e444bb09e294d9094f761d7` (expected while the release gate is closed).

## Problem met

The first two change-set attempts for SAM's upload bucket failed with "The security token included in the request is invalid". After a fresh `aws login` it worked.

## First real ingestion (runbook sections 5 and 6)

One manual invocation, approved in chat, slot `2026-12-19T18:00:00Z`.

- Result: `PUBLISHED`, 3 provider calls, 7.0 s, 100 MB of 256 MB used.
- Invocation id `7f7180c3-a5e8-4b04-a1ee-8f243222fc39`, correlation id `ingest-20261219T180000Z-7f7180c3-a5e`.
- Snapshot `gfs_global-20261219T16Z-edecf1a15f71`, model run started 2026-12-19T12:00Z, coverage 2026-12-19T16:00Z to 2026-12-21T21:00Z.
- Log lines `started`, `published` and `finished` are present.
- `LIVE#POINTER`: published 2026-12-19T20:11:35Z, folder `gfs_global-20261219T16Z-edecf1a15f71/2026-12-19T201132Z`, manifest SHA-256 `80256327861cc7aab6fc29b2731b8f4d304cf96c588be597aef8f9aeeadffe7f`.
- Objects under that folder in `live/`: `manifest.json` (1710 bytes), `payload.json` (10111 bytes).
- Metric filter tested with sample lines: the failure filter matched only the `FAILED` line. A second filter matches `invocation_refused` events.
- Alarms afterwards: both `OK`.
- API at 2026-12-20T01:41 IST: 503 `RULES_NOT_PUBLISHABLE`, correlation id `err-6fb841d3ad3f4398856b06d8c12900b5`.

## Website hosting attempts (runbook section 7)

- Amplify Hosting, Sydney: the console refused to create the app with "You've reached the maximum number of apps for your account", although the account has no Amplify apps and the quota is 25. The organisation's service control policy also denies Amplify in `us-east-1` and `ap-south-1`.
- CloudFront and S3 (`infra/web.yaml`, stack `winterway-web`), approved by the owner in chat as a replacement: the distribution was refused with "Your account must be verified before you can add new CloudFront resources. To verify your account, please contact AWS Support", request id `69ca9ad3-4295-430a-a96f-bc942c0797b3`. The stack rolled back and its record was deleted. Its empty bucket `winterway-web-sitebucket-aofewid5tzgu` was kept by its retain policy.
- Likely the same cause for both: Amplify Hosting serves through CloudFront. Not confirmed.

## Website on a Lambda function URL (decision E4)

- Stack `winterway-web` (`infra/web-lambda.yaml`), Node.js 22 on arm64, function `winterway-web-WebsiteFn-U9pRgwofFanM`.
- Address: `https://j4wjg4iosnitsibmcuhe53rus40asuxl.lambda-url.ap-southeast-2.on.aws/`
- Built from `4fa0345` with `VITE_API_BASE=https://b5iwp03pi5.execute-api.ap-southeast-2.amazonaws.com`.
- Local routing test before deploying: both pages 200, `/fog-camera` redirects, path escapes 404, POST 405.
- Live: `/` and `/fog-camera/` 200 with gzip; camera headers only on `/fog-camera/`; the 20.2 MB model downloaded in full (6.4 s).
- Backend redeployed with `AllowedOrigins` set to that address and `ScheduleState=DISABLED`. The API answered with `access-control-allow-origin` for it.
- In a browser: the trip planner shows "WinterWay isn't open to the public yet"; the only console error is the expected 503; no CORS error. The fog camera page loads with `crossOriginIsolated` true and `isSecureContext` true (check 8.8). Camera not tried on a phone.

## Schedule turned on (runbook section 9)

- Approved in chat on 20 December 2026, with the default `rate(3 hours)`, 360 s timeout, 3 fetch attempts and 0 retries.
- Backend redeployed at about 02:29 IST with `ScheduleState=ENABLED` and the same `AllowedOrigins`.
- `IngestionScheduleState` output and the schedule itself: `ENABLED`, `rate(3 hours)`.
- The missing-run alarm was created. All three alarms `OK` at 02:33 IST.
- Still to check: the first scheduled run (expected about 05:30 IST) logs `PUBLISHED` and moves the pointer on.

## Failure alerts by email (runbook section 3a)

- SNS topic `arn:aws:sns:ap-southeast-2:795161838952:winterway-alerts`, one email subscription (the account holder's address, not recorded here). Confirmation pending when set up.
- Backend redeployed with `AlarmTopicArn` set, keeping `ScheduleState=ENABLED` and `AllowedOrigins`. All three alarms now notify the topic; all `OK`; schedule still `ENABLED`.
- Every later deploy must pass all three: `ScheduleState`, `AllowedOrigins` and `AlarmTopicArn`. A parameter left out returns to its default.

## Public release gate opened (decision E5, runbook section 10)

- Owner approval in chat on 20 December 2026. Gate change in commit `4acef83` on branch `release/open-public-gate`.
- Tests: all Python tests pass except the two "artifact is not stale" checks, which failed only until the rebuild; after it the 84 packaging and template tests pass. Browser tests: 44 passed, 2 skipped.
- Backend rebuilt from `4acef83` and redeployed with `ScheduleState=ENABLED`, `AllowedOrigins` and `AlarmTopicArn`. Schedule still `ENABLED`, alarms `OK`.
- `GET /v1/context?mode=LIVE`: 200 (19.6 KB gzip) instead of 503.
- Live website, not signed in: Shimla to Narkanda and back on Mon 21 Dec, 09:00, 2 h stay. The yellow "Winter exposure not assessed" notice comes first, then the times (back 3:19 pm), "Official road access: unverified", and "Weather forecast fetched Sun, 20 Dec, 1:41 am".

## Full test suite after these changes

2169 passed (12 min 9 s; the machine was also deploying).

## Not done

Docker import check, runtime boto3 version check, first scheduled run, release gate, fog camera on a real phone.

## Second deployment: redesigned website and any-route code (20 December 2026, 16:49–16:52 IST)

- Owner approval in chat: "Deploy both now". Change sets were reviewed first, and the same change sets were then run.
- Source: `main` at `c1d9aa2`, whose GitHub run passed. The build marker says "with uncommitted changes" because three new files in `docs/` were present; they are not in either package.
- Backend stack `winterway`: 14 resources added, 7 changed, none removed or replaced. Kept `ScheduleState=ENABLED`, `AllowedOrigins` and `AlarmTopicArn`. New: `AreaScheduleState=DISABLED`.
- Website stack `winterway-web`: only the function's code changed. Built with the same `VITE_API_BASE`.
- E6 says the any-route code goes on AWS only after submission. The owner was told, and approved it with the feature switched off: the gate `any_route_public` is closed and its forecast schedule is off.

### Checks

- Local: 219 packaging, template and API tests passed. 5 could not run because `osmium` is not installed on this PC.
- Live: `/`, `/home.html`, `/fog-camera/` and the 20.2 MB model answered 200. The API answered context and a trip with the right CORS header.
- Browser, desktop and phone size: "Plan a trip" opens the planner, and the trip for 21 December, 09:00, 2 h shows home at 3:19 pm. The any-route controls are not shown. No console errors seen.
- All five alarms `OK`. No errors in the API or website logs, apart from one refused request sent on purpose.
- **Unattended scheduled runs:** `PUBLISHED` at 05:29, 08:29, 11:29 and 14:29 IST on 20 December.

### Problems seen

- The home page is 2.4 MB compressed. It took 14.4 s on the first request and 3.5 to 4.0 s afterwards.
- On a first visit the planner's map stayed blank for about 10 s, without the road line. Map tiles started after 4.6 s on a later visit. Measured in an automated browser, not on a real phone.
- The home page says "This preview uses archived forecasts", but the planner uses the live forecast.
- The Road notices page offers a "Sample notices" switch with invented notices. They are labelled as fictional.

Not checked: a real phone, the PDF download, the fog camera with a camera or photo, Firefox and Safari.

## Third deployment: exposure grades, and fixes (20 December 2026, 18:36–18:38 IST)

- Asked for by the owner in chat: "solve all the bugs and make everything streamlined and then deploy it properly to aws".
- Source: `main` at `4044fa1` plus the fixes below, committed afterwards. The build marker therefore says "with uncommitted changes".
- Backend stack `winterway`: 8 resources modified, none added, removed or replaced. Website stack `winterway-web`: only the function's code.
  `ScheduleState=ENABLED`, `AllowedOrigins`, `AlarmTopicArn` and `AreaScheduleState=DISABLED` passed and kept.
- New for visitors: winter exposure graded by the snowfall rule (E7). `any_route_public` is still closed.

### Bugs fixed

| Bug | Cause | Fix |
|---|---|---|
| The map never showed a grade, a restriction or an official closure in its own colour | The sunlight code repainted the whole road in one blue | It no longer touches the trip's road. A browser test counts the coloured pixels |
| Each trip took 3.6 times longer once grades were on (0.14 to 0.51 s on one PC) | Hill shade was worked out for all 26 drives compared, though only the chosen trip shows it | Worked out for the chosen trip only. 156 answers, old against new code, are identical |
| GitHub's checks failed on `main` | Some tests still expected the rule-free release, the 150 km limit and the old page. Slow trips caused the rest | Tests updated; see above |
| The PDF of a trip on a found road ran to a third page and cut off the last town's name | New text on page 2; the name was always placed to the right | Shorter map there; the name moves to the left at the edge |
| The home page was 2.4 MB before anything could show | Pictures and fonts were inside the page | The build gives them their own files (`frontend/home-page.ts`). The page is now 234 KB |
| The home page said it used "archived forecasts" and that exposure isn't assessed | Old text | Corrected |
| Road notices offered invented sample notices | Part of the design | Removed: only official notices are listed |

### Checks

- Local: 2,318 Python tests passed. One speed test failed only while six ran at once, and passes alone. 32 bundle tests and 66 template and
  package tests passed, 124 website tests, 94 browser tests and 22 fog camera tests.
- The new code was run on the forecast stored on AWS before deploying.
- Live, in a new browser each time, from one connection in India:

| What a visitor waits for | Before | After |
|---|---|---|
| Home page title | 2.9 to 3.2 s | 1.3 to 1.7 s |
| "Plan a trip" from the home page, until the outcome | not measured | 2.4 s |
| The same, until the road is on the map | not measured | 2.8 s |
| Planner opened directly, until the road is on the map | 5.7 to 7.8 s | 5.3 to 7.2 s |

- 8 visitors at once: all 32 requests answered, the slowest in 3.1 s, and none refused by Lambda's limit of 10.
- API: 58 answers, the middle one 81 ms and the slowest 1.1 s, a cold start. All five alarms `OK`.
- A fifth scheduled forecast run published at 17:29 IST.

Not checked: a real phone, the fog camera with a camera or photo, Firefox and Safari.
