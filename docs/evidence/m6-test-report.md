# M6 test report

Run on 18 December 2026 on one Windows 11 computer, from the working files on
branch `feat/m4-http-api`. This proves that the software does what it says. It
doesn't show that a forecast is accurate or that a road is passable.

## What ran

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
| Python 3.13 and 3.14, the versions the project supports | This computer has only 3.12. The suite ran on both before M4, but not since |
| Linux | CI is written (`.github/workflows/ci.yml`) but nothing has been pushed, so it has never run |
| `scripts.check_package` | Needs Python 3.13 or newer |
| Chrome, Firefox, Safari and real phones | Browser tests use Edge, with a phone-sized window for mobile |
| T12 deployment and T18 cloud ingestion | Nothing is deployed to AWS |
| T17 historical replay | Deferred by E3 |
| T05, T06, and T09 and T16 on real data | No exposure rules exist (D1) |
| T14, T20 | Those extras are not shipped |
| People trying it (PRD §1, five first-time testers) | Not done |

The state of every acceptance test is in the
[gap audit](project-status-and-prd-gap-audit.md).

## Repeat it

```
python -m pytest
cd frontend
npm ci
npm test
npm run test:e2e
```
