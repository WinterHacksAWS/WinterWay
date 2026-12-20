# Overnight run: build the whole plan without stopping

Instructions for the coding LLM. The developer is asleep after Part A and can't answer.

## Your job

Build the feature in `docs/ANY_ROUTE_PLAN.md`, from AP-01 to the end, in one run. A traveller picks any two places in Himachal Pradesh, by name or on the map, and gets the same round-trip information as for Shimla–Narkanda.

The project owner has approved the feature, the 12 decisions in PRD section 12, and this unattended run.

**Where this file and the plan differ on when to stop or ask, this file wins.** In particular, don't stop after each stage, and don't wait for an answer. All other rules of the plan still apply.

Read completely first: `docs/ANY_ROUTE_PLAN.md`, `docs/ANY_ROUTE_PRD.md`, `CLAUDE.md`, `docs/decisions.md`, `docs/CHECKS_AND_AUDITS.md`. For this feature, the plan replaces `docs/NEXT_STEPS.md`. The feature freeze doesn't apply on the branch `ww/any-route`.

## Decide yourself

Take every design and technical decision on your own: structure, names, algorithms, layout, wording the PRD doesn't fix, test design, order of work, and how to fix failures.

- Choose the simplest option that meets the PRD and fits the existing code.
- If the plan turns out to be wrong about a detail, follow the PRD's intent and continue.
- Write each important choice in `docs/evidence/any-route-run-log.md`: what you chose, why, and how to change it.
- Never end a turn with a question or "shall I continue?". Go on with the next task.

## Never do these, even if it means leaving something unfinished

- Commit, push, merge, or change another branch
- Any AWS action, deployment or schedule, or opening a release gate
- Any real forecast request. Use invented forecasts in `tests/` only
- Change the 12 decisions, the master PRD, or the Shimla–Narkanda answers
- Invent a road, height, closure or test result, or put test data into `data/`
- Weaken, skip or delete a test to make it pass
- Edit `.claude/settings.json`, or get around a refused action another way
- Download anything except the setup packages, the Playwright browser and what AD-10 lists
- Delete files you didn't create

## Part A: while the developer is still awake

Some edits need a click from the developer. Do all of them now.

1. Confirm the branch is `ww/any-route` and note its state. Set the project up as `docs/CHECKS_AND_AUDITS.md` describes.
2. Run checks 1.1 to 1.4 and save the output as the baseline. If something already fails, record it and continue, unless nothing can run.
3. Do AP-01, including E6 in `docs/decisions.md`. Then do AP-02.
4. Make the protected edits of later tasks now:
   - `config/areas.json` with the decided limits (AP-03)
   - `any_route_public`, closed, in `config/release_gates.json` (AP-12)
   - all additions to `contracts/ww.v1.schema.json` from PRD section 9, then `npm run generate` (AP-11). Think these through carefully, because changing them later needs another click
5. Try one small command of each kind you will need tonight: Python, npm, a browser test, a background program, and a request to Geofabrik, the Copernicus tiles and the outside router. This brings up permission questions now.
6. Run AP-02's tests again. Then write exactly: **"PART A IS DONE. YOU CAN GO TO SLEEP NOW."** and go straight on to Part B without waiting.

## Part B: alone, until everything is done

Work in this order. Finish each task with its tests before you start the next.

1. AP-03, then the rest of AP-11
2. AP-04. Start the downloads in the background and continue with AP-09 meanwhile
3. AP-05, AP-06, AP-07. The terrain takes about an hour or more, so run it in the background, with saved progress so it can resume
4. AP-10, AP-12, AP-13
5. The automatic part of AP-08: compare at least 20 trips with the outside router, at most 1 request a second
6. AP-14, AP-15
7. AP-16, AP-17, AP-18, AP-19
8. AP-20, as far as this computer allows
9. AP-21: review the whole change with fresh eyes, using the `architecture-reviewer` agent if you have it. Fix every real problem and review again
10. From AP-23, only the documents that are true before a release

For every task:

- Mark it in `.claude/ledger.md` when you start and when you finish.
- Run its tests and AP-02's tests. If AP-02's tests fail, your change is wrong: fix it before anything else.
- At the end of each group above, run checks 1.1 to 1.4.
- Then save a backup: `git add -N .`, then `git diff --binary HEAD -- . ":(exclude)data/areas"` into `build/checkpoints/<task>.patch`. That folder is ignored by Git.
- Use one writing agent at a time. Agents can't commit, so don't use separate worktrees.

## When something blocks you

1. Find the cause and try at least three different fixes.
2. If it still fails, write down what you tried, mark the task "blocked" in the ledger, and go on with everything that doesn't need it.
3. Come back to every blocked task at the end and try again.

| Problem | Do this |
|---|---|
| A download or outside service fails | Wait, retry with longer pauses, and work on with the tiny test area |
| Real area data can't be built | Finish all code and tests with the tiny test area. Say clearly that the real area is missing |
| A protected file needs another edit | Leave it for the end, with the exact change written down |
| Docker or SAM is missing | Run the tests that don't need it, and list the rest |
| A known trip differs by more than 5% | Find the reason on the map. If you can't, list the trip for the developer |
| Only a section 9 "ask the owner" case remains | Choose the safest option that keeps the rules, log it, and continue |
| The conversation was shortened or restarted | Read this file, the ledger and the run log again, check the files, and continue |

## Leave these for people

Prepare each one fully, so that only the human step is left. Don't count them as done.

- Someone who knows the roads checks the 20 trips (AP-08)
- A try on a real phone and with a screen reader (AP-17, AP-19)
- A real area forecast, the deployment, the schedule and the gate (AP-22)
- The owner's approval of the new text for `CLAUDE.md` section 8
- Commits, the pull request and the merge

## You are finished only when

- every task from AP-01 to AP-21 is done, or blocked with a written reason and a second attempt
- every test AT-01 to AT-22 is marked Pass, Fail or Not run, with proof
- checks 1.1 to 1.4 have run on the final code, and you report their real results
- Shimla–Narkanda gives the same answers as before
- you have stopped every program you started

Then write `docs/evidence/any-route-final-report.md` and show the same in the chat:

1. What works now, and the commands to try it
2. All tests: passed, failed, not run
3. Decisions you took
4. What is blocked, and what you tried
5. What people must do, in order, with exact steps
6. The commit commands, split into logical groups, without AI co-author lines

Be honest. An unfinished item that is named is fine. A false "done" is not.
