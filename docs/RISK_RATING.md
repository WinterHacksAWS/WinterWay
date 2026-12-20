# Weather risk rating and trip assistant

> **Partly out of date. [WEATHER_LEVELS_PLAN](WEATHER_LEVELS_PLAN.md) wins where they differ.** Later on 20 December 2026 the owner approved three rules, not four: **P4 (2 °C and wet) is removed**, because 2 °C was our own judgement. The rating is now called "Winter weather level". P1, P2 and P3 are approved as High, Medium and Medium. The examples in section 2 were worked out with P4 and must be recomputed. The screens and wording here still apply.

What to build, how it behaves, and what the owner still has to approve. Written 20 December 2026 for `main` at `c1d9aa2`.

| | |
|---|---|
| **Status** | Design approved in chat on 20 December 2026. **Nothing here is built yet, and no rule number is approved** |
| **Replaces, once approved** | Decision D1 (every grade `UNKNOWN`) and exception E2 (exposure not assessed) |
| **Delivers** | PRD R05 (part), R06, R09 (part), R14, R16 and A01 |
| **Covers** | The stored Shimla–Narkanda road. Trips between any two places (E6) stay behind their own closed gate |

## 1. What the traveller gets

WinterWay answers four questions, in this order:

1. **How risky is the weather on my trip?** One overall rating: Low, Medium or High.
2. **Where and when?** "Coming back, km 21.1 to km 7.3, 6:34 to 7:04 pm."
3. **Why?** "Air at or below freezing."
4. **What could I change?** A better departure time or a shorter stay, found by testing real alternatives.

Every answer carries this label:

> **Prototype weather rating. Based on forecast weather, not checked against actual road conditions.**

The rating is about **weather**. WinterWay can't detect ice, snow on the road or grip, and must never say it can.

## 2. A real worked example

These results come from WinterWay's own engine, using the draft rules in section 4 and the stored January 2026 weather (ERA5 reanalysis). They are not invented. The rules were written down before they were run on this data or on the live forecast.

### Best time to leave, for a 2-hour stay

| | 8 am | 9 am | 10 am | 11 am | 12 pm | 1 pm |
|---|---|---|---|---|---|---|
| **22 Jan** | Medium | Low | Low | Low | Low | Low |
| **23 Jan** | **High** | **High** | **High** | **High** | **High** | **High** |
| **24 Jan** | Medium | Medium | Medium | Medium | Medium | Medium |

### Storm day: 23 January, leaving at 8 am

| Leg | Stretch | When | Rating | Forecast at the start of the stretch |
|---|---|---|---|---|
| Going | km 0 to 7.3 | 8:00–8:15 am | Medium | 1.9 °C, 2.0 mm |
| Going | km 7.3 to 21.1 | 8:15–8:45 am | **High** | −1.0 °C, 2.0 mm |
| Going | km 21.1 to 36.6 | 8:45–9:18 am | Medium | 0.2 °C, 2.2 mm |
| Going | km 36.6 to 60.6 | 9:18–10:09 am | **High** | −0.4 °C, 1.9 mm |
| Coming back | km 60.6 to 0 | 12:09–2:19 pm | **High** | −4.1 °C, 5.2 mm |

A shorter stay can't fix this trip, because the way there is already High. The assistant says so and points to another day.

### The way back is worse: 24 January, leaving at 1 pm

| Stay | Going | Coming back | Overall |
|---|---|---|---|
| **2 hours** | Low | **Medium**, km 21.1 to 7.3, 6:34–7:04 pm, −0.2 °C | Medium |
| **1 hour** | Low | Low | Low |

This is the WinterWay story in one picture: same road, same day, and the length of the visit changes the trip home.

> **This example also shows the biggest limit of the rules.** 24 January follows a day of heavy snowfall, so snow could still have been lying on the road. The rules look only at the hour you pass, so "Low" does not mean a clear road. See the recent-snow notice in section 3.

### The live forecast today

On the forecast of 20 December, four departures on 21 December (8 am, 10 am, 12 pm and 1 pm, 3-hour stay) were **Low on every stretch**: about 4 to 15 °C and dry. On 22 December, every stretch with data was Low, but the forecast ends before those trips do, so they count as **No data**.

So the live site may be all green. **Never adjust the rules to make it look more dramatic.** Use the January example to show what a storm looks like (section 3, feature 8).

## 3. The trip assistant

"Assistant" means the site does the comparing for the traveller. It uses fixed sentence templates filled with engine results, **not an AI chatbot**, so it can't make up a reason.

| # | Feature | What it does | Example |
|---|---|---|---|
| 1 | **Headline** | Overall rating, which leg causes it and the main reason | "Medium on the way back: freezing air near Kufri" |
| 2 | **Where, when and why** | One card per flagged stretch. Selecting it highlights the map and both strips | "Coming back, km 21.1 to 7.3, 6:34–7:04 pm" |
| 3 | **Better plan** | Looks through the tested departures and stays for a lower rating, nearest to the original plan first | "Stay 1 hour instead of 2: Low both ways" |
| 4 | **Stay and departure controls** | Moving either one updates the map, strips, cards and grid together | |
| 5 | **Date and hour grid** | One row per day, one column per departure hour. Selecting a cell opens that trip | Section 2 |
| 6 | **If you're late** | Shows whether leaving 15 minutes late makes the return High | "Leaving 15 minutes late brings back a High stretch" |
| 7 | **Recent-snow notice** | Warns when snowfall was forecast earlier in the stored data, even if the trip is Low. Information only: it never changes the rating | "Snowfall was forecast here earlier. Snow may still be on the road" |
| 8 | **See a storm example** | Opens the January 2026 trip, with a permanent "Historical example" label | |
| 9 | **Before you go** | Short checklist: official notices, local conditions, offline PDF | |

**Rules for the better plan**

- Never suggest a departure that has passed or a trip with missing data.
- Never suggest driving faster, and never apply a change without the traveller choosing it.
- Say "lower weather risk", never "safe" or "safest".
- If nothing tested is better, say: "No tested time has a lower rating."
- If an official closure applies, show the closure and suggest nothing.

### Page layout

```text
+------------------------------------------------------------+
| From / To      Date      Leave 1:00 pm      Stay 2 h       |
+------------------------------------------------------------+
| [MEDIUM]  Low going, Medium coming back                    |
|           Freezing air near Kufri, 6:34 to 7:04 pm         |
|           Better plan: stay 1 hour -> Low      [Try it]    |
| Prototype weather rating, not checked against the road     |
| Official road access: unverified                           |
+------------------------------+-----------------------------+
| Map, coloured by rating      | Where, when and why         |
| [Going] [Coming back]        |  - stretch cards            |
+------------------------------+-----------------------------+
| Going        ====================================          |
| Coming back  ====================================          |
+------------------------------------------------------------+
| Best time to leave: date and hour grid                     |
+------------------------------------------------------------+
```

On a phone, the order is headline, better plan, strips, cards, map, grid.

### Colours and words

| Engine value | Shown as | Colour | Also marked with |
|---|---|---|---|
| `LOW` | Low | Green | Plain fill |
| `MODERATE` | Medium | Orange | Diagonal lines |
| `HIGH` | High | Red | Cross-hatching and a thicker map line |
| `UNKNOWN` | No data | Grey | Dotted fill |

- Colour is never the only signal. Each cell and stretch also has its word.
- Everything works by keyboard and touch, and nothing needs hovering.
- `ELEVATED` exists in the engine, but no draft rule uses it. If it ever appears, show it as "Medium-high", never as Medium.

| Say | Don't say |
|---|---|
| "Snowfall forecast, air below freezing" | "Ice on the road" |
| "Low weather risk" | "Safe", "road clear" |
| "Road access unverified" | "Open" |

## 4. Draft rules, for the owner to approve

A rule fires when all its conditions are true in the hour the traveller passes. The strongest rule that fires sets the rating. Nothing is added up.

| Rule | Rating | Conditions | Why this number | What would prove it wrong |
|---|---|---|---|---|
| **P1** Freezing with moderate precipitation | **High** | Temperature ≤ 0 °C **and** precipitation ≥ 1.0 mm in the hour | 1.0 mm an hour of melted snow is where "moderate" snowfall begins in Rasmussen et al. (1999) [1]. 0 °C is the freezing point of water | Reports that NH-5 traffic was normally unaffected in such hours |
| **P2** Snowfall | Medium | Snowfall > 0 cm in the hour | A direct reading of the forecast. Snow slows traffic even when light [2] | Forecast snowfall that regularly doesn't happen |
| **P3** Freezing air | Medium | Temperature ≤ 0 °C | Freezing point. Water on the road can freeze | Records showing no winter problems in dry freezing hours |
| **P4** Near freezing and wet | Medium | Temperature ≤ 2 °C **and** precipitation > 0 mm | Roads can be colder than the air [3]. 2 °C also covers the project's recorded height error of up to about 1.6 °C. **The exact 2 °C is our judgement** | Measurements showing roads stay well above freezing in such hours |
| **P0** No warning | Low | Temperature, dew point and precipitation all present, and no rule fires | The PRD's definition of Low | |

**If required data is missing, the rating is No data, never Low.** Snowfall is optional: when it is missing, P2 is switched off and the page says so.

**Left out on purpose**

- **Hill shade:** shown as information only. Research supports the direction (shaded roads are colder) but no number, and decisions D4 and D5 are still open.
- **Dew point and the 3-hour temperature change:** no source gives a usable cut-off for this road.

### What the owner should know before approving

1. **This goes against our own earlier advice.** `docs/evidence/d1-decision-package.md` found no evidence for a High rating on this road and recommended Medium at most. The published figure in P1 describes **snowfall intensity**, not road danger. Approving it is a product decision, not a scientific finding.
2. **PRD 7.1 allows prototype cut-offs** if they are documented, tested and approved by a named owner.
3. **January 2026 was set aside as the final test, and these rules have now been run on it.** Changing a number to improve the January result would break that test. A changed rule needs a fresh reason and a new approval.
4. **The example is not proof.** Reanalysis weather can't confirm that the road was dangerous (PRD 7.1).
5. **The five weather points fall in only a few forecast grid cells**, so neighbouring stretches often share the same weather.

### Draft rules file

It loads in the engine as a draft. It can't be published until the approval, the written reasons for each rule and the file's SHA-256 are added.

```json
{
  "format": "ww.rules.v1",
  "ruleset_id": "winterway-c1-prototype",
  "release": "DRAFT",
  "publishable": false,
  "required_inputs": ["temperature_2m", "dew_point_2m", "precipitation"],
  "optional_inputs": ["snowfall"],
  "rules": [
    {"rule_id": "P1-freezing-heavy-precip", "tier": "HIGH",
     "explanation": "At or below freezing, with at least 1.0 mm of precipitation forecast in the hour.",
     "when": [{"input": "temperature_2m", "operator": "<=", "threshold": 0.0, "unit": "°C"},
              {"input": "precipitation", "operator": ">=", "threshold": 1.0, "unit": "mm"}]},
    {"rule_id": "P2-snowfall", "tier": "MODERATE",
     "explanation": "Snowfall is forecast in the hour.",
     "when": [{"input": "snowfall", "operator": ">", "threshold": 0.0, "unit": "cm"}]},
    {"rule_id": "P3-freezing", "tier": "MODERATE",
     "explanation": "Air at or below freezing.",
     "when": [{"input": "temperature_2m", "operator": "<=", "threshold": 0.0, "unit": "°C"}]},
    {"rule_id": "P4-near-freezing-wet", "tier": "MODERATE",
     "explanation": "Near freezing, with precipitation forecast.",
     "when": [{"input": "temperature_2m", "operator": "<=", "threshold": 2.0, "unit": "°C"},
              {"input": "precipitation", "operator": ">", "threshold": 0.0, "unit": "mm"}]}
  ],
  "default": {"rule_id": "P0-no-warning",
              "explanation": "All required values were available and no rule fired."}
}
```

## 5. How the rating is worked out

```mermaid
flowchart LR
  W[Hourly forecast] --> R[Rules, per stretch at passing time]
  T[Passing times, 28 km/h] --> R
  R --> S[Rating and reason for each stretch]
  S --> L[Worst rating on each leg]
  L --> O[Overall rating]
  S --> G[Date and hour grid]
  G --> B[Better plan]
  N[Official notices] --> A[Road access, shown separately]
```

**Overall rating, first match wins**

1. Any High stretch: **High**, even if other stretches have no data. Say how many kilometres are missing.
2. Otherwise, any stretch with no data: **No data**, while still listing the known warnings.
3. Otherwise, any Medium stretch: **Medium**.
4. Otherwise: **Low**.

An official closure always appears above the rating and is never hidden by a Low.

## 6. What exists and what to build

| Part | Today | Work |
|---|---|---|
| Rules engine | Built and tested (`backend/domain/c1.py`) | Add the approved rules file and its hash |
| Stretch ratings, ranges, reasons | Built (`assess.py`). Empty while there are no rules | Check with real rules |
| Shorter stay and 15-minute test | Built (`comparisons.py`). Acts on High only | Show it on the page. Use the grid for Medium |
| Overall Low and Medium | The API's status separates High from the rest only | Work it out in the backend and add it to the answer |
| Date and hour grid | The request type exists in `ww.v1`. No endpoint | Add the answer type and `POST /v1/matrix` |
| January example | Stored as `CANDIDATE`, refused by the public API | Owner accepts it, then a page entry and label |
| Map and strips | Built, coloured by road access | Colour by rating. Keep access separate |
| Cards, better plan, grid, storm example | Not built | New frontend components |
| "Not assessed" notices | Shown on every trip and in the PDF | Replace with the prototype label |
| Recent-snow notice | Not built | Backend check over earlier stored hours. State how far back the data goes |

### The grid

One `POST /v1/matrix` call per day returns 24 trips: departures from 8 am to 1 pm, for stays of 1, 2, 3 and 4 hours. That follows PRD 8.7 and the existing request type.

- The page asks once for each day in the forecast, usually two or three days. The stay control then picks from answers it already has.
- Each cell holds its inputs, the rating for each leg, the overall rating, whether it is complete and the main stretch.
- It must agree exactly with `POST /v1/assess` for the same trip.
- Past departures are disabled with a reason.
- The calculation stays in the backend. The browser only displays it and picks among returned trips.

**Forecast reach:** live data covers about 48 hours, so late trips on the last day show No data.

## 7. Build order

Stop after any step and the site still works. Steps 1 to 4 are the minimum for the submission.

| Step | Work | Done when |
|---|---|---|
| **1** | Owner approves section 8. Record it in `decisions.md` as E7 | The entry exists |
| **2** | Switch on the rules, add the overall rating, update the tests that expect `UNKNOWN` | All Python tests pass, and section 2 is reproduced exactly |
| **3** | Headline, label, coloured map and strips, cards | Browser tests pass on desktop and phone sizes |
| **4** | Accept the January example and add "See a storm example" | It always shows its historical label, and live trips are unaffected |
| **5** | Grid endpoint and grid | Every cell matches a direct assessment |
| **6** | Better plan and 15-minute test | Suggestions match the grid, and none break the rules in section 3 |
| **7** | Recent-snow notice, checklist, PDF update | The PDF and the page say the same |

Then deploy, check the live site signed out, and record the video. Every deployment of the backend must pass `ScheduleState`, `AllowedOrigins` and `AlarmTopicArn`, or they return to their defaults.

### Checks that must pass

- Each rule fires at its limit and not just outside it.
- A missing temperature, dew point or precipitation gives No data, never Low.
- High plus missing data stays High and shows the missing distance.
- A road closure stays visible on a Low trip.
- January data never appears as live, and the live site never shows test data.
- The prototype label is on every result, the grid and the PDF.
- The words "safe", "clear" and "ice detected" never describe a rating.
- The grid's response time is measured on AWS, where only 10 Lambda runs can happen at once.

## 8. Decisions for the owner

| # | Decision | Recommendation |
|---|---|---|
| 1 | Replace D1 and E2 with a labelled prototype rating | Approved in chat on 20 December 2026. To be recorded as E7 |
| 2 | The four rules and their numbers (section 4) | Approve as written, or change them now, for a stated reason |
| 3 | Keep the High rating, although our own research advised against it | **Your call.** Without it, the 23 January storm shows only as Medium, and the shorter-stay search never runs |
| 4 | Accept the January 2026 replay for public use | Yes, always labelled "Historical example" |
| 5 | Show `MODERATE` as "Medium" | Yes |

## 9. Sources

1. Rasmussen et al. (1999), "The estimation of snowfall rate using visibility": light 0–1.0 mm/h, moderate 1.0–2.5 mm/h, heavy above 2.5 mm/h, as liquid equivalent. Read as quoted in a [NOAA forum post](https://vlab.noaa.gov/web/forecastbuilder/forums/-/message_boards/message/4191422). **The original paper was not checked.** [Paper record](https://data.ucar.edu/sq/dataset/the-estimation-of-snowfall-rate-using-visibility)
2. US Federal Highway Administration, [How do weather events impact roads?](https://ops.fhwa.dot.gov/weather/roadimpact.htm): freeway speeds fall 3–13% in light snow and 5–40% in heavy snow. These are US freeways, not mountain roads. Seen in search summaries only.
3. Minnesota Department of Transportation, [Black ice](https://www.dot.state.mn.us/winter/blackice.html), and National Geographic, [What is black ice?](https://www.nationalgeographic.com/environment/article/black-ice): general guidance that ice can form when the air is slightly above freezing. Seen in search summaries only.
4. Project evidence: `docs/evidence/d1-decision-package.md`, `docs/evidence/d1-calibration-protocol.md` and Master PRD §§5.3, 7, 8 and 13.
5. January weather: ERA5 reanalysis through Open-Meteo, CC BY 4.0. Contains modified Copernicus Climate Change Service information.
