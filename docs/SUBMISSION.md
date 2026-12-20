# Submission pack

> Written before the final version. For what WinterWay does now, read the [README](../README.md): trips across Himachal
> Pradesh, three weather levels, the day and hour grid, official alerts and the storm example were added that evening.

Draft for PRD §17, updated 20 December 2026. It describes only what exists today.
**WinterWay is live on AWS:** <https://j4wjg4iosnitsibmcuhe53rus40asuxl.lambda-url.ap-southeast-2.on.aws/>

PRD §16.3 set the feature freeze at Saturday 19 December, 18:00 IST (the owner lifted it
that evening), and sets the internal submission target at Sunday 20 December, 20:30 IST. Check the event form for the real closing time.

## Write-up

**The problem.** A mountain trip can look fine in the morning, while the same
stretch of road is in a very different state hours later on the way home. The
traveller controls two things: when to leave and how long to stay.

**What it does.** WinterWay plans a round trip on the Shimla–Narkanda road
(60.6 km each way, 40 stretches). Pick a day, a departure time and a stay, and it
shows:

- one outcome first, such as "Lower modelled exposure" or "Moderate exposure on the way back", with where and when;
- when you pass each town and stretch, going out and coming back, on two strips
  and a map;
- official road access for each stretch, kept apart from the weather;
- the same stretch side by side, going and coming back: what the weather model said
  for the hour of each passage and the estimated shade from the surrounding hills,
  with what differs;
- what happens if you leave home later or leave your destination 15 minutes late;
- warnings about missing data, and which departure times the forecast covers;
- a one-click PDF of the trip (Download PDF) for use without a network: the same warnings, the town times, the light, an outline map of the road, the official notices and the time it was made.

**What it refuses to do.** WinterWay doesn't claim to know the road. We looked for
a scientific basis for exposure cut-offs across ten winters of free data and found no
record of road outcomes to test them against. So it uses one plain rule, labelled as a prototype: a stretch is
Moderate when the forecast shows snowfall in the hour you pass it. It never says "safe", says beside
every result that ice, frost, snow lying on the road and closures are not assessed, and
shows missing data as unknown, never as low.

**How it is built.** A Python engine does all the calculation and one JSON Schema
defines the API. The React and MapLibre website only displays what the API
returns. Road data is from OpenStreetMap, terrain from Copernicus GLO-30 and
weather from Open-Meteo (NOAA GFS). Full credits are in the [README](../README.md).

**AWS.** WinterWay runs in `ap-southeast-2` (Sydney). EventBridge Scheduler starts a Lambda function every 3 hours. It
fetches the forecast, checks it, stores it in S3 and then moves a pointer in DynamoDB, so a bad fetch never replaces a
good forecast. API Gateway and a second Lambda function answer trips from that forecast with the same engine the tests
use. CloudWatch keeps the logs, and alarms send an email when a fetch fails or is missed. The website is served by
a third Lambda function, because this new account can't use CloudFront or Amplify Hosting yet. Everything is defined in AWS SAM and CloudFormation.
Proof: [deployment evidence](evidence/aws-deploy-2026-12-20.md).

**AI tools.** Claude Code (Anthropic) wrote code, tests and documentation under the
project owner's direction. *Owner: add any other AI tool the team used.*

**Not built, and not claimed.** Exposure grades above Moderate, the day outlook, the departure and stay grid, the
historical replay and an official road-status source. The shorter-stay search is built, but it acts only on a High grade, which the
current rule never gives. The reasons are in [decisions](decisions.md) and the [gap audit](evidence/project-status-and-prd-gap-audit.md).

**Fog camera.** The website's second page, and an experiment. It clears some fog from a photo or camera picture and marks vehicles and people, all inside
the browser. It is not in the original specification, it misses things, and it must not be used to
decide that a road is clear. Say that wherever it is mentioned.

**Evidence.** [Test report](evidence/m6-test-report.md),
[end-to-end status](evidence/END_TO_END_PROJECT_STATUS.md), [screenshots](evidence/screenshots/),
[sensitivity and timing](evidence/e10-sensitivity-and-timing.md) and
[local measurements](evidence/m6-local-measurements.json).

## Video script for what exists today

The PRD's 2 min 45 s plan (§17.1) relies on the replay and the stay suggestion, which can't be shown.
This version runs about 2 min 15 s, plus 30 seconds of AWS proof. Read the outcome and the numbers off the
screen while recording, because they change with the forecast.

| Time | Screen | Say |
|---|---|---|
| 0:00–0:15 | First screen | "We want two hours in Narkanda. When will we be on each part of this road on the way home?" |
| 0:15–0:35 | The outcome at the top | "The outcome comes first, from the live forecast. Right beside it is what it doesn't know: ice, frost and snow already on the road." |
| 0:35–1:00 | Four times, then the two strips | "These are the same stretches going out and coming back, on one road axis, with the time we pass each town." |
| 1:00–1:20 | Drag the stay slider, then "If your plans change" | "Staying longer moves every return time. And here is what happens if we leave late." |
| 1:20–1:50 | Select a stretch near Matiana, read "Going vs Coming back" | "Same stretch, two times of day. Here is what the model says for each passage and what differs. It describes the air, not the road surface." |
| 1:50–2:05 | Official road access line | "Road access is separate. No official source is connected, so it says unverified, not open." |
| 2:05–2:15 | Download PDF | "The PDF keeps the warnings, the times and a map of the road, for when there is no signal in the hills. Plan the visit with the journey home in view." |
| +0:30 | AWS proof | Show one scheduled run in CloudWatch and the same forecast ID on the site's "Data & sources" page. Hide account details. |

Record the live site. Its forecast is fetched every 3 hours, so it is always in date while the schedule is on.

## Checklist (PRD §17.2)

| Item | State |
|---|---|
| Team registration, student verification, eligibility | **Owner** |
| Built during the event, with real repository history | Done. History was rewritten once to remove co-author lines: see the [hash map](evidence/commit-hash-map.md) |
| No secrets in the repository | A search of the files and the full history for common key formats found none. None are used or needed |
| Public repository with setup, architecture, limitations and credits | Done: <https://github.com/WinterHacksAWS/WinterWay> is public |
| Licence file | **Owner** must choose one (audit finding L15) |
| Write-up | Drafted above |
| AWS proof in the video | Ready to record: scheduled runs have published since 20 December, 05:29 IST ([evidence](evidence/aws-deploy-2026-12-20.md)) |
| Video under three minutes, checked signed out | **Owner** records it. Script above |
| Test the deployment address and the one-click replay | Address tested on 20 December. The replay is not built |
| Expired forecast, missing source and no official evidence give the stated response | Tested locally |
| Submit once through the form and keep the receipt | **Owner** |

## Decisions that shape the submission

The full list is in [NEXT_STEPS](NEXT_STEPS.md#decisions-the-owner-needs-to-make).

1. Deployed to AWS on 20 December (E4), and open to the public (E5).
2. Exposure graded by one prototype rule (E7).
3. Still open: the licence, and keeping the AWS schedule on until judging ends.
