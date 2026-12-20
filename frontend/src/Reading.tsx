import { useEffect, useState } from "react";
import type { AssessResponse, ContextResponse } from "./contract/ww.v1.ts";
import { isWithheld } from "./disclosure.ts";
import { Rows, when, words, measurement } from "./Evidence.tsx";
import { dateLabel, day, duration, time } from "./format.ts";
import { demCredit, demUrl, demSources } from "./relief.ts";

export function About() {
  return (
    <article className="article">
      <h2>About WinterWay</h2>
      <p>
        Plan a round trip between towns on the Shimla–Narkanda road. Check both passes of the same
        stretch. The weather can change while you’re away.
      </p>
      <h3>How long will it take?</h3>
      <p>
        The planner uses the mapped road, a fixed driving pace and the time you plan to stay. Allow
        extra time for traffic and delays.
      </p>
      <h3>Can I drive this road?</h3>
      <p>
        Check official restrictions first. Missing notices don’t mean the road is open. WinterWay
        grades winter exposure only with rules its owner has approved, and shows the rule and the
        forecast values behind every grade. It doesn’t detect ice, measure snow on the road or give a
        safety verdict.
      </p>
      <h3>What does the light show?</h3>
      <p>
        The moving dot follows estimated passage times. It isn’t GPS tracking. Map colours
        illustrate the sun’s position along your trip. Clouds and nearby ridges can change when you
        see the sun.
      </p>
      <a href="#/data">Data &amp; sources</a>
    </article>
  );
}

/** What the last forecast update did. It can't tell whether the schedule is on, so it never says so. */
function updateStatus({
  status,
  last_successful_ingestion_utc: at,
  last_attempt_utc: tried,
}: ContextResponse["live_pipeline_health"]): string {
  const last = at ? ` Last successful update: ${day(at)}, ${time(at)}.` : "";
  switch (status) {
    case "OK":
      return at
        ? `The last completed forecast update succeeded: ${day(at)}, ${time(at)}.`
        : "The last completed forecast update succeeded.";
    case "DEGRADED":
      return `${tried ? `The update at ${day(tried)}, ${time(tried)} failed` : "The last forecast update failed"}. This is the earlier forecast.${last}`;
    case "STALE":
      return `The forecast has not been updated in time.${last}`;
    case "UNAVAILABLE":
      return "The forecast update status is not available.";
  }
}

/** The short account of the data beside a trip. The full one is on the Data & sources page. */
export function DataSummary({ context: c, trip }: { context: ContextResponse; trip: AssessResponse }) {
  const gaps = c.gap_flags.filter((flag) => flag.startsWith("GAP:")).length;
  return (
    <section className="about" aria-labelledby="about-title">
      <h2 id="about-title">About this data</h2>
      <ul>
        <li>
          Weather forecast by{" "}
          {c.provider === "open-meteo" ? <a href="https://open-meteo.com/">Open-Meteo.com</a> : c.provider} (CC BY
          4.0), model {c.model_id}. It covers departures until {day(c.data_end_utc)}, {time(c.data_end_utc)}.
        </li>
        <li>{updateStatus(c.live_pipeline_health)}</li>
        {gaps > 0 && (
          <li>
            The forecast is missing {gaps} hourly {gaps === 1 ? "value" : "values"}.
          </li>
        )}
        {trip.source_limitations
          .filter((text) => text.trim() !== trip.exposure_notice?.trim())
          .map((text) => (
            <li key={text}>{text}</li>
          ))}
      </ul>
      <a className="dataLink" href="#/data">
        Data &amp; sources
      </a>
    </section>
  );
}
const na = "Not available";
function Forecast({ c }: { c: ContextResponse }) {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 60000);
    return () => clearInterval(timer);
  }, []);
  const minutes = Math.floor((now - Date.parse(c.reference_time_utc)) / 60000);
  const h = c.live_pipeline_health;
  return (
    <>
      <h3>Forecast window</h3>
      <p>
        {when(c.data_start_utc)} to {when(c.data_end_utc)}. All times are in India time. Your
        departure must be inside this window. Weather may be unavailable later in your trip.
      </p>
      <Rows
        items={[
          ["Fetched", when(c.reference_time_utc)],
          [
            "Time since fetch by your clock",
            minutes >= 0 ? duration(minutes) || "Under a minute" : na,
          ],
          ["Provider", c.provider === "open-meteo" ? "Open-Meteo" : c.provider],
          ["Model", c.model_id],
          ["Dates offered", c.local_dates.map(dateLabel).join(", ") || na],
          ["Reported gaps", c.gap_flags.join(", ") || "None reported"],
        ]}
      />
      <h3>Forecast updates</h3>
      <p>{updateStatus(h)}</p>
      <details>
        <summary>Update details</summary>
        <Rows
          items={[
            ["Last attempt", when(h.last_attempt_utc)],
            ["Outcome", h.last_attempt_status ? words(h.last_attempt_status) : na],
            ["Last successful update", when(h.last_successful_ingestion_utc)],
            ["Source issued", when(h.source_issue_utc)],
            ["Coverage starts", when(h.coverage_start_utc)],
            ["Coverage ends", when(h.coverage_end_utc)],
            ["Model", h.model_id ?? na],
            ["Forecast", h.snapshot_id ?? na],
            ["Status recorded", when(h.updated_at)],
            ["Reference", h.correlation_id ?? na],
          ]}
        />
      </details>
      <details>
        <summary>Weather points ({c.weather_points.length})</summary>
        {c.weather_points.map((p) => (
          <section key={p.weather_point_id}>
            <h3>{p.weather_point_id}</h3>
            <Rows
              items={[
                ["Forecast", p.available ? "Available" : na],
                ["Requested longitude, latitude", p.requested_lon_lat.join(", ")],
                ["Returned longitude, latitude", p.returned_lon_lat?.join(", ") ?? na],
                ["Grid height", measurement(p.returned_elevation_m, "m")],
              ]}
            />
          </section>
        ))}
      </details>
      <details>
        <summary>Versions and references</summary>
        <Rows
          items={[
            ["Data set", c.context_id],
            ["Contract", c.schema_version],
            ["Engine", c.engine_version],
            ["Road", c.route_version],
            ...(c.route_summary ? [["Area", c.route_summary.area_version] as [string, string]] : []),
            ["Terrain", c.terrain_version],
            ["Mapping", c.mapping_version],
            ["Rules", c.ruleset_version],
            ["Notices", c.evidence_version],
            ["Forecast", c.snapshot_id],
          ]}
        />
      </details>
    </>
  );
}
/** E6 (AR-20, AT-22): the prepared area's version, sources, dates and licences. */
function AreaSources({ area }: { area: NonNullable<ContextResponse["capabilities"]["any_route"]> }) {
  return (
    <>
      <h3>Roads between any two places</h3>
      <p>
        Roads, places and heights for {area.area_name} were prepared from the sources below. Area version{" "}
        <code>{area.area_version}</code>.
      </p>
      <ul>
        {area.sources.map((s) => (
          <li key={s.name}>
            <a href={s.url}>{s.name}</a>, {s.licence}
            {s.retrieved && `, retrieved ${s.retrieved}`}
          </li>
        ))}
      </ul>
    </>
  );
}

export function Sources({
  context,
  trip,
}: {
  context?: ContextResponse | null;
  trip?: AssessResponse;
}) {
  const limits =
    trip?.source_limitations.filter((s) => s.trim() !== trip.exposure_notice?.trim()) ?? [];
  return (
    <article className="article">
      <h2>Data &amp; sources</h2>
      {context ? (
        <Forecast c={context} />
      ) : (
        <p>Forecast details are unavailable. Return to the planner to try again.</p>
      )}
      {trip && (
        <>
          <h3>Limits for this trip</h3>
          {limits.map((s, i) => (
            <p key={i}>{s}</p>
          ))}
          {isWithheld(trip, "adjustment") && <Rows items={[["Suggested adjustment", na]]} />}
        </>
      )}
      <h3>Map and weather</h3>
      <p>
        The road and derived route data are ©{" "}
        <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a> under the
        Open Database License 1.0. Background by <a href="https://openfreemap.org/">OpenFreeMap</a>{" "}
        and © <a href="https://openmaptiles.org/">OpenMapTiles</a>. Mapped building heights can be
        estimates.
      </p>
      <p>
        Display relief uses <a href={demUrl}>{demCredit}</a> at 1× elevation. The{" "}
        <a href={demSources}>terrain sources and licences</a> cover a surface of limited resolution.
        It can miss bridges, cuttings and tunnels. The map uses a separate surface from the road
        shade calculation.
      </p>
      <p>
        Forecast by <a href="https://open-meteo.com/">Open-Meteo</a> under{" "}
        <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>, using NOAA GFS.
      </p>
      {/* Shown with the area feature only: today's page stays as it is until the owner opens its gate. */}
      {context?.capabilities?.any_route && (
        <>
          <p>
            The map's picture tiles come from OpenFreeMap and AWS Open Data. Like any online map, those services can
            see roughly which part of the map is on your screen, so while you pick a place on the map they can tell
            roughly where you are looking. The places you choose are not sent to them.
          </p>
          <AreaSources area={context.capabilities.any_route} />
        </>
      )}
      <details>
        <summary>Licences and acknowledgements</summary>
        <h3>Terrain and light</h3>
        <p>
          Terrain and test sample produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and ©
          Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union
          and ESA, all rights reserved. The organisations in charge of the Copernicus programme by
          law or by delegation do not incur any liability for any use of the Copernicus WorldDEM-30.
        </p>
        <p>
          Sunlight illustration based on{" "}
          <a href="https://gml.noaa.gov/grad/solcalc/calcdetails.html">NOAA solar equations</a> and
          the{" "}
          <a href="https://aa.usno.navy.mil/faq/RST_defs">
            US Naval Observatory horizon convention
          </a>
          , checked against Astronomy Engine for Python 2.1.19.
        </p>
        <h3>Research and comparisons</h3>
        <p>
          Replay and research data contain modified Copernicus Climate Change Service information
          (ERA5 and ERA5-Land). Other sources include IMD gridded rainfall (Pai et al. 2014), NASA
          MODIS MOD10A1, MYD10A1 and MOD11A1 via Microsoft Planetary Computer, ECMWF IFS, NASA POWER
          (MERRA-2) and NASA SRTM via <a href="https://www.opentopodata.org/">OpenTopoData</a>.
        </p>
        <p>
          Fog camera research credits include YOLOX (Megvii, Apache 2.0) and ONNX Runtime Web
          (Microsoft, MIT).
        </p>
        <h3>Earlier prototype only</h3>
        <p>
          The original prototype used <a href="https://www.geonames.org/">GeoNames</a> (CC BY 4.0),
          the <a href="https://project-osrm.org/">OSRM demo service</a> and{" "}
          <a href="https://s2maps.eu/">Sentinel-2 cloudless by EOX</a> with modified Copernicus
          Sentinel data from 2016 and 2017 (
          <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>,{" "}
          <a href="https://maps.eox.at/">EOX service terms</a>). Those services are inactive here.
          Historical images do not show current snow.
        </p>
      </details>
    </article>
  );
}
