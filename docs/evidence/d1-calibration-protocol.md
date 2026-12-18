# D1 research protocol and data assessment

**Status: draft for owner review. No threshold is proposed or approved here.**
Nothing in `config/` has changed. Written 18 December 2026.

## 1. Purpose and limits

The aim is a **locally evidence-supported snow and closure exposure rule** for
the Shimla–Narkanda corridor. It is not a road-ice model, and no result of this
work may be described as validating one (owner decision, `docs/decisions.md`,
"D1 evidence route").

The owner approved one exception to the M3 instructions: winters other than
January 2026 may be used to calibrate and validate rules. The Master PRD is
unchanged. PRD §7.1 still requires the table to be frozen before any historical
comparison, and §6.4 still forbids tuning for the demonstration. This protocol
meets both by freezing before the held-out test.

## 2. The held-out test: January 2026

**Held out:** every observation, model value, closure record and report for
1 to 31 January 2026 IST, from any source.

**Already seen before this protocol was written:**

| What | When | Where it is recorded |
|---|---|---|
| ERA5 totals for 22 to 24 January (precipitation and snowfall ranges) | M2 data checks | `docs/evidence/m2-summary.md`, readiness assessment §4.4 |
| MERRA-2 comparison for the same days | M2 | `docs/evidence/m2-replay-crosscheck.json` |
| The news report cited by PRD §6.4 | M2 | PRD reference 9 |
| IMD all-India press releases of 23 and 24 January 2026: 24-hour snow depth at Kufri and Shimla, gusts at Narkanda | D1 data discovery, 18 December | Copies deleted from the scratchpad; not stored in the repository |
| Search summaries mentioning January 2026 statewide road closures and Kufri snowfall | D1 data discovery | Not stored |
| Search-engine summaries, while searching other winters for closure records: NH-5 closed at Kufri, Fagu and Narkanda in late January 2026 for several days, and a snowfall amount at Shimla on 23 January. Two January 2026 articles were set aside unread. | D1 option 3, 18 December | `docs/evidence/d1-closure-records-report.md` section 8; not stored |

These are disclosed because they make January 2026 a **partly seen** test,
not a blind one. To limit harm, no rule may be chosen, kept or dropped by
reference to January 2026, and nothing from that month enters any calibration
file.

**Not opened:** IMD Shimla's "Winter season Press releases Year 2026", because
it covers January 2026. February 2026 is used only from sources that do not
also carry January 2026.

## 3. Data assessment

Checked on 18 December 2026. "Public" means downloadable without registration.

| # | Source | What it gives | Checked | Can it be used? |
|---|---|---|---|---|
| A | IMD Data Supply Portal ([dsp.imdpune.gov.in](https://dsp.imdpune.gov.in:443/data_supply_service.php)) | Complete daily, and for some stations hourly, observations | Procedure only. Needs registration and payment ([Shimla procedure](https://mausam.imd.gov.in/shimla/docs/data-procedure.pdf)). Reuse licence unknown. | **Owner action needed.** The only complete local weather series found. |
| B | IMD all-India daily press releases | 24-hour snow depth and rainfall, ending 08:30 IST, for notable stations only | Current address works for sampled dates from December 2025 onward. All 18 sampled dates from December 2022 to February 2025 returned 404. Older releases use serial-numbered names that cannot be listed. | Incomplete and biased towards big events. Context only. |
| C | IMD Shimla seasonal and monthly reports | "Chief amount" of rain and snow per day: the top stations only | The live site has removed older reports. The Internet Archive holds Winter 2025 (read), Post-Monsoon 2024 (copy damaged), March 2025 and others. | Incomplete. Winter 2025 never lists Narkanda, and lists Kufri, Shimla or Theog only on some days. Context only. |
| D | IMD Shimla station climate PDFs | Monthly extremes and normals | Exist (for example `ams_shimla_feb.pdf`) | Context only |
| E | NH-5 closure reports in the news (Tribune, AIR, ETV Bharat, Keekli) | Dated reports of NH-5 closed near Narkanda, Kufri or Theog | Found for several winters, for example 16 January 2025 and 4 March 2025 | Usable only as positive event labels with provenance. Silence is not evidence of an open road. Articles are copyrighted: store date, place, cause and link, not text. |
| F | Official closure records (HP PWD, State Emergency Operation Centre, disaster authority) | Daily road status | No public archive found | **Owner action needed**, for example a request to HP PWD's NH division or a Right to Information application |
| G | ERA5 through Open-Meteo, model `era5` | Hourly temperature, dew point, precipitation, snowfall at the five weather points | Already used for the replay. Other winters can be fetched the same way. | Predictors for calibration. Not independent evidence. |
| H | Archived GFS forecasts | What the live model actually forecast | Not checked | Would show whether rules from ERA5 behave the same on GFS. To be checked. |

**Conclusion of the assessment.** Public sources alone give an incomplete,
event-biased record. A calibration set fit for review needs at least sources A
and F. With only B, C and E, the result would be a small list of reported
closure days, enough for a descriptive study but not for setting a threshold
with stated uncertainty.

## 4. Outcome labels

Unit: one calendar day in IST, for the corridor as a whole or one named stretch.

| Label | Meaning | Evidence required |
|---|---|---|
| `CLOSED_SNOW` | NH-5 between Shimla and Narkanda reported closed or blocked because of snow or slippery conditions | An official record, or a dated news report naming the place and cause |
| `CLOSED_OTHER` | Closed for another reason, such as a landslide or an accident | As above. Excluded from snow calibration. |
| `OPEN_CONFIRMED` | Reported open for traffic all day | An official daily status record |
| `NO_RECORD` | Nothing found | Never treated as open |

Closures are administrative decisions. They depend on clearing crews,
policy and reporting as well as weather, and they say nothing direct about ice.

## 5. Predictors

Only inputs WinterWay already has at runtime, from the same weather points:
`temperature_2m`, `dew_point_2m`, `precipitation`, `snowfall`, and the derived
`dew_point_depression` and `temperature_change_3h`. Shade is not calibrated:
closure records are daily and cannot show a shade effect.

A closure is a daily label; WinterWay rules fire per hour and per segment. The
mapping between the two must be decided before any data is examined (decision
P2 below).

## 6. Calibration and validation method

To be fixed before any calibration data is loaded:

1. List the candidate rules: input, operator and tier. Keep the list short, so
   that searching many options cannot manufacture a fit.
2. Choose cutoffs on the calibration winters only, by one pre-declared score
   (decision P3).
3. Estimate skill by leaving one winter out at a time. Report hit rate, false
   alarm ratio, the number of events and confidence intervals.
4. A rule whose events fall below the pre-declared minimum (decision P4) is
   **unsupported** and is not entered.
5. Write the frozen table, with every cutoff's rationale, its uncertainty and
   what would falsify it, into the worksheet. Record its SHA-256 and the date.
6. Owner review and approval of the frozen table.
7. Run January 2026 once. Report every result, including failures. Change
   nothing afterwards.

## 7. Known limitations

- **Model change.** Rules fitted on ERA5 will run on GFS forecasts. Forecast
  error is not in the calibration (source H would measure part of it).
- **Few weather cells.** Five points in two ERA5 cells and three GFS cells
  cannot resolve differences along the road.
- **Temperature height error (F9).** About 0.9 °C too warm to 1.6 °C too cold
  on some segments, uncorrected by PRD rule.
- **Labels.** Incomplete, reporting-biased and affected by maintenance.
- **Small numbers.** A few winters may give only a handful of snow closures.
- **January 2026 is partly seen** (section 2).

## 8. Decisions needed from the owner

| # | Decision |
|---|---|
| P1 | Which winters to use, and whether to obtain sources A and F |
| P2 | How a daily closure label maps to hourly, per-segment rule results |
| P3 | The score used to choose a cutoff |
| P4 | The minimum number of events for a rule to count as supported |
| P5 | Which tier a supported rule may set. HIGH blocks a whole-trip pass, so it needs the strongest evidence. |
| P6 | What `LOW` means when only a snow rule exists. With no ice or frost rule, `LOW` would say that no configured warning fired, not that there is no ice risk. Either `LOW` stays, with that limitation shown beside the summary, or cold, dry conditions stay `UNKNOWN`. |
