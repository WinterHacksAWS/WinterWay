# WinterWay — Permanent Project Instructions

## 1. Project identity

WinterWay is a winter mountain journey risk intelligence platform for the Shimla–Narkanda NH-5 corridor in Himachal Pradesh.

**Tagline:** Know whether you can go — and make it back.

Its purpose is to compare modelled winter exposure on the same road during outbound and return journeys, calculate the effect of changing destination stay duration, and independently communicate official road-access evidence.

## 2. Authoritative specification

The single source of truth is:

**WinterWay Master PRD 3.0 — 17 December 2026.**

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

We are starting implementation fresh with Claude Code. Antigravity-generated implementation is not to be preserved or integrated.

Status on 18 December 2026:
- M1 (engine) and the pre-M3 remediation are done and tested on Windows.
- M0 is complete except for proof that AWS resources can be created.
- M2 source data is checked. Its first scheduled AWS run and live health data are deferred by the owner, so M2 is not complete.
- Terrain shading, exposure rules, ingestion, the user interface and the deployment do not exist yet.

M3 has not started. Do not start it until the project owner approves.

Before working on M3, read `docs/evidence/audit-findings.md` for the unresolved findings and `docs/decisions.md` for the owner's decisions. No real segment may be classified until the owner approves the numeric exposure thresholds.

The user wants practical, step-by-step execution guidance and simple explanations of what has been built.

**Primary objective: Build the actual WinterWay product defined by PRD 3.0, with reproducible tests, genuine data and verifiable AWS deployment evidence.**
