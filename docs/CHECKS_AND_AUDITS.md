# WinterWay: checks and audits

For the developers working on WinterWay. Written 19 December 2026 for `main` at `eddef5c`; section 11 added on 20 December 2026.
Since 20 December the site is live and its public gate is open (E4, E5), so on AWS check 2.8 answers `REPLAY_UNAVAILABLE`, as locally.
You can use this file on its own. Links go to the [repository](https://github.com/WinterHacksAWS/WinterWay).

**What WinterWay does.** You pick a day, a departure time and a stay. It shows when you pass each part of the
Shimla–Narkanda road, going and coming back, and whether an official source says the road is open.

**What it doesn't do.** It doesn't judge snow, ice or safety, because there is no tested way to. Every result says so.
**The worst bug is one that makes the road look safer than we know.** Section 2 looks for exactly that.

## How to work

- Mark each check **Pass**, **Fail** or **Not run**. "Not run" is a fine answer. A guessed Pass is not.
- Keep proof: the command's output, a screenshot or a link. Hide account numbers, keys and email addresses.
- Check a part that you didn't write yourself.
- Don't weaken or delete a test to make it pass.
- Report with the [form at the end](#report-form).

**Stop and tell the project owner at once if:**

- any result shows an exposure grade, "safe" or "clear", or a trip appears without the exposure notice;
- you find a key, password or token in the repository, a log or a screenshot;
- AWS shows something you didn't expect to be created, or an unexpected cost;
- a check needs you to deploy, fetch a new forecast, open the release gate or turn on the schedule. Only the owner approves these.

| Section | When | Best person |
|---|---|---|
| [1. Before every pull request](#1-before-every-pull-request) | Every time | The author |
| [2. Honesty](#2-honesty) | Now, after any change to results or wording, and on the public website | Someone who didn't build the website |
| [3. Engine and data](#3-engine-and-data) | Now, and after a change in `backend/` or `data/` | Someone who didn't write the engine |
| [4. Website](#4-website) | Now, and on the public website | Anyone with a phone |
| [5. Before deploying to AWS](#5-before-deploying-to-aws) | Before every deployment | The person deploying |
| [6. After deploying to AWS](#6-after-deploying-to-aws) | After every deployment | A second person |
| [7. Security and privacy](#7-security-and-privacy) | Now, and before submitting | Anyone |
| [8. Fog camera](#8-fog-camera) | Now, and on the public website | Someone with an Android phone and an iPhone |
| [9. Submission](#9-submission) | Before sending the form | The owner and one more person |
| [11. Trips between any two places](#11-trips-between-any-two-places-e6) | On the branch `ww/any-route`, before its release | The author, then a reviewer and a person who knows the roads |

## Set up

You need Git, Python 3.13 or newer (3.12 is refused) and Node 24 or newer. In PowerShell:

```powershell
git clone https://github.com/WinterHacksAWS/WinterWay.git
cd WinterWay
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev,gis]"
cd frontend; npm ci; cd ..
```

On Linux or macOS use `source .venv/bin/activate`, and run `npx playwright install chromium` once in `frontend/`.

To run the website, start each of these in its own terminal, then open <http://localhost:5173>:

```powershell
python -m scripts.local_api
```

```powershell
cd frontend; npm run dev
```

## 1. Before every pull request

Run from the repository root with the virtual environment on.

| Check | Command | Pass looks like |
|---|---|---|
| 1.1 Engine tests | `python -m pytest -rs` | No failures. Allowed skips: one test that needs the raw terrain files, and the tests in `test_lambda_artifact.py` if you haven't run `sam build` |
| 1.2 Package starts by itself | `python -m scripts.check_package` | Ends without an error |
| 1.3 Website tests | `cd frontend; npm test; cd ..` | "Generated types match the schema" and no failures |
| 1.4 Browser tests | `cd frontend; npm run test:e2e; cd ..` | Two runs, one for each page, with no failures. Two skipped (they only take screenshots) |
| 1.5 Nothing protected changed | `git diff origin/main --stat -- config contracts data` | Nothing, unless the change is meant and the owner agreed |
| 1.6 No secrets | The two searches in [7.1](#7-security-and-privacy) | Nothing |
| 1.7 GitHub checks | The pull request page | All five are green |

Checks 1.3 and 1.4 cover both pages of the website, the fog camera included.

**The reviewer asks:**

- Could this make missing information look like good news?
- Does it keep official road access separate from weather?
- Does it claim something we haven't tested?
- Do the documents still match the code?

## 2. Honesty

Start the local API first. To check the public website instead, set `$api` to the stack's `ApiUrl`.
This asks for a trip that leaves in one hour:

```powershell
$api = "http://127.0.0.1:8000"
$c = Invoke-RestMethod "$api/v1/context?mode=LIVE"
$leave = [DateTime]::UtcNow.AddMinutes(330 + 60)
$trip = @{
  schema_version = "ww.v1"; context_id = $c.context_id; mode = "LIVE"
  origin_waypoint_id = "SHIMLA"; destination_waypoint_id = "NARKANDA"
  travel_date_local = $leave.ToString("yyyy-MM-dd"); departure_time_local = $leave.ToString("HH:mm")
  timezone = "Asia/Kolkata"; stay_minutes = 120; vehicle_class = "UNSPECIFIED"; selected_delay_min = 0
} | ConvertTo-Json
$r = Invoke-RestMethod "$api/v1/assess" -Method Post -ContentType "application/json" -Body $trip
$all = $r.outbound.traversals + $r.return.traversals
"status        $($r.status), pass $($r.model_pass)"
"exposure      " + (($all | Group-Object exposure_tier | ForEach-Object { "$($_.Name) $($_.Count)" }) -join ", ")
"road access   $($r.access_summary)"
"forecast age  " + (($all | Group-Object freshness | ForEach-Object { "$($_.Name) $($_.Count)" }) -join ", ")
"withheld      " + (($r.withheld_fields | ForEach-Object { if ($null -eq $r.$_) { "$_=null" } else { "$_=" + (ConvertTo-Json $r.$_ -Compress) } }) -join ", ")
"notice        $($r.exposure_notice)"
```

It must print this. Only the forecast age may differ: `FRESH` in the first 7 hours after a fetch, then `STALE`.

```
status        INSUFFICIENT_DATA, pass False
exposure      UNKNOWN 80
road access   UNKNOWN
forecast age  STALE 80
withheld      distance_by_tier_m=null, contiguous_ranges=[], new_high_on_return_m=null, unknown_pair_m=null, delay_cases=[], jrm=null, overrun_result=null, adjustment=null
notice        Winter exposure has not been assessed. WinterWay has no approved exposure rules, so it says nothing about snow, ice or whether the road is safe. Journey times and official road access are shown separately.
```

| Check | How | Pass looks like |
|---|---|---|
| 2.1 No grades | The output above | 80 times `UNKNOWN`. Never `LOW`, `MODERATE` or `HIGH` |
| 2.2 Hidden values aren't zero | The `withheld` line | `null` or `[]`. Never `0` |
| 2.3 The notice comes first | Open the website on a computer and at phone width (375 px) | The amber "Winter exposure not assessed" card is above the times and visible without scrolling |
| 2.4 The notice is printed | Press "Print this plan" and look at the preview | The notice and the print time are on the page |
| 2.5 Road access isn't guessed | Read the road access line | "unverified", and that there is no official confirmation. Never "open" |
| 2.6 An old forecast is called old | When the forecast is `STALE`, read the line under the times, then open "Why this stretch is not assessed" | "It is out of date", and the weather values say "Not available" |
| 2.7 Impossible departures are refused | Pick a time in the past, then one after the forecast ends | A refusal. The old times disappear |
| 2.8 No fake replay | Open `$api/v1/context?mode=HISTORICAL_REPLAY` | `REPLAY_UNAVAILABLE` |
| 2.9 No test data | Open `$api/v1/context?mode=TEST_FIXTURE` | `VALIDATION_ERROR` |
| 2.10 The tests would notice | In `frontend/src/Result.tsx`, change `className="notice"` to `className="notice" hidden`. Run the browser tests, then `git restore frontend/src/Result.tsx` | **Three tests fail**, each at both sizes. If none do, the tests are broken |
| 2.11 Wording | Read every page, error message and document for claims about ice, snow on the road, grip or safety | It only ever says what it does *not* know |

On AWS, 2.8 answers `RULES_NOT_PUBLISHABLE` instead while the release gate is closed.

## 3. Engine and data

| Check | How | Pass looks like |
|---|---|---|
| 3.1 The times are right | Shimla to Narkanda is 60,639.623 m, driven at a steady 28 km/h. Work it out by hand for a 10:00 departure and a 2-hour stay | One way is 2 h 9 min 56.5 s. The website shows arrive 12:09, leave 2:09 pm, home 4:19 pm |
| 3.2 The way back is the same road | Pick a stretch on the website. Compare its length going and coming back | The same stretch, both ways, with two different times |
| 3.3 Same question, same answer | Run the section 2 script. Note `$r.plan_id`, run only its `$r = …` line again, and compare | Identical |
| 3.4 Damaged data is refused | In `data/live/`, open the `payload.json` named by `current.json` and change one digit. Restart the local API and open `/v1/context?mode=LIVE`. Then `git restore` that file | `WEATHER_UNAVAILABLE`. Never a trip made from the damaged file |
| 3.5 The approved rules file is unchanged | `(Get-FileHash config\c1_ruleset.json).Hash` | `1FC9406677325BAED0B5258DA91138C2E81BD557B0A4DBE473CD79D4A3155869` |
| 3.6 No invented road notices | Open the `records.json` under `data/evidence/` | `"records":[]`. Any notice there needs a real official source |
| 3.7 Weather values match the source | **Needs a forecast less than 7 hours old.** Open "Why this stretch is not assessed" for a stretch and find the same weather point and hour in the stored `payload.json`. Its five entries are Shimla, Kufri, Theog, Matiana and Narkanda in that order, with times in Unix seconds | Precipitation and snowfall equal the value at the **end** of the hour used. Temperature lies between the values at its start and end |
| 3.8 Missing hours stay missing | `python -m pytest tests/test_weather.py tests/test_input_integrity.py tests/test_context_build.py` | No failures |

## 4. Website

Automated tests already cover Edge and Chromium, at computer and phone size. These need a person.

| Check | How | Pass looks like |
|---|---|---|
| 4.1 Real phones | Android Chrome and iPhone Safari, on the public address | Everything readable and reachable. Nothing cut off |
| 4.2 Firefox and Safari on a computer | Plan a trip, pick a stretch, print | Works as in Edge |
| 4.3 Keyboard only | Put the mouse away. Plan a trip and choose a stretch | Possible, and you always see where you are |
| 4.4 Screen reader | NVDA on Windows or VoiceOver on Apple | The notice is read before the times. Nobody has tried this yet |
| 4.5 No map background | Block `tiles.openfreemap.org` in the browser's network tools and reload | The road is still drawn and can be picked |
| 4.6 The server stops | Stop the local API and change the plan | "WinterWay's server can't be reached." No old times stay on screen as if current |
| 4.7 Fast changes | Drag the stay slider quickly back and forth | The last choice wins |
| 4.8 Slow connection | Set the browser's network tools to "Slow 4G" | Usable. Write down how long a change takes; one answer is about 223 KB, about 20 KB when the AWS API compresses it (the local API does not) |
| 4.9 Five new people | Ask each: When are you at Theog on the way home? What doesn't WinterWay know? **Is the road officially open?** | At least four find the answers in a minute. Nobody says the road is open. If someone does, the wording is wrong |

## 5. Before deploying to AWS

Commands and setup are in [infra/README](https://github.com/WinterHacksAWS/WinterWay/blob/main/infra/README.md).

| Check | How | Pass looks like |
|---|---|---|
| 5.1 The owner said yes | [decisions.md](https://github.com/WinterHacksAWS/WinterWay/blob/main/docs/decisions.md) | The approval is written down |
| 5.2 You deploy what was reviewed | `git status --short` and `git log -1` | No local changes, and the commit is on `main` with green checks |
| 5.3 Fresh build | `python -m scripts.build_lambda`, then `sam build` as in infra/README | Both succeed |
| 5.4 Template | `sam validate --lint --template infra/template.yaml --region ap-southeast-2` | "is a valid SAM Template" |
| 5.5 Bundle | `python -m pytest tests/test_build_lambda.py tests/test_infra_template.py tests/test_lambda_artifact.py -rs` | No failures **and no skips** |
| 5.6 Starts on real Linux | The Docker command in infra/README | Prints `ok` and a `boto3` version. Write the version down |
| 5.7 Right account | `aws sts get-caller-identity --profile winterway` | The account the owner named, and not its root user |
| 5.8 Budget alert | AWS Budgets | It exists and emails someone who reads it |
| 5.9 Change set | Deploy with `--no-execute-changeset` first and read the list | Only the resources listed in infra/README. On a later deployment, the bucket and table are never replaced or removed |
| 5.10 Schedule | The same list | `ScheduleState` is `DISABLED`, unless the owner approved turning it on |

## 6. After deploying to AWS

**Nobody has run these yet, because nothing is deployed.** Correct this list if a command needs changing.
Words in `<angle brackets>` are stack outputs:

```powershell
aws cloudformation describe-stacks --stack-name winterway --profile winterway --query "Stacks[0].Outputs"
```

### Always

| Check | How | Pass looks like |
|---|---|---|
| 6.1 Bucket is private | `aws s3api get-public-access-block --bucket <SnapshotBucketName> --profile winterway` | All four values are `true` |
| 6.2 Schedule | `aws scheduler get-schedule --name <IngestionScheduleName> --profile winterway --query State` | What the owner approved |
| 6.3 Gate | `curl.exe -s "<ApiUrl>/v1/context?mode=LIVE"` | Gate closed: `RULES_NOT_PUBLISHABLE`. Gate open: a context with the notice |
| 6.4 The API can't write | Ask AWS, as shown under this table | `implicitDeny` four times |
| 6.5 Only our website may call it from a browser | `curl.exe -s -i -H "Origin: https://example.com" "<ApiUrl>/v1/context?mode=LIVE"` | No `Access-Control-Allow-Origin` line. With the real website's address, the line repeats that address |
| 6.6 First request after a quiet hour | `curl.exe -s -o NUL -w "%{time_total}" "<ApiUrl>/v1/context?mode=LIVE"` | Well under 15 seconds, where the function is cut off. Test it with the gate open, because a closed gate answers before the heavy work. On our computer it took 1.7 s, and this Lambda has less power |
| 6.7 Logs are safe | Read `/winterway/winterway/core-api` and `/forecast-ingestion` in CloudWatch | Each line ends in one JSON record. No keys, no account numbers, no Python error dumps |
| 6.8 An error can be traced | Take the reference shown with an error on the website and search the log for it | One match |

For 6.4:

```powershell
$role = aws lambda get-function-configuration --function-name <CoreApiFunctionName> --profile winterway --query Role --output text
aws iam simulate-principal-policy --policy-source-arn $role --action-names s3:PutObject s3:DeleteObject dynamodb:PutItem dynamodb:Scan --profile winterway --query "EvaluationResults[].[EvalActionName,EvalDecision]" --output text
```

### After the first approved forecast fetch

Invoke the function as in infra/README. Only the first of these contacts the weather service.

| Check | Event | Pass looks like |
|---|---|---|
| 6.9 It publishes | The current 3-hour slot | `PUBLISHED`. If it fails with `AWS_UNAVAILABLE`, suspect an old `boto3` first |
| 6.10 The same slot again | The same event | `DUPLICATE_SLOT`, `"provider_calls": 0` |
| 6.11 An older slot | Three hours earlier | `SUPERSEDED`, `"provider_calls": 0` |
| 6.12 A broken event | `{}` | `FAILED`, `INVALID_EVENT`, `"provider_calls": 0` |
| 6.13 Failures are counted | CloudWatch metric `WinterWay/IngestionFailures` | It went up after 6.12. An alarm is in the template; it tells someone only if `AlarmTopicArn` is set |
| 6.14 One forecast everywhere | Compare `snapshot_id` in the log, in the `LIVE#POINTER` item in DynamoDB, and after "forecast" at the foot of page 2 of the planner's Download PDF. The website part needs the gate open | The same ID in all three. **This is the main proof that AWS works. Save it** |

### After the schedule is turned on

| Check | How | Pass looks like |
|---|---|---|
| 6.15 A run nobody started | Wait for the next one and read the log | `PUBLISHED`, with a new slot |
| 6.16 The website follows | Reload it | The new fetch time. It doesn't say that updates are not running |
| 6.17 Cost | AWS Billing on the next day | Cents |

## 7. Security and privacy

7.1 Both searches must print nothing. The first looks at the files, the second at the whole history:

```powershell
git grep -nEI "AKIA[0-9A-Z]{16}|ASIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|gh[pousr]_[A-Za-z0-9]{30,}"
git log --all --oneline -G"AKIA[0-9A-Z]{16}|ASIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|gh[pousr]_[A-Za-z0-9]{30,}"
```

They find only common key formats. If a key was ever pushed, deleting it isn't enough: cancel it where it was made.

| Check | How | Pass looks like |
|---|---|---|
| 7.2 Website packages | `npm audit` in `frontend/` | 0 vulnerabilities, as on 19 December |
| 7.3 Python packages | `python -m pip install pip-audit`, then `python -m pip_audit` | Nothing except perhaps `pip` itself, as on 19 December. Update that with `python -m pip install --upgrade pip` |
| 7.4 Bad requests | Send `/v1/assess` text that isn't JSON, a body over 16 KB, and a stay of 9999 minutes | 400 with a short message. No file paths or code |
| 7.5 Who the website talks to | The browser's Network tab while planning a trip | Only our own address and `tiles.openfreemap.org` |
| 7.6 The local API stays local | `curl.exe -s -H "Host: example.com" "http://127.0.0.1:8000/v1/context?mode=LIVE"` | "This preview answers only to this computer." Never put it behind a tunnel: it skips the release gate |
| 7.7 AWS sign-in | IAM in the AWS console | People sign in with SSO. No long-lived access keys. Amplify holds only `VITE_API_BASE`, which is public anyway |
| 7.8 GitHub | Repository settings | Only the team can write, everyone uses two-step sign-in, and `main` needs a pull request with green checks. The last one is **not set up** |

## 8. Fog camera

The website's second page, at `/fog-camera/`. It is experimental, and must never affect a trip or tell anyone that a
road is clear. The release gate does not cover it, because it shows no trip: once the website is hosted, anyone can open it.

The website's own commands (1.3 and 1.4) test it. The first build downloads two model files and refuses them if they
differ from the ones we tested. To try it, [run the website](#set-up) and choose "Fog camera" at the top.

**On an Android phone:** a camera needs HTTPS or `localhost`. Connect the phone by USB, open `chrome://inspect` on the
computer, forward port 5173, and open `http://localhost:5173/fog-camera/` on the phone. An iPhone needs a real HTTPS address.

| Check | How | Pass looks like |
|---|---|---|
| 8.1 The warning never goes | Tap the picture to hide the controls, go full screen, switch between camera and photo | The "Never drive by this picture" warning strip stays |
| 8.2 Nothing found doesn't mean clear | Point it at an empty wall or thick fog | It never says clear, safe or empty road |
| 8.3 Pictures stay on the device | Open the Network tab, then load a photo and run the camera | No request sends the picture |
| 8.4 Camera refused | Say no to the camera question | A plain message. Photos still work |
| 8.5 Real phones | Android Chrome and iPhone Safari, for ten minutes | Runs without freezing. Write down detections per second, heat and battery use |
| 8.6 Other browsers | Firefox and Safari | Works, or says what is missing |
| 8.7 Real Indian roads | Photos of trucks, buses, auto-rickshaws and walkers in fog. Use your own or openly licensed ones | Write down what it finds and misses. The model doesn't know auto-rickshaws |
| 8.8 Online speed | On the public website: `curl.exe -sI <address>/fog-camera/`, the same for one script in its `assets/` folder, then for `<address>/` | The first two carry both `Cross-Origin-Opener-Policy` and `Cross-Origin-Embedder-Policy`. The trip planner must **not**, because they could block its map. If the first two don't, correct the pattern in `customHttp.yml`. Until then the camera works about three times slower |
| 8.9 Back to the trip | Choose a trip, open the fog camera, then go back with the link at the top | The same trip is still there |

Only a passenger should use it. Never test it while driving.

## 9. Submission

| Check | Pass looks like |
|---|---|
| 9.1 Every claim has proof | Read [SUBMISSION.md](https://github.com/WinterHacksAWS/WinterWay/blob/main/docs/SUBMISSION.md) line by line. Each sentence is something you can show |
| 9.2 AWS | "Deployed" is used only if checks 6.3 and 6.14 passed. Otherwise the text says "not deployed" |
| 9.3 What isn't built | It says that exposure isn't assessed, that there is no replay, and that no official road source is connected |
| 9.4 Video | Under three minutes. Sound and text are clear. No keys, account numbers or email addresses. If it was recorded on your own computer, it says so |
| 9.5 Forecast in the video | Fetched less than 7 hours before recording. Otherwise the temperatures say "Not available" |
| 9.6 Links | The website, video and repository open in a private window, signed out |
| 9.7 It will last | The schedule is on, or a named person fetches a forecast at least every two days. 48 hours after the last fetch, the public website refuses every trip |
| 9.8 Licence and credits | A licence file exists. OpenStreetMap, OpenFreeMap, Open-Meteo, Copernicus and, if it is shown, YOLOX are credited |
| 9.9 Form | Sent once by the owner, before closing time. The receipt is saved |

## 10. Known problems

No need to report these again.

| Problem | Reference |
|---|---|
| No exposure grades, shorter-stay suggestion, delays, day outlook, matrix or replay | Decisions D1, E2, E3 |
| No official road-status source, so road access is always "unverified" | R10 |
| The local API says the update status is `UNAVAILABLE`: it has no pipeline. The AWS status is untested on AWS | Task 5 |
| The stored forecast is out of date | Needs the owner's approval to fetch |
| Temperatures aren't corrected for the height of the road. The website says so | F9 |
| Weak terrain data and tunnels have no rule yet | D4, D5 |
| Indirect Python packages aren't pinned. No Python lint or type check | L12, L16 |
| No licence file | L15 |
| 404, 405 and 500 answers have no `code` | Contract, for the owner |
| The update alarms notify nobody unless `AlarmTopicArn` is set, and have never fired on AWS | `infra/template.yaml` |

## 11. Trips between any two places (E6)

Only on the branch `ww/any-route` until the owner releases it. What and why: [ANY_ROUTE_PRD](ANY_ROUTE_PRD.md), how: [ANY_ROUTE_PLAN](ANY_ROUTE_PLAN.md).
The tests below are copied from section 14 of that PRD. Mark each one with its proof, as everywhere else in this file.
The latest results are in `docs/evidence/any-route-final-report.md`.

| Check | The feature passes when | Pass / Fail / Not run | Proof |
|---|---|---|---|
| AT-01 | For fixed inputs, the Shimla–Narkanda answer is identical before and after the change, apart from the new optional fields. It still works with the area data deleted and with the new gate closed | Pass | `tests/test_pilot_unchanged.py` (all three, including without any area data); `tests/test_area_api.py::test_with_the_gate_open_the_stored_trip_only_gains_the_capability`, `::test_damaged_area_data_is_unavailable_and_the_stored_trip_still_works`. The pilot answers were recorded at `de0fdc8` before any change (`docs/evidence/any-route-baseline.md`) |
| AT-02 | Typing finds Keylong, Keylang, Simla and Narkanda. Two villages with one name are told apart. The browser's network log shows no request while typing | Pass | `tests/test_area_real.py::test_places_are_found_by_their_spellings` (Keylong/Keylang, Simla/Shimla, Narkanda); `tests/test_area_places.py::test_a_repeated_name_carries_its_nearest_town`; `frontend/test/places.test.tsx` search tests; browser `frontend/e2e/any-route.spec.ts` AT-02 (network log empty while typing), desktop and phone |
| AT-03 | Tapping sets From, then To, on a phone-sized and a desktop screen. Tapping again moves the point | Pass, phone by emulation | Browser `frontend/e2e/any-route.spec.ts` AT-03 on the desktop and phone projects. **A real phone: not run (a person)** |
| AT-04 | Places 100 m, 900 m and 3 km from a main road are accepted, accepted with a note, and refused with an offer | Pass | `tests/test_area_api.py::test_distance_to_the_road`; browser `frontend/e2e/any-route.spec.ts` AT-04. The made-up test area's places are 89 m, 963 m and 3,317 m from a road: accepted, accepted with a note, refused with the nearest road offered |
| AT-05 | A place just outside the area is refused. A trip whose road briefly leaves the area is found | Pass | `tests/test_area_api.py::test_outside_the_area_is_refused_but_a_road_may_leave_it`; browser `frontend/e2e/any-route.spec.ts` AT-03 and AT-05 |
| AT-06 | Every step of 200 random roads exists in the stored OpenStreetMap data, goes in an allowed direction, and avoids roads closed to cars | Pass | `tests/test_road_search.py::test_200_random_roads_follow_the_map_and_take_under_half_a_second` (real area: every step exists, allowed direction, allowed road classes only); `::test_every_step_exists_and_goes_the_allowed_way` |
| AT-07 | The same request gives the same key and the same road in two separate processes. A key from an old area version gives `CONTEXT_CHANGED` | Pass | `tests/test_road_search.py::test_the_same_request_gives_the_same_road_in_two_processes`, `::test_real_roads_are_the_same_in_two_processes`; `tests/test_area_api.py::test_an_old_route_key_gives_context_changed` |
| AT-08 | The summary adds up: road lengths to the total, tunnels to the mapped ones, and the highest point to the stored heights | Pass | `tests/test_area_api.py::test_the_road_summary_adds_up`; `tests/test_area_real.py::test_shimla_to_narkanda_climbs_to_the_stored_road_s_highest_point`, `::test_atal_tunnel_stretches_say_they_are_in_a_tunnel` |
| AT-09 | A road over 3,000 m shows the notice. Where a lower road exists, both are offered and the lower one is selected | Pass | `tests/test_area_api.py::test_a_high_road_is_offered_with_the_lower_one_selected`; `tests/test_area_real.py::test_a_road_to_rohtang_pass_carries_the_notice`, `::test_jalori_pass_has_no_lower_road_within_150_km`; browser `frontend/e2e/any-route.spec.ts` AT-09 |
| AT-10 | Mandi to Kullu says the way back differs. Shimla to Rampur doesn't | Pass | `tests/test_area_real.py::test_the_way_back_differs_from_mandi_but_not_from_shimla` (Mandi to Kullu differs, Shimla to Rampur doesn't); `frontend/test/places.test.tsx` way-back wording; browser `frontend/e2e/any-route.spec.ts` AT-10 |
| AT-11 | Trips of 1 km and 200 km are refused. 149 km works. A late trip that runs past the forecast is marked, as today | Pass | `tests/test_area_real.py::test_trip_lengths` (about 1 km and 240 km refused, Mandi to Parwanoo 149.6 km works); `tests/test_area_api.py::test_trip_lengths`, `::test_a_late_trip_past_the_forecast_is_marked_as_today` |
| AT-12 | For three roads, the times match a calculation by hand at 28 km/h | Pass | `tests/test_area_api.py::test_times_are_worked_out_at_28_kmh` (three roads, within 1 s) |
| AT-13 | Terrain with a hole gives "not available" there and nowhere else. Stretches in the Atal Tunnel say they are in a tunnel | Pass | `tests/test_area_terrain.py::test_a_missing_neighbour_stays_a_gap`; `tests/test_area_api.py::test_terrain_gap_and_tunnel`; `tests/test_area_real.py::test_atal_tunnel_stretches_say_they_are_in_a_tunnel` |
| AT-14 | While planning, the server calls no weather, road or search service. A failed fetch leaves the previous forecast in place | Pass, on stand-ins | `tests/test_area_api.py::test_the_server_calls_nothing_while_planning`; `tests/test_area_ingest.py::test_a_failure_leaves_the_old_forecast_in_place`, `::test_nothing_reaches_the_network`. On AWS: not run (AP-22) |
| AT-15 | An old forecast is treated exactly as on the Shimla–Narkanda trip. A missing hour stays missing. A large height difference is mentioned | Pass | `tests/test_area_api.py::test_an_old_forecast_and_a_missing_hour_are_treated_as_today`; `tests/test_area_ingest.py::test_a_failure_leaves_the_old_forecast_in_place`; the height note: `frontend/test/places.test.tsx` (more than 300 m, pinned to config) |
| AT-16 | A test notice on a shared stretch blocks both the stored trip and an area trip over it, and no other trip | Pass | `tests/test_area_api.py::test_a_notice_on_a_shared_road_blocks_both_trips_and_no_other`, `::test_a_set_with_notices_but_no_match_for_the_area_is_refused` (made-up notices in tests only) |
| AT-17 | Every row of section 6 is found on the page for three roads, at both screen sizes | Pass | Browser `frontend/e2e/any-route.spec.ts` AT-17 for Avalon to Cedar, Avalon to Brook and Cedar to Delta, desktop and phone |
| AT-18 | A trip can be planned with the keyboard only. The automatic accessibility check finds nothing serious. A person has tried a screen reader | Pass, screen reader not run | Browser `frontend/e2e/any-route.spec.ts` AT-18 (keyboard only; axe finds nothing at WCAG 2.2 AA, desktop and phone). **A person with a screen reader: not run** |
| AT-19 | After 20 trips, a search of every log finds no position, place name or road key | Pass, locally | `tests/test_area_api.py::test_logs_hold_no_position_place_or_route_key` (20 trips); `tests/test_api_lambda.py` (Lambda logs by name only); `tests/test_area_ingest.py::test_no_forecast_value_or_address_is_logged`. AWS logs: not run (AP-22) |
| AT-20 | Wrong, huge, extra and out-of-range inputs get a 400 with a short message | Pass | `tests/test_area_api.py::test_wrong_huge_extra_and_out_of_range_inputs_get_a_short_400`, `::test_a_wrong_route_key_is_refused` |
| AT-21 | With the gate closed, the new operations answer `AREA_UNAVAILABLE` and the website shows today's planner | Pass | `tests/test_area_api.py::test_with_the_gate_closed_other_roads_are_unavailable`, `::test_the_local_preview_serves_other_roads_with_the_gate_closed_and_the_public_api_does_not`; `frontend/test/places.test.tsx` (gate closed shows today's planner); browser `frontend/e2e/any-route.spec.ts` AT-21 |
| AT-22 | Building the area twice from the same files gives the same version. A changed byte is refused. Sources and licences are on the "Data & sources" page | Pass | `tests/test_area_asset.py::test_building_twice_from_the_same_files_gives_the_same_version`, `::test_a_changed_byte_is_refused`; `tests/test_area_build.py::test_building_again_gives_the_same_bytes`, `::test_the_licences_are_named`; `frontend/test/places.test.tsx` (the Data & sources page) |

Results of 20 December 2026 on the uncommitted branch, Windows, Python 3.13.5, Edge for the browser tests. Commands and counts: `docs/evidence/any-route-final-report.md`.

At least 20 well-known trips are also compared with an outside router and checked by someone who knows the roads (AP-08, `docs/evidence/area-himachal-roads.md`).

## Report form

Copy this into a GitHub issue or a message.

```markdown
Checks done by:
Date and time (India):
Commit (git log -1 --format=%h):
Where: own computer / public website / AWS
Computer, browser, phone:

| Check | Pass / Fail / Not run | What I saw, with a link or screenshot |
|---|---|---|
| 2.1 | | |

For each failure:
- What I did, step by step:
- What I expected:
- What happened:
- Could it make the road look safer than we know? yes / no
```
