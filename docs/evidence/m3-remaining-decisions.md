# Remaining owner decisions after D1

18 December 2026. In dependency order. Each has a recommendation and its
technical consequence. Nothing is decided here.

## 1. What the product serves while exposure is UNKNOWN (new; gates the rest)

Under D1 and the PRD as written, the public API refuses every request
(`503 RULES_NOT_PUBLISHABLE`): PRD §7.1 requires a release rule file to
contain rules. Timing (C2) and official access (C3) work, but no one can see
them.

| Option | Consequence |
|---|---|
| **A. Keep the PRD as is.** The public product serves nothing until rules exist. | No code change. M3 stays PARTIAL; M4 can only build the "not available" state; the demo cannot show a trip. |
| **B. Owner exception to PRD §7.1:** allow one explicitly labelled "exposure not assessed" release with no rules. | The API would serve timing, official access and traces, with every segment `UNKNOWN` and every trip `INSUFFICIENT_DATA` (never a pass). Needs a small, reviewed change to the rules loader and contract wording, and UI copy that says exposure is not assessed. **M3 exit would still be unmet**, because PRD §16.2 asks for approved rules; this is not a workaround for M3. |
| C. Obtain official road records (RTI) and revisit D1 | Previously excluded. Weeks, not days. |

**Recommendation: B, if you want a usable public product; otherwise A.** B
stays honest (it never shows LOW or a pass, and keeps weather and access
apart) but it changes frozen-PRD behaviour, so it needs a recorded exception,
like the calibration exception. A is the strict reading.

## 2. Outlook response shape (R05, a P0 requirement)

Proposal: `docs/evidence/m3-outlook-response-proposal.md`.

**Recommendation: approve it, with a separate `OutlookTrace` whose leg and
direction may be null.** Consequence: an additive change to the `ww.v1`
contract and its TypeScript types, and stage 8 can be finished. Under D1 every
outlook kilometre is `UNKNOWN`; under option 1A it would not be served.

## 3. D13: one live forecast fetch from this PC

**Recommendation: approve.** One free Open-Meteo request; no AWS, no
deployment. It proves the live path end to end (freshness, coverage,
past-departure refusal) and stores the raw answer, closing audit finding L10.
Exposure stays `UNKNOWN`.

## 4. Confirm the readings recorded while building stages 3 and 5 to 8

Listed in `docs/decisions.md` ("to be confirmed by the owner"). Notable:
astronomical horizon without refraction; refusing a LIVE departure earlier
than the moment of asking; `ROUTE_UNAVAILABLE` when official records cannot be
read; health `UNAVAILABLE` until a scheduled run exists.

**Recommendation: confirm all.** Each follows the PRD's literal text or the
more cautious reading. Changing one means changing its tests.

## 5. D7 and D8: replay trips and January uncertainty

A replay is accepted only after approved rules run on it (PRD §6.4), so under
D1 it stays `CANDIDATE`. **Recommendation: defer.** Consequence: no
judge-demo replay (R14) until D1 changes, or under option 1B a replay that
shows `UNKNOWN` throughout.

## 6. D2, D4, D5: required inputs, weak terrain, tunnels

All three only affect rules. **Recommendation: defer**, keeping today's
cautious behaviour: snowfall optional as the PRD allows; weak terrain flagged;
the tunnel segment's shade withheld. No consequence while D1 stands.

## 7. Calibration choices P1 to P5

**Recommendation: close as not pursued**, keeping the protocol and dataset
for any future official records.

## 8. Outside M3

- **M2:** the first scheduled AWS run and live health data (your earlier
  deferral stands).
- **`CLAUDE.md` section 8** still says M3 has not started; it needs your
  approval to update.
- **Linux test run:** needs Python 3.13 in WSL or Docker running.
- **pytest 9.0.2** has a known flaw (L12); fix before deployment.

## 9. Commit

Nothing is committed. **Recommendation:** three local commits after your
review: (1) research scripts, tests and documents; (2) D1 evidence and
decision records; (3) the D1 tests and the rule review tool. Raw downloads
stay out of Git (281 MB, ignored). Decide whether the 22 MB
`data/research/processed/hourly_modelled.csv.gz` is committed or regenerated
from the raw files when needed; the other processed files total about 7 MB.
