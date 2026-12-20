# Any Route baseline: checks 1.1 to 1.4 before any change

Run on 20 December 2026, about 05:46 to 05:51 India time, on the branch `ww/any-route` at `de0fdc8`
(= `origin/main`), before any file was changed. Windows 11, Python 3.13.5, Node 24. Full logs were in `build/any-route/baseline/`.

| Check | Result |
|---|---|
| 1.1 `python -m pytest -rs` | **2 failed**, 2166 passed, 1 skipped (raw terrain tiles not on this machine) |
| 1.2 `python -m scripts.check_package` | Pass |
| 1.3 `npm test` | Pass: generated types match, 19 node tests, 84 vitest tests |
| 1.4 `npm run test:e2e` | **2 failed**, 62 passed, 2 skipped in the planner run. The fog camera run did not start, because the planner run failed first |

## The failures, all from before this work

- `tests/test_lambda_artifact.py::test_the_artifact_is_not_stale[ForecastIngestionFn]` and `[CoreApiFn]`:
  "backend/api/handler.py is stale: rebuild". The local `.aws-sam/build` folder dates from 19 December 04:07, before
  later changes on `main`. The check is right; the folder is old. `sam build` clears it.
- `frontend/e2e/site.spec.ts:281` "road notices list the trip's own notices, and sample ones only when asked, marked as made up",
  at desktop and phone size: `getByText('Fictional examples only')` is found once where the test expects none, at line 293,
  before the "Sample notices" switch is used. Introduced by the planner rebuild on `main` (`e0cb6cb`, `de0fdc8`).

## Last lines of each log

```text
=========================== short test summary info ===========================
SKIPPED [1] tests\test_terrain_asset.py:117: the raw tiles are not on this machine
2 failed, 2166 passed, 1 skipped in 110.27s (0:01:50)
exit 1
```

```text
33 modules import, bad input is refused, a synthetic trip is assessed, the rule-free release is packaged and open to the public (E5)
winterway-0.1.0-py3-none-any.whl: 43 files, checked on Windows, Python 3.13.5
exit 0
```

```text
  2 failed
    [desktop] › e2e\site.spec.ts:281:1 › road notices list the trip's own notices, and sample ones only when asked, marked as made up 
    [phone] › e2e\site.spec.ts:281:1 › road notices list the trip's own notices, and sample ones only when asked, marked as made up 
  2 skipped
  62 passed (1.2m)
exit 1
```
