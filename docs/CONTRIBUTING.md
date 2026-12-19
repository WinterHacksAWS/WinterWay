# Contributing to WinterWay

## Ground rules

- The Master PRD 3.0 is frozen. Departures are recorded as owner exceptions in
  [`docs/decisions.md`](decisions.md), never by editing the PRD.
- Exposure stays `UNKNOWN` (D1). Do not add thresholds, scores or alternative
  classifications. Missing data is never LOW.
- Official access and exposure stay separate.
- The fog camera stays experimental. It never says a road is clear or safe, never uploads a
  picture and never feeds a trip result.
- Do not open `config/release_gates.json`, change `config/c1_ruleset.json` or
  `config/approved_rulesets.json`, or create AWS resources without the owner's
  approval. The same goes for every fetch of a new forecast.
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
- Merge to `main` only through a pull request whose five GitHub checks have passed. GitHub
  doesn't enforce this yet, and a direct push has already left `main` failing once. The checks run on pull requests and
  on `main`, not on a branch that has no pull request.

## Code

- Python: standard library first in `backend/` (it ships to Lambda; only
  `jsonschema` at runtime). GIS libraries only in `scripts/`. `boto3` is imported only
  inside `backend/io/aws_store.py`, when it is first needed; Lambda provides it.
- After a change in `backend/`, `config/`, `contracts/` or the stored route, terrain, notices or replay, the AWS bundle
  must be rebuilt before a deployment (`python -m scripts.build_lambda`, then `sam build`).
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
cd frontend; npm test; npm run test:e2e; cd ..
```

If you changed `fog-camera/`, run its tests too. **GitHub doesn't run these yet:**

```powershell
cd fog-camera; npm ci; npm run models; npm test; npm run test:e2e; cd ..
```

What to expect from each command, and the checks for a deployment and the submission, are in
[CHECKS_AND_AUDITS](CHECKS_AND_AUDITS.md).

Do not delete or weaken tests to make a run pass. Report tests that could not
run (for example the `gis` ones without the extra) instead of hiding them.
