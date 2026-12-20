# Trips on other roads: speed and size (AP-20)

Measured on 20 December 2026, branch `ww/any-route`, uncommitted. **Measured on this Windows computer, not on AWS Lambda.**

The plan asks for a run in the AWS Python 3.13 container with 1,024 MB. That did not happen (see "Not measured"). This computer is faster than Lambda, so these numbers are a lower bound. AP-22 measures again on AWS.

## How

```powershell
.venv\Scripts\python -m scripts.measure_api --area
```

The script:

- copies today's stored data and the built Himachal area (`data/areas`, version `himachal-r1-40d3447468bb`) into a temporary folder;
- adds an **invented** area forecast from `tests/area_testing.py` to that folder only, because the times do not depend on the forecast's values. No number from that forecast is reported, and the folder is deleted afterwards;
- calls the API as the website does, without HTTP: find the road, then its context, then the trip result;
- blocks the network, so any attempt to reach a provider fails the run. Provider calls: 0.

Raw numbers are in [area-local-measurements-windows.json](area-local-measurements-windows.json). The run log is in `build/any-route/measure-area.log`, which is not committed.

**Computer:** Windows 11, Python 3.13.5, 12 logical processors.

**Trips tried, length one way:**

| Trip | Length |
|---|---|
| Shimla to Narkanda | 58.3 km |
| Mandi to Manali | 107.2 km |
| Shimla to Rampur | 124.4 km |
| Kasauli to Narkanda | 132.3 km |
| Mandi to Parwanoo (Parwanoo from the area's place list) | 149.6 km |
| Solan to Rampur | refused, `TRIP_LENGTH_UNSUPPORTED` (over 150 km, AD-4) |

Mandi to Parwanoo, 149.6 km, is the longest allowed trip, so it is the one measured below. It is the 150 km road of the targets.

## Measured against the limits (PRD E6 section 11)

| Target, on AWS | Limit | Measured here | Fits? |
|---|---|---|---|
| Find a road, server in use | 3 s | Middle value 168 ms, slowest 192 ms (20 runs, Mandi to Parwanoo). Over all five allowed trips: 81 ms, slowest 213 ms | Yes, with a wide margin |
| Find a road, first request after a quiet hour | 12 s (the function stops at 15 s) | Middle value 3.91 s, slowest 3.94 s, in a new process (5 runs). This counts Python's start, the imports, and loading and indexing the 22 MB area. An earlier run, on the 132 km trip, had a slowest of 5.62 s | Yes here. **The tightest target:** Lambda at 1,024 MB has about 0.6 of a processor, so this could take 7 to 12 s there. AP-22 must measure it |
| A trip result for a 150 km road | 3 s | 149.6 km. Context: 351 ms warm (slowest 408 ms), 352 ms first. Trip result: 424 ms warm (slowest 435 ms), 414 ms first | Yes |
| Size of that result, compressed | 100 KB | Trip result 35.7 KB with gzip (425 KB plain). Context 31.6 KB, road search 26.7 KB | Yes |
| Road searches accepted | 1 a second, short bursts of 3 | Not a speed. Set in `infra/template.yaml`: `AnyRouteRateLimit` 1 a second, burst 3, on `POST /v1/routes`, `POST /v1/context` and their preflights. At 0, rate and burst are both 0, which switches off only this feature | Yes, configured. Proof: `tests/test_infra_template.py::test_the_new_routes_and_their_preflights_have_their_own_limit` and the offline SAM transform |
| At most 10 functions at once (account) | 10 | No function reserves any (`test_no_function_reserves_concurrency`). The area forecast runs one function every 3 hours, for at most 15 minutes, and is off by default | Configured |
| Memory (`CoreApiFn`) | 1,024 MB | Peak 326 MB in a new process doing one whole 149.6 km trip. 472 MB in the measuring process after about 30 trips, with the most recent area contexts kept, as a busy function would | Yes |
| Bundle, unpacked | 250 MB | `build/lambda` (`python -m scripts.build_lambda`): 22.3 MB, almost all of it the area (22 MB). The installed `jsonschema` adds a few MB. `.aws-sam/build/CoreApiFn` is still the build from 19 December (2.6 MB, no area) until a new local `sam build` | Yes |

### Found while measuring

The template from AP-15 gave the new routes 2 a second with bursts of 2. PRD section 11 says 1 a second with bursts of 3. Fixed in the template (run log, decision 45). The template test now checks 1, 3, and that 0 sets both to 0.

## Not measured, and why

| What | Why | What a person does |
|---|---|---|
| The run inside the AWS Python 3.13 container (Linux, 1,024 MB) | Docker Desktop is installed but not running. The Lambda image `public.ecr.aws/lambda/python:3.13` has never been downloaded on this computer: the 20 December deployment evidence lists "Docker import check" as not done. Downloading it is outside the downloads the owner allowed (AD-10). The only WSL system is Docker's own (`docker-desktop`), which has no Python | Start Docker Desktop. If the owner allows the image download, run the command below. Then add the Linux numbers here |
| Any number on AWS | No deployment is allowed in this run | AP-22, after the owner's yes for each step |

Container command for the person. It writes `docs/evidence/area-local-measurements-linux.json`. `--cpus 0.6` roughly matches Lambda's share of a processor at 1,024 MB.

```powershell
docker run --rm --memory 1024m --cpus 0.6 -v "${PWD}:/src" -w /src --entrypoint bash public.ecr.aws/lambda/python:3.13 -c "pip install -q -e '.[dev]' && python -m scripts.measure_api --area"
```

## Three attempts at the container run

1. `docker info` failed: the Docker engine is not running.
2. Looked for a Linux Python under WSL: only `docker-desktop`, stopped, with no Python.
3. Measured the same requests in a new process on this computer, as a stand-in, labelled as such everywhere.

I did not start Docker Desktop. The image it would need is not on this computer, and fetching it is a download the owner has not allowed.
