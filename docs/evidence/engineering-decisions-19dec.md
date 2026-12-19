# Engineering decisions, 19 December 2026

Made by the orchestrator under the owner's instruction of 19 December to take routine, reversible engineering decisions. None changes scope, scientific rules, the PRD or a release gate.

| # | Decision | Why |
|---|---|---|
| 1 | Make the two journey strips horizontal on a shared chainage axis | PRD 5.3 says so; the vertical layout was never recorded as an exception |
| 2 | Say "map unavailable" when the background map fails, keeping the real road drawn | PRD 11.3. The road is stored data, not a guess |
| 3 | Do not offer a LIVE day that is wholly past | PRD 15, T04: past departure disabled |
| 4 | Flag beside the times when part of the trip is outside the forecast | PRD 6.3 and 11.3 |
| 5 | Treat an update still IN_PROGRESS well past the function timeout as failed (DEGRADED) | PRD 10.2: a failed newer run must show as degraded |
| 6 | If health and context name different snapshots, keep health UNAVAILABLE for that reply | PRD 3.1: one context per view |
| 7 | A stored pointer with no usable folder withdraws LIVE (503), not a 500 | PRD 11.3 |
| 8 | A stale forecast is explained on the page; it does not return `CONTEXT_CHANGED` | PRD 3.1 asks for a reason. A forced reload would repeat forever with a stored forecast, and no contract change is needed |
| 9 | The comparison (T12) is kept unless QA finds a blocking defect | Owner instruction of 19 December |
| 10 | Unsupported weather variables are declared in code per source, leaving `config/` unchanged | PRD 6.1; both current models support snowfall, so requests do not change |
| 11 | Keep route, terrain, replay and evidence bundled in the Lambda, and keep `AWS::Scheduler::Schedule` | Immutable and checksummed either way; fewer moving parts for a first deployment. A recorded departure from PRD 3 and 10 |
| 12 | Compress Lambda API replies when the client accepts gzip | An assessment is about 223 KB, about 20 KB compressed (PRD 10.3). No contract change |
| 13 | Replay, delay timings, default trip and null reasons are not built | They change E2, E3 or the contract, which need the owner's explicit approval |

Not taken on, because they need owner authority: day outlook, replay, stay comparison and delays (E3); exposure rules (D1); a licence; `CLAUDE.md`; `docs/decisions.md`.
