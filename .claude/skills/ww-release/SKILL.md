---
name: ww-release
description: WinterWay deployment and release readiness checks. Use before any deployment, release or submission work. Does not itself authorise AWS actions.
---

# Release readiness

Read `docs/CHECKS_AND_AUDITS.md` (the checks), `infra/README.md` (commands) and `docs/NEXT_STEPS.md` (order and owner decisions). Follow them; this page only adds the gates.

## Needs the owner's approval for that exact action
Creating or deleting AWS resources, deploying, fetching live weather, enabling a schedule, changing `config/release_gates.json`, pushing.

## Order
1. Local first: `ww-verify`, then `sam validate --lint` and `sam build` if SAM CLI is installed. If it is missing, say so.
2. Deploy with the schedule `DISABLED`.
3. The release gate stays closed until the owner opens it (exception E2).

## Evidence
Record the command and its real output. A template or a passing stand-in test is not proof of deployment (PRD §10.2).
