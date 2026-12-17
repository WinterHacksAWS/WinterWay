# WinterWay

Plans a round trip on the Shimla–Narkanda road (NH-5) by comparing modelled
winter exposure on the same stretch going out and coming back. Official road
access is reported separately. WinterWay does not detect ice, measure road
conditions or certify that travel is safe.

**Status:** milestones M0 and M1. The timing and comparison engine runs on an
artificial two-segment journey only. There is no real road, weather, exposure
threshold, user interface or AWS deployment yet.

## Layout

| Path | Contents |
|---|---|
| `contracts/` | `ww.v1.schema.json`, the one definition of the API, and the type generator |
| `backend/domain/` | The engine: timing, trips, comparisons, official access, response |
| `backend/api/` | Request validation and the public boundary |
| `frontend/src/contract/` | TypeScript types generated from the schema |
| `tests/` | Tests and the artificial journey, never shipped |
| `config/` | Draft exposure rules, not approved |
| `docs/decisions.md` | How ambiguous parts of the PRD were read |

## Run the tests

Needs Python 3.13+ and Node 24+.

```
python -m pip install -e ".[dev]"
python -m pytest
cd frontend
npm ci
npm test
```

After editing the schema, run `npm run generate` in `frontend/`. After an
intended change in engine output, run `python -m tests.update_golden` and review
the diff.
