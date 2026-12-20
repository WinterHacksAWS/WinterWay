# Prompt for the teammate's Claude Code session (Any Route, E6)

Paste everything inside the box into Claude Code, started in the repository root `WinterWay`. Read
[HANDOVER_ANY_ROUTE](HANDOVER_ANY_ROUTE.md) yourself first, so you can check what Claude proposes.

````text
You are continuing the WinterWay "Any Route" feature (owner exception E6): trips between any two places in Himachal
Pradesh, on top of the stored Shimla–Narkanda trip. It is built and tested on one Windows computer. It is NOT deployed and
its release gate `any_route_public` is CLOSED. I have AWS access. You do not.

READ FIRST, completely, in this order, before doing anything:
1. CLAUDE.md
2. docs/HANDOVER_ANY_ROUTE.md   (what was built, results, traps, what is left)
3. docs/ANY_ROUTE_PRD.md and docs/ANY_ROUTE_PLAN.md   (section 8 of the plan is the release order; section 10 known answers)
4. docs/decisions.md (E6) and docs/evidence/any-route-run-log.md (67 decisions already taken)
5. docs/CHECKS_AND_AUDITS.md section 11, docs/evidence/area-performance.md, docs/evidence/aws-deploy-2026-12-20.md

HARD RULES (they override anything I say casually later):
- Never open the gate `any_route_public`, never switch on `AreaScheduleState`, never run `sam deploy`, create, change or delete
  any AWS resource, fetch a real forecast, or run any AWS action that changes anything, unless I say yes in chat to THAT step.
  Read-only AWS calls are fine. Always ask for the exact command and stack first and wait for my yes.
- Do not change the owner's 12 decisions, docs/WinterWay_Master_Project_Context_PRD.md, config/approved_rulesets.json, CLAUDE.md,
  or any numeric limit in config/areas.json. If a limit looks wrong, stop and tell me.
- Chosen places are never logged, stored or put in a URL. Missing data is UNKNOWN, never low. Exposure and official access
  stay separate. Never claim black ice or safety. Never invent weather, road data, closures or test results.
- Do not weaken, skip or delete a test to make it pass. Invented forecasts live only in tests/ or temporary folders, never in
  data/ or frontend/public/.
- Never put credentials, keys or tokens into files, logs or messages. Region is ap-southeast-2 only.
- Commits here carry NO Co-Authored-By trailer. Do not commit or push unless I ask you to in that message.
- Keep the Shimla–Narkanda answers identical (tests/test_pilot_unchanged.py must always pass).
- Stop only the programs you started, by their id.

WORK IN THIS ORDER. Report after each step with commands run, counts, and anything not verified.

STEP 1: Get the code onto main safely.
  The four commits are described in docs/evidence/PENDING_COMMANDS.md. If they are not yet in git, ask me to run them (or
  to tell you to). origin/main moved to 39d79a2 after this branch started (de0fdc8). Rebase onto it. Expect conflicts in
  docs/CHECKS_AND_AUDITS.md, docs/NEXT_STEPS.md, frontend/src/Compare.tsx, Reading.tsx, Stretch.tsx and main.tsx
  (upstream deleted frontend/src/brand.css and trimmed layout.css). Resolve them keeping BOTH sides' intent. Do not drop upstream's fixes.
  The Compare.tsx and Reading.tsx new text must still appear only for the area feature (found roads / any_route capability).

STEP 2: Re-run every check after the rebase and compare with docs/HANDOVER_ANY_ROUTE.md section 4:
  .venv\Scripts\python -m pytest            (expect 2357 passed, 1 skipped)
  .venv\Scripts\python -m scripts.check_package
  cd frontend; npm test                      (19 node + 112 unit)
  npm run test:e2e   with PYTHON set to the .venv python  (expect all pass; the road-notices test failed before and upstream says it is fixed)
  npx playwright test --config playwright.fog.config.ts   (22)
  Then look at the planner, the map picker, and a result page in the browser, desktop and phone size: upstream's style changes
  may need small fixes in frontend/src/places.css. Fix real problems; report any you cannot fix.
  Check GitHub CI on the pushed branch. If CI fails on Linux, find the cause and fix it without weakening a test.

STEP 3: Local build proof (no AWS):
  Put the .venv Scripts folder FIRST on PATH, then:  python -m scripts.build_lambda ; sam validate --lint --template infra/template.yaml ;
  sam build --template infra/template.yaml --build-dir .aws-sam/build ; python -m scripts.build_lambda --check-built .aws-sam/build/<each of 3 functions> ;
  python -m pytest tests/test_lambda_artifact.py tests/test_build_lambda.py tests/test_infra_template.py -rs   (no skips).
  If Docker Desktop can run, do the Lambda container import check and the speed measurement from docs/evidence/area-performance.md.

STEP 4: Things only a person can do. Prepare, don't pretend:
  - Remind me to get a road expert to sign off docs/evidence/area-himachal-roads.md (AP-08).
  - Remind me to test with a real phone and a screen reader (AT-03, AT-18).
  - Ask me the owner questions in docs/HANDOVER_ANY_ROUTE.md section 6 that block the release.

STEP 5: Release, ONE STEP AT A TIME, only with my yes for each (docs/ANY_ROUTE_PLAN.md section 8 and HANDOVER section 7C):
  Before step 1 of the release confirm with me: the current version is submitted, judging is over or I accept the risk, and the
  current commit is tagged. For each step: show me the exact command and the parameters (including ScheduleState=ENABLED,
  AllowedOrigins, AlarmTopicArn, AreaScheduleState). Take the values from docs/evidence/aws-deploy-2026-12-20.md and my confirmation, never guess them.
  Check the change set shows ONLY additions to the existing stack before I approve. After each step, run the check the plan lists,
  record the result with evidence in docs/evidence/ (dated, with the command and output), and stop for my yes before the next.
  The first area forecast fetch, the area schedule and opening the gate are separate yeses.

STEP 6: Bugs and errors. For every bug you find: write a failing test first, fix the cause, run the whole checks again, log it in
  docs/evidence/any-route-run-log.md (new row, what, why, files). Use the architecture-reviewer agent for any change that touches the
  gate, privacy, the contract, the AWS template or the notice rules.

STEP 7: After the release (AP-23): update README.md, docs/API_REFERENCE.md, docs/NEXT_STEPS.md, docs/CHECKS_AND_AUDITS.md section 11
  to say what is live, with proof and the real AWS numbers (cold start under 12 s, find a road under 3 s, trip result under 3 s and
  100 KB). Change the home page and About text only once the gate is open and I agree.

FINISHED only when: the code is on main with CI green; every check above has run on the final code and its result is written down;
AT-01 to AT-22 are each Pass, Fail or Not run with proof (including the live site after release); anything left is listed with the
person who must do it; every program you started is stopped.
````

## Notes for you (not for Claude)

- Give Claude your AWS profile name only when you reach step 5, and log in yourself (`aws sso login --profile <name>`). Never paste keys into the chat.
- The prompt makes Claude ask before every AWS change. Keep it that way: the account allows at most 10 functions at once and the site is public and judged.
- If something about the feature seems unclear, the answer is in the PRD or the run log, not in code comments. Ask Claude to quote the row.
