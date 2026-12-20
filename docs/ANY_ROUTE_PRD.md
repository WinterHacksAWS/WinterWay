# PRD: plan a trip between any two places in the hills

**Status: approved by the project owner on 20 December 2026. Nothing here is built yet.** Written for `main` at `d452bfa`.
How to build it: [ANY_ROUTE_PLAN](ANY_ROUTE_PLAN.md).

This adds to the Master PRD 3.0. It does not replace it, and the master file is not edited. Where the two differ, this page
counts, through exception E6. Its text is in [section 13](#13-exception-e6) and goes into [decisions.md](decisions.md) as the first step.

The owner's 12 decisions are in [section 12](#12-what-the-owner-decided).

## 1. The idea

Today WinterWay knows one road: Shimla to Narkanda. With this change, a traveller picks **any two places in a supported hill area**,
by typing a name or tapping the map. WinterWay finds the main road between them and shows the same round-trip information
it shows for Shimla–Narkanda today.

The first area is Himachal Pradesh. Uttarakhand comes second.

**How it works, in three steps:**

1. **We prepare the whole area in advance**, on our own computer: every main road, the ground around it and a list of places.
2. **A schedule fetches the forecast** for the whole area every three hours, as it does now for five points.
3. **When someone picks two places**, our server finds the road in the prepared data and runs today's trip calculation on it.

So planning a trip calls no outside road, search or weather service. The same two places always give the same road.

## 2. What the traveller does

1. Opens the trip planner. It starts with Shimla to Narkanda, as today.
2. Changes **From** or **To** by typing ("kas…" suggests Kasauli and Kasol) or by choosing "Pick on map" and tapping.
3. Sees where the trip really starts and ends: "Kasauli. The nearest main road is 290 m away."
4. Sees the road that was found: its length, its main road names, its highest point, and any pass or long tunnel.
   If it climbs very high and a lower road exists, both are offered.
5. Chooses the day, departure time and stay, as today.
6. Gets the full result: the exposure notice, times, strips, map, stretch details and the Going / Coming back comparison.

## 3. What does not change

These rules come from the master PRD and the owner's decisions. They apply to every road.

- **Winter exposure stays "not assessed"** (D1, E2). The yellow notice comes first in every result.
- Missing data gives `UNKNOWN`. It never looks like good news.
- Official road access stays separate from weather. Without an official source it is "unverified", never "open".
- No road, weather, height or closure is ever invented.
- One calculation engine. The new part only prepares what the engine is given.
- Shimla–Narkanda keeps its own stored road and gives exactly the same answers as before.

## 4. Scope

| In the first release | Later, each with its own decision | Not planned |
|---|---|---|
| Himachal Pradesh, main roads only | Uttarakhand, then other hill states | Turn-by-turn navigation |
| Two places, by name or on the map | Stops on the way, overnight stays | Live traffic |
| Round trip on the same road | Small village roads | The plains, or all of India |
| A lower road offered beside a very high one | A choice of driving speeds | A verdict that a road is safe or open |
| Live forecast | Replay of past winters for other roads | Accounts or saved trips |

**Why not all of India at once?** Himachal Pradesh alone has about 13,300 km of mapped main roads, and Uttarakhand 19,100 km.
Each area must be built and its roads checked by someone who knows them. The code is the same for every area, so adding one later is mostly data work.

## 5. Requirements

All of these are required for release, unless the line says "Should".

| ID | Requirement | Tests |
|---|---|---|
| AR-01 | **The Shimla–Narkanda trip is unchanged.** It is the default. When both chosen places are among its seven towns, the stored road is used. A map click within 300 m of one of them counts as that town. If the new part is switched off or fails, this trip still works | AT-01 |
| AR-02 | **Choose by typing.** Suggestions appear from the second letter, from our own list of places. Other spellings work (Keylong and Keylang, Shimla and Simla). Places with the same name are told apart by the nearest town. What is typed is not sent anywhere | AT-02 |
| AR-03 | **Choose on the map.** Pick From or To, move around the map freely, then click or tap. The point gets a marker and a name such as "Near Jibhi". It can be moved by tapping again | AT-03 |
| AR-04 | **Show where the trip really starts.** The place is moved to the nearest main road and the distance is always shown. Over 500 m it is pointed out. Over 2 km the place is refused, and the nearest point on a main road is offered instead | AT-04 |
| AR-05 | **Show the supported area** on the map by shading everything away from its roads, not by drawing a state border. A place outside it is refused with a message that names the area. The road between two places may leave the area by up to 30 km | AT-05 |
| AR-06 | **Only real roads.** The road is made of mapped OpenStreetMap roads a car may use, in the allowed direction. No straight lines. The same two places always give the same road for the same area version | AT-06, AT-07 |
| AR-07 | **Describe the road before the result:** length, main road names, highest point outside tunnels, named passes and kilometres in tunnels | AT-08 |
| AR-08 | **Warn about high roads.** If the road goes above 3,000 m, say how high it goes and that WinterWay can't tell whether it is open. If another road stays lower, offer both and select the lower one | AT-09 |
| AR-09 | **Same road both ways.** The result uses one road in both directions. The server also checks the legal way back. If more than 1 km of it runs over 150 m away from the way out, the site says for how many kilometres the real way back differs | AT-10 |
| AR-10 | **Trip length** from 2 km to 150 km one way. The departure must be inside the forecast, as today | AT-11 |
| AR-11 | **Same calculation.** Today's engine works out times, comparisons and traces. The speed stays 28 km/h on every road and is shown beside the times | AT-12 |
| AR-12 | **Height and sun for every stretch**, from the prepared terrain. Missing terrain gives "not available". A stretch in a tunnel says so, and that the weather outside doesn't apply inside | AT-13 |
| AR-13 | **Weather from the area's own points**, fetched only by the schedule. The limits for "fresh" and "out of date" stay as they are. Where the road is over 300 m higher or lower than its forecast point, the site says so beside the temperature | AT-14, AT-15 |
| AR-14 | **Official notices belong to the road, not to one trip.** A closure recorded for a stretch applies to every trip that uses it, the Shimla–Narkanda trip included | AT-16 |
| AR-15 | **Same information.** Every item in [section 6](#6-what-the-result-shows) appears for any road | AT-17 |
| AR-16 | **Everyone can use it:** phone, keyboard only, screen reader, and without a map background. Typing a place does everything the map does | AT-18 |
| AR-17 | **Private.** Chosen places are not stored on the server and not written to any log | AT-19 |
| AR-18 | **The server decides.** A browser can send two positions or a road key, and nothing else about the road, weather or notices. Requests are limited in size and number | AT-20 |
| AR-19 | **Its own release gate**, closed until the owner opens it. While it is closed, the website shows today's planner | AT-21 |
| AR-20 | **Traceable data.** Every area has a version made from its content, with its sources, dates, checks and licences. The version appears in the result and in the printed plan | AT-22 |
| AR-21 | Should: a "copy link" for a trip. The link keeps the road key after the `#`, so it is not sent to a server when opened | — |

## 6. What the result shows

Everything in today's result, for any road:

| Shown today | What changes for another road |
|---|---|
| "Winter exposure not assessed" notice, first | Nothing |
| Official block, warnings, missing information | Nothing |
| Leave, reach, leave, back; distance; stay; 28 km/h | Names of the chosen places |
| Official road access line | Nothing. It stays "unverified" until that road has an official source |
| Forecast time and age, part of the trip outside the forecast | Uses the area forecast |
| Two strips and the town table | Up to 8 places along the road: the two ends, then passes, towns and villages, at least 3 km apart |
| 3D map, colours for going and coming back, moving dot and daylight | Fits the chosen road. Place labels no longer depend on fixed names |
| Stretch panel: previous and next, passages, access | The real road name ("NH-3", "MDR-29") instead of "NH-5" or "city road" |
| Going / Coming back comparison: temperature, dew point, rain, snowfall, sun and shade | Adds the height warning (AR-13) and the tunnel note (AR-12) |
| "Why this stretch is not assessed", traces and stretch details | Weather points are named after the nearest place |
| Official notices, data and sources, print | Area version, sources and licences |
| **New:** road summary | Length, road names, highest point, passes, tunnels, and how far the way back differs |

## 7. Rules for finding the road

**Roads.** OpenStreetMap roads tagged trunk, primary, secondary or tertiary, and the links between them. Roads closed to cars or marked private are left out. Village roads are not included.

**Which road.** The one with the lowest estimated driving time. This uses rough speeds by road type (trunk 45, primary 40, secondary 33, tertiary 25 km/h).
**They only choose the road.** They are never shown, and trip times always use 28 km/h.

**Who checks it.** Before release, at least 20 well-known trips are compared with an outside router and looked at by a person who knows the roads.
Every difference over 5% in length gets a written reason.

**The road key.** The server names a road by the area version, the start point, the end point and which choice it was. It can find the same road again from that key, so it stores nothing.

**High roads.** OpenStreetMap doesn't say which roads close in winter. We looked at 9,138 road entries (11,195 km), and none had a tag about seasons or closing. But Rohtang Pass, for example,
[stays closed from mid-November to May](https://www.tribuneindia.com/news/himachal/rohtang-pass-closed-to-traffic-after-snowfall). So height is the best general signal we have. For example, the notice would read:

> This road climbs to 3,978 m at Rohtang Pass. High passes can stay closed for months in winter. WinterWay has no official source for this road, so it can't tell you whether it is open. Ask the police or the road authority before you plan this trip.

The height limit only controls this notice and which road is selected first. It is not an exposure rule and gives no grade.

## 8. Weather for an area

- Roads are grouped into squares of 0.1° (about 10 km, close to the weather model's own grid). Each square with a main road gets one forecast point, on the road. Each stretch uses the nearest point, by today's rule.
- Himachal Pradesh needs about 360 points. This is an estimate: our test area had 133 squares for 4,889 km of road.
- The schedule fetches all points every 3 hours and publishes them together, or not at all. If a fetch fails, the last good forecast stays.
- That is about 2,900 calls a day. Open-Meteo's free service allows 10,000 a day and 600 a minute, **for non-commercial use only**. Each point counts as a call, as far as their price calculator shows.
  Himachal Pradesh and Uttarakhand together would need about 7,000. A third area needs a paid plan or a slower schedule.
- A trip never starts a weather request.

## 9. API and data

The contract stays `ww.v1`. Everything below is an addition. Old requests and answers keep working.

| Operation | What it does |
|---|---|
| `POST /v1/routes` (new) | Two positions in, one or two roads out |
| `POST /v1/context` (new) | A road key in, the usual context out: stretches, places, forecast window, notice |
| `POST /v1/assess` (exists) | Accepts an optional `route_key`. Everything else is the same |
| `GET /v1/context?mode=LIVE` (exists) | Unchanged. It still describes Shimla–Narkanda |

POST is used so that chosen places never appear in a web address or an access log.

```jsonc
// POST /v1/routes
{ "schema_version": "ww.v1", "mode": "LIVE",
  "origin": { "lon": 77.1095, "lat": 31.9579 }, "destination": { "lon": 77.1887, "lat": 32.2432 } }

// Answer, shortened. The values are examples.
{ "schema_version": "ww.v1", "area_id": "himachal", "area_version": "himachal-r1-0123456789ab",
  "origin": { "road_lon_lat": [77.1093, 31.9580], "distance_to_road_m": 17, "near_place": "Kullu" },
  "destination": { "road_lon_lat": [77.1885, 32.2428], "distance_to_road_m": 51, "near_place": "Manali" },
  "options": [ { "route_key": "himachal-r1-0123456789ab:18234:20911:a",
    "length_m": 40700, "roads": [ { "label": "NH-3", "length_m": 38600 } ],
    "highest_point_m": 2010, "passes": [], "tunnel_m": 0, "return_differs_m": 800,
    "geometry_coordinates_lon_lat": [[77.1093, 31.9580], [77.1885, 32.2428]] } ] }
```

**Additions to existing shapes**, all optional. The contract refuses fields it doesn't list, so each one must be added there: `route_key` in the assess request; `route_summary` and `capabilities.any_route` in the context; `road_label` and `tunnel_m` on a stretch;
`name` on a weather point; a third road section, `AREA_ROAD`; and the error codes below.

**New data**, under `data/areas/`: the road network, terrain, weather points, places and the shape of the supported area, with a manifest. Our test suggests 10 to 20 MB for Himachal Pradesh.
It travels with the server code, as today's road does, so it needs no new AWS service.

## 10. When something goes wrong

| Case | Code | What the traveller reads |
|---|---|---|
| Place outside the area | `OUTSIDE_AREA` | "WinterWay covers Himachal Pradesh so far. This place is outside it." |
| No main road within 2 km | `NO_ROAD_NEARBY` | "The nearest main road is 5.2 km away. Start from there instead?" with a button |
| The two places aren't connected | `NO_ROUTE_FOUND` | "We couldn't find a main road between these places." |
| Too short or too long | `TRIP_LENGTH_UNSUPPORTED` | "This road is 244 km. WinterWay plans up to 150 km each way." |
| Area data missing or damaged, or the gate closed | `AREA_UNAVAILABLE` | "Other roads aren't available right now. Shimla–Narkanda still works." with a button |
| Area forecast missing | `WEATHER_UNAVAILABLE` (exists) | Today's message |
| New forecast or area version since the page loaded | `CONTEXT_CHANGED` (exists) | The trip is checked again, as today |
| Too many requests | HTTP 429 (exists) | Today's message |
| Map background doesn't load | none | Typing still works, and the road is still drawn |

After a refusal, no old times stay on the screen.

**Words to avoid:** safe, clear, open (without an official notice), best route, recommended. Say "road found", "unverified" and "not assessed".

## 11. Privacy, speed and limits

- A chosen place can be someone's home. The server uses it to answer and then forgets it. Logs hold only the status, the time taken and a reference number. The browser keeps the trip for that tab only, as today.
- The map background loads picture tiles from OpenFreeMap and AWS Open Data, as today. Those services can see roughly which part of the map is on screen. The "Data & sources" page must say so. Today it only names them.
- The map shows no country or state borders, as today.

| Target, on AWS | Limit |
|---|---|
| Find a road, server in use | 3 s |
| Find a road, first request after a quiet hour | 12 s (the function stops at 15 s) |
| A trip result for a 150 km road | 3 s |
| Size of that result, compressed | 100 KB. Scaling today's result gives about 50 KB |
| Road searches accepted | 1 a second, short bursts of 3. The AWS account runs at most 10 functions at once, for the website, the API and the forecast together |

## 12. What the owner decided

The owner accepted these 12 answers on 20 December 2026. Only the owner can change them. AD-13 is still open.

| # | Question | Decided | Why |
|---|---|---|---|
| AD-1 | Allow this feature, which the master PRD excludes and the freeze forbids | Yes, as E6 | Without it no code may be written |
| AD-2 | When: before or after the hackathon submission | Building may start now, on its own branch. **Nothing goes into `main` or onto AWS before the current version is submitted and the owner says so** | The site is public and works. The AWS account's limits are small and shared, so an accident would hit the judged version |
| AD-3 | First areas | Himachal Pradesh, then Uttarakhand | Shimla–Narkanda is in it, so results can be compared with today's |
| AD-4 | Trip length | 2 to 150 km one way | At 28 km/h, 150 km and back with the longest stay (4 h) takes 14 h 43 min. Shimla–Manali (about 241 km) is therefore refused at first |
| AD-5 | Distance from a main road, and from a stored town | Point it out over 500 m, refuse over 2 km. Within 300 m of one of the seven stored towns counts as that town | In the test area, all 29 towns were within 500 m and 92% of 685 villages within 2 km |
| AD-6 | High-road notice: height and wording | 3,000 m and the text in section 7 | It is above the highest point of the stored road (2,723 m) and below passes such as Rohtang |
| AD-7 | When to mention a different way back | More than 1 km lying over 150 m away | Catches Mandi–Kullu (14.8 km) and ignores the two sides of a divided road |
| AD-8 | One speed on every road | 28 km/h, shown beside the times | It is the only approved pace. It is slow for a four-lane road and may be fast for a pass |
| AD-9 | The contract additions in section 9 | Yes | The owner owns the contract |
| AD-10 | Offline downloads and one offline tool | Yes: two road files (226 and 354 MB), up to about 1.7 GB of terrain and the package `osmium` 4.4.0 (BSD licence) | They stay on our computer. The second road file covers the Uttarakhand side of the 30 km margin |
| AD-11 | Scheduled forecast for about 360 points | Yes, while the project is non-commercial. Switching it on is part of AD-13 | Section 8 |
| AD-12 | Height difference worth mentioning | 300 m | Roughly 2 °C in ordinary air |
| AD-13 | Deploying, the first area forecast, its schedule, its gate | **Still open.** Each one needs its own yes | As for the first release |

## 13. Exception E6

Paste this into `docs/decisions.md`, after E5.

```markdown
### E6. Trips between any two places in a supported hill area (20 December 2026)

**Departs from** Master PRD §2.3 and §12 (no second corridor, no other roads), §4 and §18.1 D01 (one road),
§5.1 (seven towns), §6.1 (five weather points in one request), §10.3 (only listed origins), §11.1 (four operations)
and §16.3 (feature freeze).

**Decision.** Build `docs/ANY_ROUTE_PRD.md`, following `docs/ANY_ROUTE_PLAN.md`, as an addition to the Master PRD.

1. The feature is allowed, although the Master PRD excludes it.
2. Building may start now, on its own branch. Nothing goes into `main` or onto AWS before the current version is submitted and the owner says so.
3. Himachal Pradesh first, then Uttarakhand.
4. Trips of 2 to 150 km one way.
5. A start or end over 500 m from a main road is pointed out. Over 2 km it is refused. Within 300 m of one of the seven stored towns counts as that town.
6. Above 3,000 m, the high-road notice is shown (new PRD, section 7). It is not an exposure rule.
7. A different way back is mentioned when more than 1 km of it lies over 150 m away.
8. One pace, 28 km/h, on every road.
9. The additions to `ww.v1` listed in the new PRD, section 9.
10. Offline downloads: two road files from Geofabrik (226 and 354 MB) and up to about 1.7 GB of Copernicus terrain. The package `osmium` 4.4.0, for offline use only.
11. A scheduled forecast for about 360 points, while the project is non-commercial.
12. A height difference of over 300 m between the road and its forecast point is mentioned.

**Still needs its own yes each time (AD-13).** Deploying, the first area forecast, turning on its schedule, opening its gate.

**Affected.** R01, R02, R03, R07, R10, R12, R13 and R15, with tests T01, T02, T03, T07, T10, T12, T18, T19 and T21. For the stored road
they stay as they are. For other roads, AR-01 to AR-21 and AT-01 to AT-22 of the new PRD apply. What E3 defers stays deferred on every road.

**API.** Two new operations, `POST /v1/routes` and `POST /v1/context`, and an optional `route_key` in `POST /v1/assess`. Old requests and answers keep working.

**Reading used, not one of the 12 decisions.** Reading 9 above stays for the stored road: places at most 100 m away, cuts at mapped points.
On other roads, decision 5 sets the distance. Where two mapped points are far apart, the mapped line between them is cut.

**Unchanged.** Every exposure grade stays `UNKNOWN` (D1) and the notice comes first (E2). Official access stays separate.
The stored Shimla–Narkanda road and its answers stay as they are. No weather, road or terrain service is called while a trip is planned.

**Condition.** The new part has its own release gate, `any_route_public`, which is closed. Only the owner opens it, after AT-01 to AT-22 pass.

Approved by the project owner in chat on 20 December 2026: "Accept all 12".
```

## 14. Acceptance tests

| ID | The feature passes when |
|---|---|
| AT-01 | For fixed inputs, the Shimla–Narkanda answer is identical before and after the change, apart from the new optional fields. It still works with the area data deleted and with the new gate closed |
| AT-02 | Typing finds Keylong, Keylang, Simla and Narkanda. Two villages with one name are told apart. The browser's network log shows no request while typing |
| AT-03 | Tapping sets From, then To, on a phone-sized and a desktop screen. Tapping again moves the point |
| AT-04 | Places 100 m, 900 m and 3 km from a main road are accepted, accepted with a note, and refused with an offer |
| AT-05 | A place just outside the area is refused. A trip whose road briefly leaves the area is found |
| AT-06 | Every step of 200 random roads exists in the stored OpenStreetMap data, goes in an allowed direction, and avoids roads closed to cars |
| AT-07 | The same request gives the same key and the same road in two separate processes. A key from an old area version gives `CONTEXT_CHANGED` |
| AT-08 | The summary adds up: road lengths to the total, tunnels to the mapped ones, and the highest point to the stored heights |
| AT-09 | A road over 3,000 m shows the notice. Where a lower road exists, both are offered and the lower one is selected |
| AT-10 | Mandi to Kullu says the way back differs. Shimla to Rampur doesn't |
| AT-11 | Trips of 1 km and 200 km are refused. 149 km works. A late trip that runs past the forecast is marked, as today |
| AT-12 | For three roads, the times match a calculation by hand at 28 km/h |
| AT-13 | Terrain with a hole gives "not available" there and nowhere else. Stretches in the Atal Tunnel say they are in a tunnel |
| AT-14 | While planning, the server calls no weather, road or search service. A failed fetch leaves the previous forecast in place |
| AT-15 | An old forecast is treated exactly as on the Shimla–Narkanda trip. A missing hour stays missing. A large height difference is mentioned |
| AT-16 | A test notice on a shared stretch blocks both the stored trip and an area trip over it, and no other trip |
| AT-17 | Every row of section 6 is found on the page for three roads, at both screen sizes |
| AT-18 | A trip can be planned with the keyboard only. The automatic accessibility check finds nothing serious. A person has tried a screen reader |
| AT-19 | After 20 trips, a search of every log finds no position, place name or road key |
| AT-20 | Wrong, huge, extra and out-of-range inputs get a 400 with a short message |
| AT-21 | With the gate closed, the new operations answer `AREA_UNAVAILABLE` and the website shows today's planner |
| AT-22 | Building the area twice from the same files gives the same version. A changed byte is refused. Sources and licences are on the "Data & sources" page |

At least 20 known trips must also be checked by a person, as section 7 describes. Expected lengths are in the [plan](ANY_ROUTE_PLAN.md#10-known-answers).

## 15. What we tested on 20 December

These were throwaway tests on one Windows computer, with real map data from OpenStreetMap. They show the approach is possible. **They are not proof that the feature works.**
No forecast was fetched, no terrain was downloaded and nothing ran on AWS.

| Question | Result |
|---|---|
| Can plain Python find the road fast enough? | Yes. 200 random trips in a network of 11,195 km took 35 ms in the middle case and 93 ms at most. 7 of the 200 found no road: one end was on a piece of road that can't be reached both ways on the map. The real build leaves such pieces out |
| Is the network small enough? | Yes. 4.4 MB compressed, loaded in 0.9 s |
| How long does the terrain take to prepare? | 67 ms for each 250 m of road with today's code, so about an hour for Himachal Pradesh |
| Do the roads match an outside router? | Mostly. See the table below |

| Trip | Our test, there | Outside router, there / back | Way back over 150 m away |
|---|---|---|---|
| Manali–Keylong | 70.1 km | 70.3 / 70.2 km | 0 km |
| Kullu–Manali | 40.7 km | 40.2 / 40.9 km | 0.8 km |
| Shimla–Manali | 240.9 km | 244.2 / 242.9 km | 17.4 km |
| Shimla–Narkanda | 58.2 km | 60.6 / 60.6 km | 0 km |
| Mandi–Kullu | 70.5 km, by NH-3 | 65.3 / 65.2 km, by smaller roads | 14.8 km |
| Solan–Shimla | 51.7 km | 59.3 / 55.3 km | 0 km |
| Kasauli–Shimla | 75.6 km | 83.4 / 80.0 km | 1.3 km |

The last two differ only inside Shimla. Up to there, both follow the same road. The outside router then drives 7.7 km more through the town, to a smaller street nearer the centre point.
So the starting street inside a town can change a trip by several kilometres. That is why AR-04 always shows the starting point.

## 16. Sources

Read on 20 December 2026.

- Roads: [OpenStreetMap](https://www.openstreetmap.org/copyright) (ODbL), ready-made files by [Geofabrik](https://download.geofabrik.de/asia/india.html), [Overpass rules](https://wiki.openstreetmap.org/wiki/Overpass_API), [outside router and its rules](https://routing.openstreetmap.de/about.html)
- Terrain: [Copernicus GLO-30 on AWS](https://registry.opendata.aws/copernicus-dem/)
- Weather: [Open-Meteo terms](https://open-meteo.com/en/terms), [prices and how calls are counted](https://open-meteo.com/en/pricing), [GFS model](https://open-meteo.com/en/docs/gfs-api)
- AWS limits: [HTTP API](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-quotas.html), [Lambda](https://docs.aws.amazon.com/lambda/latest/dg/gettingstarted-limits.html)
- Place search we decided against: [Nominatim policy](https://operations.osmfoundation.org/policies/nominatim/)
- Routing we decided against: [AWS Service Terms, section 82](https://aws.amazon.com/service-terms/)
- Winter closure of Rohtang Pass: [The Tribune, 9 October 2025](https://www.tribuneindia.com/news/himachal/rohtang-pass-closed-to-traffic-after-snowfall)
