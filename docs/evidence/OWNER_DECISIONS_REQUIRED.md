# Decisions only the owner can make

19 December 2026. Companion to [END_TO_END_PROJECT_STATUS.md](END_TO_END_PROJECT_STATUS.md) and [END_TO_END_COMPLETION_ROADMAP.md](END_TO_END_COMPLETION_ROADMAP.md). **Nothing here is approved by being listed.** Record each answer in `docs/decisions.md`.

**Dates (PRD 16.3):** internal submission target Sunday 20 December, 20:30 IST; the PRD says the event closes Sunday midnight IST. Check the event form. The stored forecast covers departures only until 20 December, 20:30.

## How D1, E2 and E3 relate
| | What it says | Kind | Effect |
|---|---|---|---|
| **D1** | No exposure threshold is approved; every grade is `UNKNOWN` | Scientific | R06 cannot be met; everything needing a grade is empty |
| **E2** | A rule-free release may be served with exposure results withheld and a mandatory notice (10 conditions) | Safety and scope | Hides delay margin, stay suggestion, tier distances, outlook; forbids unaccepted replays; needs a tested frontend before the gate opens |
| **E3** | M3 is closed with stated gaps: R05, R06, R09, R16, tier distances deferred; R14 not satisfied | Scope record | Changes little by itself; D1, E2 and PRD 6.4 do the blocking |

(The PRD also uses E01 to E09 for old product ideas in section 12. Those are unrelated to exceptions E1 to E3.)

## A. Needed first

### Q1. Commit the work
- **Context:** 27 modified files and about a dozen new paths exist only on this computer. Deployment check 5.2 needs a clean tree on `main`.
- **Yes:** work is safe, reviewable, CI runs on it, deployment can proceed.
- **No:** a disk or tool accident loses it; CI has never run it.
- **Note:** if the repository is public, committing and pushing publishes the PRD. Agents are blocked from commit and push.

### Q2. The stretch comparison (T12)
- **Context:** PRD 9.2 and T15 ask for the two passages of a stretch compared. It was built (`Compare.tsx`), passes component and browser tests, and was not checked by QA because work was stopped for this assessment.
- **Finish:** one QA pass. **Leave:** unreviewed code gets committed. **Remove:** T15 and 9.2 stay partial.

## B. Scope changes (each departs from a recorded decision or the PRD)

### Q3. Historical replay (R14, T17)
- **Needs all of:** change E2 condition 10 and the E3 replay line; decide a replay may be `ACCEPTED` without exposure rules; run it and record inputs and digest (PRD 6.4); change the replay status and pin under `data/`; then website work.
- **Risk:** 22 to 24 January 2026 is the held-out test period of the calibration protocol. Showing it exposes that test to whoever later sets thresholds. Another period needs a new weather download.
- **Approve:** the PRD's main demo exists, with every grade "not assessed"; R14 stays partial (no warning can appear).
- **Decline:** R14 stays unmet; the video uses LIVE only.

### Q4. Day outlook (R05)
- **Needs:** approve a response format (contract change) and change E2's "outlook off".
- **Approve now:** an outlook of all `UNKNOWN`; a weather-only view would be new scope and still not R05.
- **Decline (suggested):** R05 stays deferred until rules exist.

### Q5. Show later-departure times without a margin (part of R09)
- **Needs:** change E2 condition 6 and the response schema.
- **Approve:** users see +30 and +60 minute timings; it is still not R09. **Decline (suggested):** users change the departure time by hand, which works today.

### Q6. Matrix and analytics panel (A01, A06, priority P1)
- **Suggested:** confirm dropped. Without grades they show only `UNKNOWN`.

### Q7. Fog camera (outside the PRD)
- **Keep unlinked (current):** no effect on the trip planner. **Link or show:** needs real-phone checks (section 8) and carries a safety and reputation risk near driving. **Remove:** less to defend.

## C. Scientific decisions

### Q8. How to ever get exposure grades (R06)
- **Options:** (a) obtain official daily NH-5 road status for several winters, including open days, then calibrate; (b) obtain road-surface temperature data; (c) stay `UNKNOWN`.
- **Consequence:** only (a) or (b) can unblock R06, R09 margin, R16 and tier distances. Both are outside this event's time. **Suggested:** (c) now.

### Q9. Weak terrain data (D4), tunnels (D5), temperature height offset (F9)
- Nothing uses them until rules exist. Decide before any threshold is approved.

### Q10. Confirm the readings marked "to be confirmed" in `decisions.md`
- M3 stages 3, 5, 6, 7, 8 and the two M4 API readings; also the seven engineering decisions in `engineering-decisions-19dec.md`. Unconfirmed readings remain the team's interpretation of the PRD.

## D. AWS and release (deferred by you; each is a separate approval)

| Q | Decision | If yes | If no |
|---|---|---|---|
| Q11 | AWS account, budget alert, deploy with schedule `DISABLED` | R12 can progress; small cost | R12, R15, T12 stay unmet; "Built on AWS" cannot be claimed |
| Q12 | One real forecast fetch on AWS | Proof the pipeline works (T18) | Pipeline unproven |
| Q13 | Amplify hosting with repository access, and the allowed origin | A public address | Local demo only |
| Q14 | Open the release gate | Anyone can see a trip, notice first | Public site shows "not open" |
| Q15 | Enable the 3-hourly schedule | Scheduled proof; site keeps working | Site refuses every trip 48 hours after the last fetch |
| Q16 | An SNS topic for the failure alarm | Someone is told | Alarm changes state silently |
| Q17 | After judging: disable the schedule, keep or delete the stack | Cost stops | Charges continue |

## E. Other

| Q | Decision | Note |
|---|---|---|
| Q18 | Fetch a new forecast for the local website | Needed to see weather values, run check 3.7 and record a local video |
| Q19 | Repository licence | Submission item; data keeps its own licences |
| Q20 | Protect `main` on GitHub | `main` has been broken once |
| Q21 | Install `pip-audit` (check 7.3) | A new tool, not a project dependency |
| Q22 | Contract codes for 404, 405, 500 | Contract change; low value |
| Q23 | Confirm team registration, submit once, keep the receipt | PRD 17.2; only you |
| Q24 | Recruit five first-time testers (PRD 1, check 4.9) | Otherwise usability is unmeasured |
| Q25 | Submit with exposure not assessed | The honest option; the alternative is inventing numbers |

| Q26 | Departures the audit found that are not recorded (status report section 7), including assets bundled in the Lambda instead of S3, the scheduler resource type and three contract points | **Fix** (roadmap E02 to E12) or **accept** each in `decisions.md`. Unrecorded departures look like unmet requirements to a reviewer |

**Count: 26 decisions or owner actions.** Q1, Q2 and Q11 (or an explicit "no" to it) determine what happens next.
