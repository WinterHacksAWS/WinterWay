<div align="center">

# WinterWay

**Know whether you can go, and make it back.**

Plans winter road trips between any two places in Himachal Pradesh, and shows the weather on every stretch at the
time you pass it, going and coming back.

### [Open the live site](https://j4wjg4iosnitsibmcuhe53rus40asuxl.lambda-url.ap-southeast-2.on.aws/)

[![CI](https://github.com/WinterHacksAWS/WinterWay/actions/workflows/ci.yml/badge.svg)](https://github.com/WinterHacksAWS/WinterWay/actions/workflows/ci.yml)

</div>

![The WinterWay home page: any road in Himachal](docs/images/home.jpg)

## The problem

A mountain road can look fine in the morning and be very different on the drive home, hours later. Weather apps
describe a town. Map apps describe a route. Neither says what the weather will be **on each part of the road when you
get there, in both directions**.

WinterWay is for tourists, families, taxi drivers and anyone who drives in Himachal in winter.

## What it does

![WinterWay's risk analysis for a trip from Manali to Keylong](docs/images/risk-analysis.jpg)

| Feature | What you get |
|---|---|
| **Any route** | Trips between any two places on Himachal's main roads, with search that forgives spelling mistakes |
| **Risk analysis** | A Low, Medium or High weather level, with the stretch, time and reason |
| **Best time to go** | A grid of departure days and hours for up to four days, and a better plan when there is one |
| **If you leave late** | The trip checked again for later starts and a late return |
| **3D map** | The road coloured by weather level, going and coming back, with the light along the drive |
| **Official alerts** | Live Government of India alerts, matched to your road and travel time |
| **High-pass warning** | A clear notice on roads above 3,000 m, which can stay closed for months |
| **PDF** | The whole trip on paper, for places without signal |
| **Storm example** | The January 2026 storm, always labelled as history, to show what High looks like |
| **Fog camera** | An experiment: clears some fog from a picture and marks vehicles and people, all in the browser |

| Best time to go | A storm, for comparison |
|---|---|
| ![Grid of departure days and hours](docs/images/best-time.jpg) | ![High weather level in the January 2026 storm](docs/images/storm-example.jpg) |

**Try it:** open the site, press **Manali – Keylong**, then open **Menu → Storm example**. The first search of a new
route can take 10 to 15 seconds.

## How it works

1. It finds the road between your two places and cuts it into short stretches.
2. It works out when you pass each stretch, both ways, at a steady 28 km/h.
3. It reads the forecast for that place and hour.
4. It gives each stretch a level from three fixed rules:

| Level | Rule for the hour you pass |
|---|---|
| **High** | 0 °C or colder, with at least 1 mm of rain or snow |
| **Medium** | Any snowfall, or 0 °C or colder |
| **Low** | Neither is forecast |
| **No data** | A required value is missing. It is never shown as Low |

On archived forecasts for nine days when NH-5 was reported closed or diverted, the rules gave High on seven and Medium
on two. That is a small test on news reports, not proof. The reasoning is in [docs/decisions.md](docs/decisions.md) (E8).

## Architecture on AWS

```mermaid
flowchart LR
  S[EventBridge Scheduler<br/>every 3 hours] --> F[Lambda<br/>2 forecast jobs]
  W[Open-Meteo<br/>NOAA GFS] --> F
  F -->|1. save and check| B[(S3<br/>forecasts)]
  F -->|2. move pointer| D[(DynamoDB)]
  U([Traveller]) --> L[Lambda function URL<br/>website]
  U --> G[API Gateway<br/>HTTP API]
  G --> A[Lambda<br/>trip engine]
  A --> D
  A --> B
  A --> N[NDMA SACHET<br/>official alerts]
  F -.-> C[CloudWatch alarms] -.-> M[SNS email]
```

A forecast is saved and checked before the pointer moves, so a failed fetch never replaces a good forecast.

| AWS | Used for |
|---|---|
| **Lambda** | Two forecast jobs, the trip API (Python 3.13) and the website (Node.js 22) |
| **API Gateway** | Public HTTP API with rate limits |
| **S3** and **DynamoDB** | Stored forecasts, and which one is current |
| **EventBridge Scheduler** | New forecasts every 3 hours |
| **CloudWatch** and **SNS** | Logs, six alarms and alert emails |
| **SAM** and **CloudFormation** | Everything above, defined as code in [infra/](infra/README.md) |

It runs in Sydney (`ap-southeast-2`). Proof of the first deployment:
[docs/evidence/aws-deploy-2026-12-20.md](docs/evidence/aws-deploy-2026-12-20.md).

## Real data only

| Data | Source |
|---|---|
| Weather | NOAA GFS through Open-Meteo, at 537 points across the state |
| Roads | OpenStreetMap |
| Heights and shade | Copernicus GLO-30 |
| Official alerts | NDMA SACHET, Government of India |
| Storm example | ERA5 reanalysis, January 2026 |

## Limits

- Levels describe **forecast weather, not the road surface**. Ice, snow already on the road and closures are not assessed.
- **No public live feed of road closures exists for Himachal that we could find.** WinterWay never says a road is open.
  It asks you to call the district helpline, 1077.
- Travel times assume a steady 28 km/h without stops.
- Nobody who knows these roads has reviewed the routes yet.
- The fog camera misses things. Never use it to decide that a road is clear.

## Run it on your computer

Needs Python 3.13 or newer and Node 24 or newer. These commands are for Windows PowerShell.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev,gis]"
npm --prefix frontend ci
```

Start the API in one terminal and the website in another, then open <http://localhost:5173>.

```powershell
python -m scripts.local_api
```

```powershell
npm --prefix frontend run dev
```

The stored forecast is from 20 December 2026. To fetch new ones, run `python -m scripts.refresh_forecast` and
`python -m scripts.refresh_area_forecast`.

## Tests

```powershell
python -m pytest
npm --prefix frontend test
npm --prefix frontend run test:e2e
```

There are about 2,400 Python tests, 133 website tests and 100 browser tests, including accessibility checks. GitHub runs the
Python tests on Windows and Linux. The browser tests build the site first.

## Repository

| Path | Contents |
|---|---|
| `backend/` | Trip engine, data loaders, API and forecast jobs |
| `frontend/` | Website (React, TypeScript, MapLibre) and the fog camera |
| `contracts/` | The one JSON Schema that defines the API |
| `infra/` | AWS SAM and CloudFormation templates |
| `config/` | Weather rules, data sources and release switches |
| `data/` | Versioned roads, terrain and stored forecasts |
| `tests/` | Python tests and test data |
| `docs/` | Decisions, API reference, deployment guide and evidence |

Start with [decisions](docs/decisions.md), the [API reference](docs/API_REFERENCE.md) and the
[AWS deployment guide](docs/AWS_DEPLOYMENT_RUNBOOK.md). Older plans and audits in `docs/` are kept as records of the
day they were written.

## Team

| Member | Main work |
|---|---|
| **Ansh Darji** (lead) | Trip engine, data checks, risk analysis, AWS deployment |
| **Swastik Gupta** | Forecast pipeline, AWS infrastructure, statewide routes |
| **Ayush** | Website design, home page, trip planner, PDF |
| **Saharsh Srivastava** | Website foundation, fog camera, automatic tests, route search speed |

Built for the WeMakeDevs × AWS Winter Hacks hackathon, December 2026. Claude Code (Anthropic) was used as a coding assistant.

## Licence

The code is under the [MIT License](LICENSE). Data, fonts and models made by others keep their own licences, listed below
and beside the files.

## Data credits

- Road data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright),
  Open Database License 1.0. Files under `data/route/` are derived from it and
  carry the same licence.
- Official alerts: [NDMA SACHET](https://sachet.ndma.gov.in/), Government of India.
- Weather data by [Open-Meteo.com](https://open-meteo.com/), CC BY 4.0. The
  replay and research data contain modified Copernicus Climate Change Service
  information (ERA5, ERA5-Land); the live forecast is NOAA GFS.
- Research data: IMD gridded rainfall (Pai et al. 2014); MODIS MOD10A1,
  MYD10A1 and MOD11A1 (NASA, via Microsoft Planetary Computer); ECMWF IFS.
- Terrain, including the small test file `tests/fixtures/kufri_glo30.tif`:
  produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence
  and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and
  ESA; all rights reserved. The organisations in charge of the Copernicus
  programme by law or by delegation do not incur any liability for any use of the
  Copernicus WorldDEM-30.
- Reanalysis comparison: NASA POWER (MERRA-2).
- Fog camera: YOLOX models (Megvii, Apache 2.0) and ONNX Runtime Web (Microsoft, MIT).
  Details in [its README](frontend/fog-camera/README.md#credits).
- Elevation comparison: NASA SRTM through [OpenTopoData](https://www.opentopodata.org/).
