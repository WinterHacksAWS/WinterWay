# D1 owner decision package

**For the Project Owner. Nothing here is approved, implemented or activated.**
No threshold value is proposed. Prepared 18 December 2026 from the ten-winter
dataset (`docs/research/winter-dataset.md`), the published-criteria review and
the calibration protocol (`docs/evidence/d1-calibration-protocol.md`).

## 1. The one fact that decides most of this

WinterWay can describe the **weather** a traveller will pass through. Nothing
available to it measures or validates the **road**: no road surface
temperature, ice, snow-on-road, closure or accident records exist for this
corridor in any free source, and every published road-ice criterion found uses
road surface temperature. So:

- a rule can say "the model forecasts snow during this passage";
- no rule can say "the road is icy" or "the road is safe".

That difference is the line between weather forecasting and road-condition
prediction. PRD §7 already forbids claiming the second.

## 2. Each rule family, reassessed

| Family | What supports it | Unreliable or unavailable inputs | Can a cutoff be justified? |
|---|---|---|---|
| **Forecast snowfall** | Hourly snowfall exists in the live model (GFS) and the replay (ERA5). IMD gauges and MODIS give independent checks of precipitation and snow on the ground. A "snow is forecast" condition is a definition, not a hazard claim. | GFS snowfall is missing for two whole archived winters and, where present, gives far less snow than ERA5 in the same cold hours (0.07 against 0.70 cm per mm). ERA5 is wetter than IMD gauges (66–86 extra wet days). The rule would fire less often in LIVE than in the replay. | Only as an owner prototype disclosing forecast snow. No amount cutoff is evidenced. |
| **Cold and moisture** (temperature, dew-point depression, precipitation) | Physics: frost needs a surface below freezing and below the dew point. All inputs are required and well covered. | Air temperature is not road temperature (Met Office: roads cool faster at night; ProbSR: model soil 1–7 °C, up to 14 °C, off road temperature). Height error up to about 1.6 °C (F9). Satellite surface minus air spans −2.6 to +6.3 °C at night. | No. Any number would be an unvalidated assumption about the road. |
| **Recent change** (three-hour trend) | Computable. | Nothing to test it against. Missing for the first three hours of data. | No. |
| **Terrain shade** | Literature: shaded roads run colder (direction only). The shade calculation is built and tested. | No measurement at road scale; satellite pixels are 1 km. | No. PRD already allows shade only as a modifier. |
| **HIGH tier (any family)** | Nothing. | Everything above. | **No.** HIGH blocks a whole-trip pass; no evidence supports that consequence. |

## 3. Is a snowfall-only owner-prototype rule technically defensible?

**Yes, within narrow limits, if you choose it:**

- **What it would say:** "The forecast shows snowfall in the hour of this
  passage." That is a reading of the weather model, true or false by
  definition, and needs no claim about the road.
- **Tier:** MODERATE at most. PRD §7: MODERATE means "a configured winter
  indicator merits attention" and keeps a visible warning without blocking a
  pass. Evidence does not support ELEVATED or HIGH.
- **Input:** `snowfall` is optional in the PRD. When it is missing the rule
  is switched off and named beside the summary (already built).
- **Label:** an owner prototype assumption under PRD §7.1, with a rationale
  and a falsifying observation, never "validated".

**Known weaknesses you would accept:**

1. LIVE (GFS) and replay (ERA5) disagree on snowfall, so the same weather can
   warn in one mode and not the other.
2. Snowfall is a model field: ERA5 reports wet days that IMD gauges call dry.
3. It never produces HIGH, so the return-trip "newly HIGH" story and the R16
   stay search (which acts on HIGH) will not trigger.
4. Any non-zero amount cutoff would itself be unsupported. Whether to use
   "any forecast snowfall" or an amount is your call and must be documented as
   an assumption either way.

## 4. Consequences of keeping everything UNKNOWN

| Area | Effect |
|---|---|
| Every trip | Headline `INSUFFICIENT_DATA` (PRD §8.2); never a model pass. |
| Exposure comparison (outbound against return) | All 60.6 km UNKNOWN both ways; nothing to compare. |
| R16 stay search | `INSUFFICIENT_DATA`; no suggested stay. |
| What still works | Timing (C2), official evidence (C3, still `UNKNOWN` without a feed), coverage and freshness, traces explaining the gaps. |
| M3 exit | Cannot be met: PRD §16.2 requires "the approved rules" connected and "at least one genuine end-to-end trip". |
| Honesty | Fully honest: it claims nothing. |

## 5. The protocol choices P1 to P6

| # | Decision | Recommendation | Why |
|---|---|---|---|
| P1 | Which winters and sources | Use the ten winters already built (2016-17 to 2025-26, January 2026 excluded). Do not buy IMD station data for now. | Free data is complete for model inputs; paid station data would refine inputs but still gives no road outcome. |
| P2 | Mapping daily closures to hourly rules | **Defer.** | No closure records exist to map. Decide before any are seen, if they are ever obtained. |
| P3 | Score for choosing a cutoff | **Defer.** | No calibration is possible without outcome labels. |
| P4 | Minimum events for a supported rule | **Defer**, but fix it before looking at any outcome data. | Setting it after seeing data would bias it. |
| P5 | Tiers a rule may set | **MODERATE only** for any prototype; no ELEVATED or HIGH without outcome evidence. | HIGH blocks trips and ELEVATED implies a "stronger combination"; nothing supports either. |
| P6 | Meaning of LOW when only a snowfall rule exists | Two defensible options; your call. **(a)** Allow LOW, with the default rule's explanation and the limitations stating that ice, frost and road state were not assessed. **(b)** Keep cold, dry hours UNKNOWN. I lean to **(a)**: PRD §7 defines LOW as "required indicators were assessed and no configured warning fired", which stays true, and no model pass ever authorizes travel. (b) is the more cautious reading and, combined with no HIGH rule, would leave most winter trips `INSUFFICIENT_DATA`. | Product and safety judgement; evidence does not settle it. |

## 6. Decisions that genuinely need you

In dependency order:

1. **D1 direction:** keep everything UNKNOWN, or add a snowfall-only MODERATE
   owner prototype (section 3), or obtain closure records first.
2. **P6**, if a prototype is chosen.
3. **D2:** which inputs are required (snowfall stays optional either way).
4. **D4, D5:** weak terrain and tunnels (affect shade only; not needed for a
   snowfall-only rule).
5. **Outlook response shape** (`m3-outlook-response-proposal.md`).
6. **D7, D8:** which replay trips to run and how to show January uncertainty.
7. **D13:** one live forecast fetch from this PC for stage 11.

P1 to P5 have recommendations above that need only your agreement.
