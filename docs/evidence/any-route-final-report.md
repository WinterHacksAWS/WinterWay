# Any Route: final report

20 December 2026, branch `ww/any-route` (started from `de0fdc8`), nothing committed, nothing deployed, no AWS action, no real forecast fetched, no gate opened.
Windows 11, Python 3.13.5, Node, Edge. Raw logs of the last run: `build/any-route/final/` (not in git).

## 1. What works, with commands

| Command | Shows |
|---|---|
| `.venv\Scripts\python -m scripts.local_api` and `cd frontend; npm run dev` | The website offers any two places in Himachal Pradesh (the preview skips the gates). A trip result needs an area forecast, which only the scheduled function fetches, so the result says `WEATHER_UNAVAILABLE` locally |
| `.venv\Scripts\python -m scripts.measure_api --area` | Speed and size on the real area with an invented forecast in a deleted temporary folder |
| `.venv\Scripts\python -m scripts.build_area` | Builds the area again: the same version and the same bytes |
| `.venv\Scripts\python -m scripts.build_lambda`, then `sam build` with Python 3.13 first on the PATH | The three Lambda bundles (checked, 25 MB each) |

AP-01 to AP-21 are done, apart from the people's parts below. AP-22 (release) is for the owner. AP-23 is done as far as it can be before a release.
Details: `.claude/ledger.md`. How it works and what is left: [HANDOVER_ANY_ROUTE](../HANDOVER_ANY_ROUTE.md).

## 2. Tests: passed, failed, not run

| Check | Result |
|---|---|
| 1.1 `python -m pytest` | 2,357 passed, 1 skipped (raw terrain tiles not on this computer), 0 failed |
| 1.2 `python -m scripts.check_package` | Passed |
| 1.3 `npm test` | 19 node + 112 unit tests passed |
| 1.4 `npm run test:e2e` | 84 passed, 2 skipped, **2 failed**: `site.spec.ts` "road notices list the trip's own notices…", desktop and phone. They failed the same way before any change (recorded in `any-route-baseline.md`). `origin/main` commit `39d79a2` says it fixes this: re-check after rebasing |
| Fog camera suite | 22 passed |
| `sam validate --lint`, local `sam build`, artifact tests | Valid; built; 51 passed, no skips |
| Shimla–Narkanda same answers | Yes: `tests/test_pilot_unchanged.py` passes, also with `data/areas` deleted |

**AT-01 to AT-22:** all marked in `docs/CHECKS_AND_AUDITS.md` section 11 with the test that proves each. All 22 Pass automatically.
**Not run, needing a person or AWS:** a real phone (AT-03), a screen reader (AT-18), the road expert's check (AP-08), AT-14 and AT-19 on AWS, the speed measurement in the Lambda container and on AWS.

## 3. Decisions taken

67 rows in [any-route-run-log](any-route-run-log.md). Ones the owner should know:
- Rows 48 to 67: two independent architecture reviews (13 findings, then 6 more). One blocker (a notice that named no OSM way was silently ignored on area roads), now refused. The rest are fixed or kept with a reason.
- Row 52: I had added a 5 km "same name is the same town" rule that no owner decision covered. Removed; only the owner's 300 m remains.
- Row 45: the new routes' limit is 1 a second in bursts of 3 as the PRD says (it was 2 and 2).
- Row 53: the new height, tunnel and map-services text appears only for the area feature, so today's pages don't change before release.
- Rows 6 and 60: `allowed_values` carries the nearest road point. **Owner to confirm.**

## 4. Blocked, and what was tried

| What | Tried | Left |
|---|---|---|
| Speed measurement in the AWS Python 3.13 container | 1) `docker info`: engine not running. 2) WSL: only Docker's own distribution, no Python. 3) Measured the same requests on this computer instead, labelled so | A person runs the command in `area-performance.md` with Docker on, after allowing the image download |
| Local `sam build` | First failed ("Binary validation failed for python3.13"; the failure also emptied `.aws-sam/build`). Fixed by putting the project's Python 3.13 first on the PATH | None. Written down in the handover |
| Commit and push | The session's settings deny `git commit` and `git push` | Four prepared commits: `docs/evidence/PENDING_COMMANDS.md` |

## 5. What people must do, in order

1. Run the four commits, rebase onto `origin/main` (it moved to `39d79a2`; six files overlap), re-run the checks, push. [PENDING_COMMANDS](PENDING_COMMANDS.md)
2. Road expert signs off the 24 trips ([area-himachal-roads](area-himachal-roads.md)).
3. A real phone and a screen reader.
4. The owner answers the questions in HANDOVER section 6 (CLAUDE.md section 8 text, `allowed_values`, AD-13).
5. Optional: the container measurement.
6. The release, one step at a time with the owner's yes each (HANDOVER section 7C).
7. After the release: update README, API reference, NEXT_STEPS and the home page and About text.

## 6. Commit commands

Four commits, no AI co-author line, in [PENDING_COMMANDS](PENDING_COMMANDS.md): area data and road search; API, forecast job and AWS template; website; documents.
