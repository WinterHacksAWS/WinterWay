# What to do next

Written 19 December 2026 for `main` at `eddef5c`. This is the current plan; older plans are records.
Update it when a step is finished, and put a link to the proof next to the step.

> **20 December 2026, branch `ww/any-route`.** Some of this page is out of date: the site is live on AWS (E4),
> the public gate is open (E5) and the forecast runs every 3 hours. See [decisions.md](decisions.md) and
> [aws-deploy-2026-12-20](evidence/aws-deploy-2026-12-20.md). For trips between any two places (E6), this page is
> replaced by [ANY_ROUTE_PLAN](ANY_ROUTE_PLAN.md) and [ANY_ROUTE_PRD](ANY_ROUTE_PRD.md).

- New to the project? Read [PROJECT_HANDOFF](PROJECT_HANDOFF.md) first.
- How to check each step: [CHECKS_AND_AUDITS](CHECKS_AND_AUDITS.md).

## Trips between any two places (E6): what people must do, in order

Built on the branch `ww/any-route` on 20 December 2026, **uncommitted**. Every automatic check is recorded in
[any-route-final-report](evidence/any-route-final-report.md), and the acceptance tests in
[CHECKS_AND_AUDITS section 11](CHECKS_AND_AUDITS.md#11-trips-between-any-two-places-e6). Only these steps are left,
and each needs a person:

1. **Owner: read the change and commit it** on `ww/any-route`, using the grouped commands in the final report,
   section 6. Nothing goes into `main` or onto AWS before the current version is submitted and the owner says
   so (AD-2).
2. **Someone who knows the roads: sign off the 24 known trips** in
   [area-himachal-roads](evidence/area-himachal-roads.md) (AP-08). The automatic part passes. The Solan to
   Shimla difference is explained there.
3. **A person with a real phone, then with a screen reader**, plans a trip on another road with the local
   preview (AT-03, AT-18; AP-17 and AP-19). The browser tests cover phone-sized screens by emulation only.
4. **Optional, with the owner's yes to download the Lambda image:** the measurement in the AWS Python 3.13
   container. The command is in [area-performance](evidence/area-performance.md).
5. **Owner: approve the text for CLAUDE.md section 8** in
   [claude-md-section-8-proposal](evidence/claude-md-section-8-proposal.md).
6. **Release (AP-22), each step with the owner's yes**, as in [ANY_ROUTE_PLAN section 8](ANY_ROUTE_PLAN.md#8-releasing-without-breaking-the-live-site):
   1. deploy with both gates as they are and `AreaScheduleState=DISABLED`;
   2. fetch one area forecast;
   3. measure on AWS (the first road search after a quiet hour is the tightest target);
   4. turn on the area schedule (AD-11, AD-13);
   5. deploy the website;
   6. open `any_route_public`.

   Every deployment passes `ScheduleState=ENABLED`, `AllowedOrigins` and `AlarmTopicArn`. To stop the new part:
   `AnyRouteRateLimit=0` stops new road searches and new area contexts at once. A trip already open in a browser tab can still be worked out again (`POST /v1/assess` with its `route_key`) until the gate is closed, so close `any_route_public` too.
7. **After the release (AP-23):** update README, API_REFERENCE and this page to say what is live, with proof,
   and change the home page and About text, which wait for the gate.

## Where we are

| Part | State |
|---|---|
| Trip engine, API and website | Work on your own computer. Tests pass on GitHub |
| AWS code and template | Deployed on 20 December: stacks `winterway` and `winterway-web` in `ap-southeast-2` |
| Public website | Live on a Lambda function URL (E4). It still serves the build of `4fa0345`, before the Daylight design |
| Public release gate | **Open** since 20 December (E5). Every result shows the exposure notice first |
| Winter exposure grades | Not possible now. No evidence for any threshold (decision D1). Every result says so |
| Stored forecast | **Out of date** since about 3:55 am on 19 December, so the website shows trip times but no temperature, rain or snowfall. After 20 December, 20:30 it refuses every departure |
| Fog camera | Part of the website since 19 December, at `/fog-camera/`. Never tried on a real phone |

## Deadlines (India time, from the PRD)

| When | What |
|---|---|
| **Saturday 19 December, 18:00** | Feature freeze. After it, only fixes, checks, deployment, proof and documents |
| **Sunday 20 December, 20:30** | Our own target to submit |
| Sunday midnight | The event closes, according to the PRD. Check the event form for the real time |

## Decisions the owner needs to make

Nobody else can make these. Write each answer in [decisions.md](decisions.md).

| # | Decision | What it blocks | Suggestion |
|---|---|---|---|
| 1 | Which AWS account to use, a budget alert, and permission to deploy with the schedule off | Every AWS step | **Decide first.** AWS use is one of the five judging criteria and there is nothing running to show |
| 2 | One real forecast fetch on AWS | Proof that the AWS part works | Yes, right after the deployment is checked |
| 3 | Host the website on AWS Amplify, which needs access to the GitHub repository | A public address | Yes |
| 4 | Open the release gate | Anyone seeing a trip on the public website | Yes, once steps 1 to 3 pass. The condition, a tested website that shows the notice prominently, is met locally |
| 5 | Turn on the 3-hourly schedule | The scheduled run the PRD asks for, **and a website that still works while judges look at it.** Weather values go after 7 hours without a fetch, and every trip is refused after 48 | Yes, after step 5. Turn it off after judging |
| 6 | Submit with exposure not assessed | The write-up and video | Yes, and say it openly. The alternative would be inventing numbers |
| 7 | Licence for the repository | A complete submission | Choose one. Data under `data/` keeps its own licences |
| 8 | Fetch a new forecast for the local website | Weather values on the local website and in a local video. Checks of them too | Yes, less than 7 hours before recording. Not needed for a video of the public website |
| 9 | Protect `main` on GitHub: pull request and passing checks required | Nothing, but `main` has already been broken once | Yes |
| 10 | Update the status in `CLAUDE.md` §8 | AI tools that read it are told M3 hasn't started | Yes. Text is [below](#text-for-claudemd-section-8) |

## Start now: no approval needed

These four can be done at the same time by different people. They touch different files.
"Task 5" keeps its number from the AWS handover.

### Task A: get ready to deploy

1. Install the AWS tools and build the bundle: [infra/README](../infra/README.md#build-and-validate-local-no-aws-account).
2. Run the Docker import check in the same file. It also prints the `boto3` version AWS provides.
   This is the biggest unknown that can be settled without an account.

**Done when:** `sam validate --lint`, `sam build` and the three Lambda test files pass, and the Docker check prints `ok`.

### Task 5: show real update status

**Done 19 December, not yet deployed or committed.** See [the approach](evidence/t5-live-status-approach.md). The text below is the original task.

The API always says the update status is unavailable. The code that works it out exists
(`live_health` in `backend/jobs/ingest.py`) but nothing calls it. This is feature work, so finish it before the freeze.

1. Agree the approach with whoever wrote the engine. There are two:
   - pass the status into `backend/api/context.py`, as the [AWS handover](AWS_TEAM_HANDOVER.md) describes;
   - or fill it in `backend/api/lambda_entry.py` after `handle()` has answered, which leaves the engine alone.
2. Keep `UNAVAILABLE` when the store can't be read, and never report status in a replay. The status must not change `context_id`.
3. Let the API role read `LIVE#ATTEMPT` in `infra/template.yaml`, and update `test_the_api_is_read_only`.
4. Fix the sentence in `frontend/src/Result.tsx`. Today it says "Automatic forecast updates are not running" for every status
   except `OK`. That is wrong when one update failed or is late. And after a single manual run the status is `OK`, so
   the sentence disappears even though the schedule is off.

**Done when:** tests cover `OK`, `DEGRADED`, `STALE` and `UNAVAILABLE` through the Lambda entry point, and the website has true words for each.

### Task B: run the audits

Run the [checks](CHECKS_AND_AUDITS.md), sections 2 to 4 and 7. The person who checks a part should not be the one who wrote it.

**Done when:** each result table is filled in, with every failure reported or fixed.

### Task C: try the fog camera on real devices

It is now the website's second page, and the website's tests on GitHub cover it. Nobody has tried it on a real phone,
in Safari or in Firefox. Do this before showing it to anyone. See [CHECKS, section 8](CHECKS_AND_AUDITS.md#8-fog-camera).

## After the owner approves: in this order

Each step needs the one before it. Commands for deploying, for the first fetch and for the schedule are in
[infra/README](../infra/README.md). From step 3 on, give **both** `AllowedOrigins` and `ScheduleState` in every deployment,
so that neither can fall back to its default.

### Step 1: deploy with the schedule off

Needs decision 1. Review the change set before running it.

**Done when:** the stack exists, the schedule shows `DISABLED`, and `GET <ApiUrl>/v1/context?mode=LIVE` answers 503
`RULES_NOT_PUBLISHABLE`. That answer is correct while the gate is closed.

### Step 2: fetch one real forecast

Needs decision 2. Invoke the ingestion function once with the current 3-hour slot.

**Done when:** it returns `"outcome": "PUBLISHED"`, and the log lines, the `LIVE#POINTER` item and the two S3 files are saved as proof.

### Step 3: host the website

Needs decision 3. Create the Amplify app for the `frontend` folder:

| Setting | Value |
|---|---|
| Build | `npm ci` and `npm run build`, with Node 24 |
| Output folder | `frontend/dist`. It holds both pages |
| Headers | `customHttp.yml` in the repository root. AWS documents it for Amplify **Hosting** and says the newer "AWS Amplify" ignores it. Run check 8.8 |
| `VITE_API_BASE` | The stack's `ApiUrl`, without a slash at the end. It is read when the site is built, so rebuild after changing it |

Then deploy the stack again with `AllowedOrigins=https://<the Amplify address>`. Without that, browsers block the API.

**Done when:** the public address opens in a private window and shows "WinterWay isn't open to the public yet".

### Step 4: open the release gate

Needs decision 4. The owner makes this change in a pull request:

1. In `config/release_gates.json`, set `open` and `frontend_disclosure_verified` to `true`. Both must be true.
2. Update the tests that expect a closed gate. We tried this in a throwaway copy, without the two packaging test files: nine Python cases and one browser
   test fail, and everything else passes. Make these tests close the gate themselves instead of deleting them, so that a closed gate stays tested.
   - `tests/test_exposure_not_assessed.py` (3 cases)
   - `tests/test_context_build.py` (2), `tests/test_http_api.py` (2)
   - `tests/test_d1_all_unknown.py` (1), `tests/test_api_lambda.py` (1)
   - `frontend/e2e/site.spec.ts`: "while the gate is closed the public site shows no trip". Its server is the `public` case in `tests/e2e_server.py`
3. Record the decision in [decisions.md](decisions.md).
4. Build and deploy again. The gate file travels inside the Lambda bundle, so merging alone changes nothing.

**Done when:** the public website shows a trip, with the exposure notice first, for someone who isn't signed in.

### Step 5: check the public website

Run [CHECKS](CHECKS_AND_AUDITS.md), sections 2, 4 and 6, against the public address.

**Done when:** every check passes or has a recorded reason.

### Step 6: turn on the schedule

Needs decision 5, and [Task 5](#task-5-show-real-update-status) deployed first. Without it the website could not
say what the last update did.

**Done when:** one run that nobody started by hand has published a forecast, and the website shows the same forecast. Save the proof.

### Step 7: record and submit

1. Update [SUBMISSION](SUBMISSION.md): the AWS paragraph, the video script and the checklist. Claim only what has proof.
2. Record the video, under three minutes, less than 7 hours after the forecast was fetched. Later, the
   temperatures in the script show "Not available".
3. Open the website, the video and the repository in a private window.
4. The owner submits the form and keeps the receipt.

## If time runs out

Give up trying the fog camera on real devices (Task C) first, then step 6 together with Task 5. Keep steps 1 to 4, the checks and the video.

Without step 6, say that updates are not automatic. Somebody must then fetch a forecast by hand, with the owner's
approval, at least every two days until judging ends. Otherwise the public website refuses every trip.

If AWS isn't approved or doesn't work by Sunday midday, stop. Fetch a new forecast with the owner's approval, record
the website on your own computer, and say in the video and the write-up that it is not deployed.

## After the event

| Work | Why it waits |
|---|---|
| Turn off the schedule, then keep or delete the AWS stack: [infra/README, Cleanup](../infra/README.md#cleanup) | Judges need it running first |
| Exposure grades, shorter-stay suggestion, delays, day outlook, matrix, replay | They need records of what the road was really like (D1). Official daily NH-5 status would be a start |
| An official road-status source | None is public |
| How rules treat weak terrain data (D4) and tunnels (D5) | Nothing uses shade until there are rules |
| Make trip answers smaller | About 223 KB each. The Lambda API now compresses them to about 20 KB (not yet tried on AWS). Still measure on a slow phone connection |
| Lint and type checks for Python, pinned indirect packages | Audit findings L16 and L12 |
| Error codes for 404, 405 and 500 | A contract change, for the owner |
| Confirm the readings in [decisions.md](decisions.md) marked "to be confirmed by the owner" | For the owner |

## Never do these

- Invent a threshold, a forecast, a closure or a test result.
- Show `UNKNOWN` as low, clear or safe.
- Open the gate, deploy, fetch a forecast or turn on the schedule without the owner's yes.
- Put a key, password or account number in the repository, a chat or a screenshot.
- Say something is deployed or tested without proof.

## Text for CLAUDE.md section 8

For the owner to approve. It replaces everything from "Status on 18 December 2026" down to "Before working on M3…", and keeps the last sentence about thresholds.

```markdown
Status on 19 December 2026 (`eddef5c`):
- M1 is done. M3 is closed under owner exception E3, not as compliant with the PRD.
- The engine, the API and the website work locally. Every exposure grade is UNKNOWN (D1).
- AWS ingestion, the Lambda functions and the SAM template are written and tested with stand-ins. Nothing is deployed, so M0 and M2 are not complete.
- The public release gate is closed. Only the owner opens it.
- The fog camera (`frontend/fog-camera/`) is the website's second page: an experimental addition outside the PRD. It never affects trip results.

Read `docs/NEXT_STEPS.md` for the current plan, `docs/CHECKS_AND_AUDITS.md` for the checks, `docs/decisions.md` for the owner's decisions and `docs/evidence/audit-findings.md` for open findings.
```
