# D1 option 3: NH-5 closure records, decision report

**For the Project Owner. Investigation only: no threshold, evaluator change or
tier meaning is introduced.** 18 December 2026. Records with links:
`data/research/closure_records.csv`.

## 1. Conclusion

**Public evidence is insufficient to calibrate or validate any exposure rule.**
Nine usable dated events were found in five of the ten winters. Every one is
a news report; no official primary record (PWD log, district order, disaster
authority report) could be found for any winter. There are no reliable
records of open days, so false alarms cannot be measured. The evidence
standard is not lowered to unblock M3.

## 2. What was searched

- **Official sources:** HP PWD, Shimla district administration, HP State
  Disaster Management Authority and its State Emergency Operation Centre, and
  Shimla police. None publishes an archive of road status reachable without
  login, request or social-media access. Their figures reach the public only
  as relayed by news reports.
- **News:** targeted searches per winter, December 2016 to February 2026,
  January 2026 excluded. 21 candidate articles were opened and read; their
  dates were taken from the page, not the search engine. Articles about
  January 2026 were not read.

## 3. What was found

Within the dataset's winters (December to February):

| Winter | Event days (records) | Best evidence |
|---|---|---|
| 2016-17 | none found | |
| 2017-18 | none found | |
| 2018-19 | 19 Feb 2019 (CR01) | Tribune citing police and PWD |
| 2019-20 | 7 Jan 2020 (CR02) | Tribune citing the Deputy Commissioner |
| 2020-21 | 28 Dec 2020, reopened same afternoon (CR03) | Tribune citing the Deputy Commissioner |
| 2021-22 | 5 Jan 2022 (CR04); 4–5 Feb 2022 (CR05, CR06) | Police advisory and Deputy Commissioner (Feb); unattributed (Jan) |
| 2022-23 | none found | |
| 2023-24 | none found | |
| 2024-25 | 27–28 Dec 2024 (CR07, CR08 conflict on timing); 16 Jan 2025 diverted, not stated closed (CR09); 20 Feb 2025 (CR10); 27–28 Feb 2025 (CR11) | Wire reports citing unnamed officials; local outlets |
| 2025-26 (Dec, Feb) | none found | |

Outside the seasons or unusable: 3 Feb 2015 (CR12), 12 Mar 2020 (CR13), an
advisory on 4 Mar 2025 (CR14), and an undated, internally inconsistent
report (CR15).

**Evidence grades:** A = official primary record: **none**. B = news naming
an official source (DC, SP, PWD): 5 records, 4 events. C = news citing
unnamed officials or wire: 4 records. D = local outlet, no attribution or
conflicting: 3 records.

**What the records establish:** each states that a stretch of the road was
closed, blocked or diverted on a date, attributed to snow or to slippery
conditions after snow. They do not give closure and reopening times (except
"by afternoon"), the exact stretch in most cases, or the road surface state.
"Slippery" is a reporter's or official's description, not a measurement.

## 4. Reliability and relevance

- **Geography:** good. All usable records name Kufri, Fagu, Shilaru, Narkanda
  or the stretch beyond Dhalli: WinterWay's road.
- **Completeness:** poor. Five winters have no record at all. That cannot be
  read as "no closure": search engines favour recent stories, and older
  local reports are hard to find. Records cluster in 2021-22 and 2024-25.
- **No negatives:** no source states that the road was open on a given day
  in a way that could serve as a negative label. Without negatives no
  false-alarm rate, score (P3) or cutoff can be estimated.
- **Timing:** day level at best; WinterWay rules work per hour and per
  segment (P2 unresolved).
- **Independence:** the closure decision is administrative. It reflects
  snow clearing capacity, policy and reporting as well as weather.
- **Sample size:** about nine event days across ten winters is far below
  any defensible minimum for estimating a cutoff with uncertainty (P4).

Deliberately **not** done: comparing these dates with the weather dataset.
PRD §7.1 requires the rule table and the protocol's P2 to P4 to be fixed
before historical outcomes are compared, and doing it now would turn the
records into a tuning set.

## 5. Rule families

| Family | Supported by these records? |
|---|---|
| Forecast snowfall | **Relevance only.** Every usable closure is attributed to snow or to slippery roads after snow, which supports snowfall as the relevant family on this road. It supports no amount, timing or tier. |
| Cold and moisture without snowfall (frost, freezing of wet roads) | No. No record attributes a closure to frost alone. Absence of such records is not evidence that it does not happen. |
| Recent change, terrain shade | No. Nothing in the records bears on them. |
| HIGH tier | No. Closure is an official restriction (C3), already handled by the official-evidence logic; it must not be re-created as a model tier. |

## 6. Is a snowfall-only MODERATE prototype now defensible?

**No more than before.** The records add one point in its favour: on this
road, the closures that are reported are attributed to snow. They add
nothing about how much snow, when, or how often snow does not lead to a
closure. A snowfall-only MODERATE rule therefore remains possible only as an
**owner prototype assumption** under PRD §7.1, exactly as described in
`d1-decision-package.md` section 3, with the same weaknesses (GFS and ERA5
disagree on snowfall; it never produces HIGH). It cannot be described as
calibrated or validated by these records.

## 7. What would change the conclusion

Official daily road status for NH-5 for several winters, including open
days, from HP PWD, the Shimla district administration or the State Emergency
Operation Centre. These are not public; obtaining them needs a request such
as an RTI application, which you excluded for now.

## 8. January 2026

No January 2026 article was read; two candidate pages were set aside unread.
However, **search-engine summaries** returned while looking for other winters
mentioned January 2026 closures of NH-5 at Kufri, Fagu and Narkanda (late
January, lasting several days) and a snowfall amount at Shimla. This is
recorded in `docs/evidence/d1-calibration-protocol.md` section 2. It was not
used for anything.
