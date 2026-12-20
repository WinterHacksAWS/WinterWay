# Submission pack

Draft for PRD §17, updated 19 December 2026. It describes only what exists today.
**WinterWay is not deployed**, so the parts that need AWS are marked and must not
be filled in until there is a real deployment to point to.

PRD §16.3 set the feature freeze at Saturday 19 December, 18:00 IST (the owner lifted it
that evening), and sets the internal submission target at Sunday 20 December, 20:30 IST. Check the event form for the real closing time.

## Write-up

**The problem.** A mountain trip can look fine in the morning, while the same
stretch of road is in a very different state hours later on the way home. The
traveller controls two things: when to leave and how long to stay.

**What it does.** WinterWay plans a round trip on the Shimla–Narkanda road
(60.6 km each way, 40 stretches). Pick a day, a departure time and a stay, and it
shows:

- when you pass each town and stretch, going out and coming back, on two strips
  and a map;
- official road access for each stretch, kept apart from the weather;
- the same stretch side by side, going and coming back: what the weather model said
  for the hour of each passage and the estimated shade from the surrounding hills,
  with what differs;
- warnings about missing data, and which departure times the forecast covers;
- a one-click PDF of the trip (Download PDF) for use without a network: the same warnings, the town times, the light, an outline map of the road, the official notices and the time it was made.

**What it refuses to do.** WinterWay does not grade winter exposure. We looked for
a scientific basis for the cut-offs across ten winters of free data and found no
record of road outcomes to test them against. So there are no cut-offs, and every result says, above
everything else, that winter exposure has not been assessed. If that notice is
ever missing from an answer, the site shows no trip at all.

**How it is built.** A Python engine does all the calculation and one JSON Schema
defines the API. The React and MapLibre website only displays what the API
returns. Road data is from OpenStreetMap, terrain from Copernicus GLO-30 and
weather from Open-Meteo (NOAA GFS). Full credits are in the [README](../README.md).

**AWS.** *Not deployed. Replace this paragraph only after a real deployment.* The code and
template are written for API Gateway, Lambda, S3, DynamoDB, EventBridge Scheduler and
CloudWatch in `ap-southeast-2`. They pass their tests against stand-ins for AWS, and have never run on
AWS. Hosting the website on Amplify is not set up.

**AI tools.** Claude Code (Anthropic) wrote code, tests and documentation under the
project owner's direction. *Owner: add any other AI tool the team used.*

**Not built, and not claimed.** Exposure grades, the shorter-stay suggestion, delay
comparisons, the day outlook, the historical replay, an official road-status
source and cloud hosting. Scheduled forecast updates are written but have never run on AWS. The
reasons are in the [gap audit](evidence/project-status-and-prd-gap-audit.md).

**Fog camera.** The website's second page, and an experiment. It clears some fog from a photo or camera picture and marks vehicles and people, all inside
the browser. It is not in the original specification, it misses things, and it must not be used to
decide that a road is clear. Say that wherever it is mentioned.

**Evidence.** [Test report](evidence/m6-test-report.md),
[end-to-end status](evidence/END_TO_END_PROJECT_STATUS.md), [screenshots](evidence/screenshots/),
[sensitivity and timing](evidence/e10-sensitivity-and-timing.md) and
[local measurements](evidence/m6-local-measurements.json).

## Video script for what exists today

The PRD's 2 min 45 s plan (§17.1) relies on the replay, the stay suggestion and an
AWS run, none of which can be shown. This version runs about 2 min 15 s and leaves
30 seconds for the AWS proof if it becomes real. Read the numbers off the screen
while recording, because they change with the forecast.

| Time | Screen | Say |
|---|---|---|
| 0:00–0:15 | First screen | "We want two hours in Narkanda. When will we be on each part of this road on the way home?" |
| 0:15–0:35 | The exposure notice | "First, what it doesn't know. There are no tested rules for winter exposure, so WinterWay doesn't grade it, and says so before anything else." |
| 0:35–1:00 | Four times, then the two strips | "These are the same stretches going out and coming back, on one road axis, with the time we pass each town." |
| 1:00–1:20 | Drag the stay slider | "Staying longer moves every return time. The outward trip doesn't change." |
| 1:20–1:50 | Select a stretch near Matiana, read "Going vs Coming back" | "Same stretch, two times of day. Here is what the model says for each passage and what differs. It describes the air, not the road surface." |
| 1:50–2:05 | Official road access line | "Road access is separate. No official source is connected, so it says unverified, not open." |
| 2:05–2:15 | Download PDF | "The PDF keeps the warnings, the times and a map of the road, for when there is no signal in the hills. Plan the visit with the journey home in view." |
| +0:30 | *AWS proof* | *Only with a real scheduled run and the matching forecast on screen. Hide secrets.* |

To record locally, start the site as the README describes. Say in the video that
it runs on your own computer, because nothing on the screen says so.

The stored forecast has been out of date since about 3:55 am on 19 December. The site says so and shows no
temperatures, so the 1:20 comparison would show "Not available". Record within 7 hours of a fetch.
After **20 December, 20:30 IST** the site refuses every departure. Fetch a newer one before recording,
with the owner's approval: `python -m scripts.refresh_forecast`.

## Checklist (PRD §17.2)

| Item | State |
|---|---|
| Team registration, student verification, eligibility | **Owner** |
| Built during the event, with real repository history | Done. History was rewritten once to remove co-author lines: see the [hash map](evidence/commit-hash-map.md) |
| No secrets in the repository | A search of the files and the full history for common key formats found none. None are used or needed |
| Public repository with setup, architecture, limitations and credits | Done: <https://github.com/WinterHacksAWS/WinterWay> is public |
| Licence file | **Owner** must choose one (audit finding L15) |
| Write-up | Drafted above. AWS part open |
| AWS proof in the video | **Blocked:** nothing is deployed. [NEXT_STEPS](NEXT_STEPS.md), steps 1 to 7 |
| Video under three minutes, checked signed out | **Owner** records it. Script above |
| Test the deployment address and the one-click replay | **Blocked:** neither exists |
| Expired forecast, missing source and no official evidence give the stated response | Tested locally |
| Submit once through the form and keep the receipt | **Owner** |

## Decisions that shape the submission

The full list is in [NEXT_STEPS](NEXT_STEPS.md#decisions-the-owner-needs-to-make).

1. Whether to deploy to AWS. "Built on AWS" is one of the five judging criteria
   (PRD §17), and today there is code but nothing running to show for it.
2. Whether to open the public release gate. Until then a public site would show
   only [this page](evidence/screenshots/release-gate-closed.png).
3. Whether to submit with exposure not assessed.
