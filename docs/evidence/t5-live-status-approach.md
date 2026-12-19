# T5: serving live update status

Written 19 December 2026. The owner chose the `lambda_entry.py` approach the same day, keeping the engine unchanged.

## Behaviour (T5a)
- `backend/api/lambda_entry.py`: after `handle()` answers, if the reply is a 200 context with `mode` `LIVE`, replace `live_pipeline_health` with `live_health(store, now)` from `backend/jobs/ingest.py`.
- If the store can't be read, keep the `UNAVAILABLE` block already in the reply. The request still succeeds.
- Never for a replay, an assessment or an error reply. `context_id` and every other field stay the same.
- `infra/template.yaml`: the API role may also read `LIVE#ATTEMPT`. It stays read-only.
- Unchanged: `backend/api/context.py`, `backend/domain/`, `contracts/`, `config/`.
- The local API keeps reporting `UNAVAILABLE`: it has no pipeline.

## Wording (T5b)
Health says what the last update did. It can't say whether the schedule is on, so no status claims that updates are automatic or running.

| Status | Sentence |
|---|---|
| `OK` | The last completed forecast update succeeded: *time in India*. |
| `DEGRADED` | The update at *time* failed. This is the earlier forecast, with the last successful update time. |
| `STALE` | The forecast has not been updated in time. |
| `UNAVAILABLE` | The forecast update status is not available. |

If `OK` has no time, say only that the last update succeeded.

## Acceptance
Tests show `OK`, `DEGRADED`, `STALE` and `UNAVAILABLE` through the Lambda entry point, and each sentence on the website. Checks 1.1 to 1.5.
