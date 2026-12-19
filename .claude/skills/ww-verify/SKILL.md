---
name: ww-verify
description: Run WinterWay's baseline tests and protected-file checks. Use before reporting any change as done, and after integrating work.
---

# Verify WinterWay

Use the virtual environment's Python: `.venv/Scripts/python.exe`. In a worktree, use the main checkout's `.venv` by absolute path, run from the worktree root.

| Changed | Run |
|---|---|
| Any Python | `.venv/Scripts/python.exe -m pytest -q -rs` |
| `backend/`, `contracts/`, `config/`, `pyproject.toml` | also `.venv/Scripts/python.exe -m scripts.check_package` |
| `frontend/` or the contract | in `frontend/`: `npm test`, then `npm run build` |
| Website behaviour | in `frontend/`: `npm run test:e2e` |

## Protected files, every time
- `sha256sum docs/WinterWay_Master_Project_Context_PRD.md` must be `95dd977171466aace004c4f11008bccc0a9cdc9aa1168a7694bf2d55ac394f90`.
- `git status --short config contracts data docs/decisions.md` must show nothing, unless the owner approved that change.

## Report
Passed, failed and skipped counts for each command you ran, and each check you did not run with the reason. A skip is not a pass. Never report an earlier run's result as this one's.

Release checks are longer: see `docs/CHECKS_AND_AUDITS.md`.
