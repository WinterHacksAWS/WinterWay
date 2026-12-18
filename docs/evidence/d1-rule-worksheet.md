# D1 worksheet: your exposure rules

PRD 7.1 asks a named owner to choose every cutoff, say why, and say what
observation would prove it wrong. This sheet has blanks only. **No number here
or anywhere in the repository is a proposal.** Do not pick values by looking at
the January 2026 replay.

**Owner decision, 18 December 2026.** Cutoffs may be calibrated on winters
other than January 2026, which stays untouched as the final test. See
`docs/decisions.md` (D1 evidence route) and
`docs/evidence/d1-calibration-protocol.md`. The blanks below stay empty until a
proposed rule table has been reviewed.

**Owner decision D1, 18 December 2026: all exposure categories stay `UNKNOWN`.**
No rule or threshold is approved, so this sheet stays blank. See
`docs/decisions.md`.

## Inputs a rule may use

| Input | Unit | Meaning |
|---|---|---|
| `temperature_2m` | °C | air temperature at passage, from the weather point |
| `dew_point_2m` | °C | dew point at passage |
| `precipitation` | mm | total for the hour containing passage; includes snow |
| `snowfall` | cm | forecast snowfall for that hour |
| `dew_point_depression` | °C | temperature minus dew point |
| `temperature_change_3h` | °C | change over the three hours before passage |
| `shade_fraction` | 0 to 1 | share of the daylight road shaded by terrain at passage |
| `recent_shade_fraction` | 0 to 1 | the same over the 45 minutes before passage |

Operators: `<`, `<=`, `>`, `>=`. All conditions in one rule must hold. The
strongest tier wins; nothing is added up. A rule that uses shade must also test
temperature and a moisture or precipitation input.

## 1. Which inputs are required (D2)

Temperature, dew point and precipitation are required by the PRD. For each of
the others, "required" means a missing value makes the segment `UNKNOWN`;
"optional" means only the rules using it are switched off.

| Input | Required or optional |
|---|---|
| `snowfall` | |
| `temperature_change_3h` | |
| `shade_fraction` (a gap by day; night is not a gap) | |
| `recent_shade_fraction` | |

## 2. The rules

One block per rule. Add as many as you need.

| Field | Your entry |
|---|---|
| Family | cold and moisture / forecast snowfall / recent change / terrain shade |
| Rule ID | |
| Tier | MODERATE / ELEVATED / HIGH |
| Conditions | input, operator, number |
| Plain-language explanation | |
| Why this cutoff | |
| What observation would prove it wrong | |

## 3. What happens next

I enter your rules in `config/c1_ruleset.json`, add the boundary tests PRD 7.1
asks for, and show you the file. You approve it by date, and its SHA-256 goes
into `config/approved_rulesets.json` **before** any real trip is run.
