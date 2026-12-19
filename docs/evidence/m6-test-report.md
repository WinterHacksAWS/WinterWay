# M6 test report

Run on 18 December 2026 on one Windows 11 computer (Python 3.12) and then on
GitHub, from commit `843f3c8`. This proves that the software does what it says. It
doesn't show that a forecast is accurate or that a road is passable.

## What ran on GitHub

[The first CI run](https://github.com/WinterHacksAWS/WinterWay/actions/runs/50350278555) passed in full:

| Check | Where |
|---|---|
| Python suite with the `gis` extra, then `scripts.check_package` | Linux and Windows, each with Python 3.13 and 3.14 |
| Website tests, type check, build and browser tests | Linux, Python 3.13, Node 24, Chromium |

## What ran on the Windows computer

| Check | Result |
|---|---|
| Python suite with the `gis` extra, pytest 9.0.3 | 1,909 passed, 1 skipped (it needs the raw terrain tiles, which are not on this computer) |
| Website unit and component tests | 31 passed (9 contract, 22 component) |
| Browser tests of the built site against the real local API | 32 passed: 16 tests, each at desktop and phone size |
| Type check and production build | Passed |
| The four checks above from a clean copy of the files, with website packages freshly installed | Same results. Afterwards only the map's bottom margin, one test of it and the screenshot script changed; the browser tests were run again and passed |
| `npm audit` | 0 known vulnerabilities |
| Search of files and Git history for common secret formats | None found |

The browser tests include automated WCAG 2.2 A and AA checks (axe) of a normal
trip, a trip with a closure and the closed-gate page. Automated checks find only
some accessibility problems, and nobody has tried it with a screen reader.

The exposure notice was also tested the other way round: with it hidden on purpose,
four browser tests failed, as they should. That was done before the M5 additions.

## Speed on this computer

Direct calls without HTTP, from [the recorded run](m6-local-measurements.json).
These are not Lambda figures.

| Operation | Median | Slowest | Answer size (compressed) |
|---|---|---|---|
| First context in a new process | 1,706 ms | 1,733 ms | |
| Context, repeated | 66 ms | 123 ms | 67 KB (19 KB) |
| Trip assessment | 171 ms | 244 ms | 223 KB (19 KB) |

The run fails if anything tries to use the network, and it passed. So a trip
assessment calls no outside service (PRD §15.1).

## What did not run

| Not tested | Why |
|---|---|
| The terrain rebuild check that needs the raw tiles | The tiles are not in the repository |
| Firefox, Safari and real phones | Browser tests use Edge and Chromium, with a phone-sized window for mobile |
| T12 deployment and T18 cloud ingestion | Nothing is deployed to AWS |
| T17 historical replay | Deferred by E3 |
| T05, T06, and T09 and T16 on real data | No exposure rules exist (D1) |
| T14, T20 | Those extras are not shipped |
| People trying it (PRD §1, five first-time testers) | Not done |

The state of every acceptance test is in the
[gap audit](project-status-and-prd-gap-audit.md).

## Since then

19 December 2026, after the AWS code and the fog camera were merged (`eddef5c`):

| Check | Result |
|---|---|
| [GitHub run on `main`](https://github.com/WinterHacksAWS/WinterWay/actions/runs/50419038778) | All five jobs passed: Python on Linux and Windows with 3.13 and 3.14, and the website |
| Full Python suite, reported in [AWS_INGESTION_HANDOFF](../AWS_INGESTION_HANDOFF.md) §17.8 before the last merge | 2,094 passed, 1 skipped |
| Fog camera from a fresh clone, Windows, Edge | 14 unit and 18 browser tests passed. These don't run on GitHub |
| `npm audit` in `frontend/` and `fog-camera/` | 0 known vulnerabilities |
| **Trial: release gate opened in a throwaway copy** (Python 3.12, without the two packaging test files) | Nine Python test cases and one browser test failed, all of which check that the gate is closed. Everything else passed. The gate in the repository stays closed |

Still not run: anything on real AWS.

## Repeat it

```
python -m pytest
cd frontend
npm ci
npm test
npm run test:e2e
```
