# WinterWay — Permanent Project Instructions

## 1. Project identity

WinterWay is a winter mountain journey risk intelligence platform for the Shimla–Narkanda NH-5 corridor in Himachal Pradesh.

**Tagline:** Know whether you can go — and make it back.

Its purpose is to compare modelled winter exposure on the same road during outbound and return journeys, calculate the effect of changing destination stay duration, and independently communicate official road-access evidence.

## 2. Authoritative specification

The single source of truth is:

**WinterWay Master PRD 3.0 — 17 December 2026.**

- File: `docs/WinterWay_Master_Project_Context_PRD.md`
- SHA-256: `95dd977171466aace004c4f11008bccc0a9cdc9aa1168a7694bf2d55ac394f90`
- Use only this file, not copies from anywhere else. Do not modify it.
- Read it together with `docs/decisions.md`, which records the owner's later decisions and exceptions. They take precedence (PRD §0.1).

Read the complete PRD before implementation. Follow its requirements R01–R16, tests T01–T21, API contracts, architecture and construction plan.

Do not redesign the product, introduce competing specifications or revive superseded ideas.

If a requirement is unclear, refer to the PRD rather than inventing behaviour.

## 3. Technology stack

- Frontend: React, Vite, TypeScript.
- Mapping: MapLibre GL JS.
- Backend: Python shared domain package.
- Local API: FastAPI.
- Cloud: AWS Lambda, API Gateway, S3, DynamoDB, EventBridge Scheduler and CloudWatch.
- Infrastructure: AWS SAM.
- Hosting: AWS Amplify.
- Region: ap-southeast-2 (Sydney). See docs/decisions.md.
- Road geometry: OpenStreetMap.
- Terrain: Copernicus DEM GLO-30.
- Weather: Open-Meteo with one explicitly validated model.

Use one shared calculation engine for LIVE and HISTORICAL_REPLAY. The frontend must display backend-derived results, not implement independent decision logic.

## 4. Non-negotiable engineering rules

- Missing required data must produce UNKNOWN, never LOW.
- Environmental exposure and official road accessibility must remain separate.
- Never claim actual black ice, pavement snow depth, road wetness, traction or safety detection.
- Never invent weather data, route geometry, historical results or numeric exposure thresholds.
- Numeric C1 thresholds require documented human approval before live classification.
- Never let model results override official restrictions.
- Test fixtures must never appear as LIVE or HISTORICAL_REPLAY observations.
- Preserve UTC internally and Asia/Kolkata for user-facing time.
- Follow the PRD's exact timing, interpolation and interval conventions.
- Keep historical and live data isolated.
- Never claim deployment or testing without actual evidence.

## 5. Implementation workflow

The PRD is frozen. We are now in execution mode.

Work incrementally:
1. Complete repository and environment setup.
2. Build the deterministic two-segment fixture from PRD §14.
3. Implement and test the shared calculation engine.
4. Validate genuine road, terrain, weather and historical data.
5. Implement exposure, journey timing and official evidence.
6. Deploy the actual AWS infrastructure and ingestion pipeline.
7. Integrate the frontend, maps and journey comparisons.
8. Complete acceptance tests, replay and submission.

Do not attempt to build the entire application in one step.

## 6. Working style

You are the primary coding agent. Execute tasks rather than repeatedly producing plans or brainstorming features.

- Inspect existing files before changing them.
- Make small, logical, reviewable changes.
- Run relevant tests after implementation.
- Fix failures before moving forward.
- Preserve existing useful code and configuration.
- Explain important technical decisions briefly.
- Report modified files, commands, test results and blockers.
- Distinguish verified results from assumptions.
- Ask for human approval when a product decision, scientific threshold or potentially costly AWS action requires it.
- Continue independent work when one external dependency is blocked.

Do not claim something is complete merely because code has been written.

## 7. Security

Never expose AWS credentials, API keys, access tokens or secrets. Never hardcode credentials. Use approved local authentication and environment configuration.

Avoid unnecessary AWS services and infrastructure costs.

## 8. Current project status

Antigravity-generated implementation is not to be preserved or integrated.

Status on 19 December 2026 (`81a8090`):
- M0 is not complete: there is no proof yet that AWS resources can be created.
- M1 is done and tested.
- M2 source data is checked. There has been no scheduled AWS run and no live health data, so M2 is not complete.
- M3 is closed under owner exception E3, not as compliant with the PRD. Every exposure grade is UNKNOWN (D1). R05, R06, R09, R14, R16 and real tier distances are deferred.
- M4 is partial. The HTTP API and website work locally. Historical replay is not in the product. Live update status is served by the Lambda API only and has never run on AWS.
- M6 is partial. Nothing has been submitted.
- AWS ingestion, the Lambda functions and the SAM template are written and tested with stand-ins. Nothing is deployed.
- The public release gate is closed. Only the owner opens it.
- The fog camera (`frontend/fog-camera/`) is the website's second page: an experimental addition outside the PRD. It never affects trip results.
- The stored forecast is out of date and covers departures only until 20 December, 20:30 IST.

Feature freeze: 19 December, 18:00 IST (PRD §16.3). After it, only fixes, checks, deployment, proof and documents, unless the owner says otherwise.

Read `docs/NEXT_STEPS.md` for the current plan, `docs/CHECKS_AND_AUDITS.md` for the checks, `docs/decisions.md` for the owner's decisions and `docs/evidence/audit-findings.md` for open findings. No real segment may be classified until the owner approves numeric exposure thresholds.

The user wants practical, step-by-step execution guidance and simple explanations of what has been built.

**Primary objective: Build the actual WinterWay product defined by PRD 3.0, with reproducible tests, genuine data and verifiable AWS deployment evidence.**
