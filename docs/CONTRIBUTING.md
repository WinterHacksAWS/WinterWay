# Contributing to WinterWay

## Ground rules

- The Master PRD 3.0 is frozen. Departures are recorded as owner exceptions in
  [`docs/decisions.md`](decisions.md), never by editing the PRD.
- Exposure stays `UNKNOWN` (D1). Do not add thresholds, scores or alternative
  classifications. Missing data is never LOW.
- Official access and exposure stay separate.
- Do not open `config/release_gates.json`, change `config/c1_ruleset.json` or
  `config/approved_rulesets.json`, or create AWS resources without the owner's
  approval.
- Never commit secrets, `.env` files, AWS credentials or `data/raw/`.

## Branching and commits

- Branch from the main branch as `feat/<topic>`, `fix/<topic>` or
  `docs/<topic>`.
- Conventional commit messages: `feat(scope): …`, `fix(scope): …`,
  `docs(scope): …`, `test: …`, `chore: …`.
- Commit under your own Git identity (`git config user.name`,
  `git config user.email`); use an email linked to your GitHub account so
  commits are attributed to you. Do not add AI co-author trailers unless the
  owner asks for them.
- Stage files explicitly; review `git diff --cached` before committing.

## Code

- Python: standard library first in `backend/` (it ships to Lambda; only
  `jsonschema` at runtime). GIS libraries only in `scripts/`.
- The schema is the single contract: edit `contracts/ww.v1.schema.json`, then
  `npm run generate` in `frontend/`.
- An intended change in engine output: `python -m tests.update_golden`, then
  review the diff of `tests/fixtures/*.response.json`.
- Stored data under `data/` is checksummed and pinned; regenerate it with its
  script, never edit it by hand.

## Tests

Before every pull request:

```powershell
python -m pytest
python -m scripts.check_package
cd frontend; npm test; npm run test:e2e
```

Do not delete or weaken tests to make a run pass. Report tests that could not
run (for example the `gis` ones without the extra) instead of hiding them.
