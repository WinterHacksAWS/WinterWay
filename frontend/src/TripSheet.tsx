// The trip on A4, to save as a PDF and read where there is no network: the times, the towns, the light,
// an outline map of the road and the official notices. The owner's design (WinterWay_Kufri_Theog.pdf),
// printed by the browser, so the text stays sharp and searchable. Everything on it comes from the plan.
// A trip on a road found between two places (E6) adds that road's facts. When no trip can be worked out for
// two chosen places, DraftSheet is the owner's other design (WinterWay_Kullu_Manali_Draft.pdf).
import { useEffect, useState } from "react";
import { flushSync } from "react-dom";
import type { Failure } from "./api.ts";
import type { AnyRouteCapability, ContextResponse, RouteOption } from "./contract/ww.v1.ts";
import type { TripProps } from "./Journey.tsx";
import { RoadFacts } from "./RouteSummary.tsx";
import type { Plan } from "./useTrip.ts";
import type { Drive } from "./drive.ts";
import { when } from "./Evidence.tsx";
import { ACCESS, between, day, duration, km, time } from "./format.ts";
import { palette } from "./lighting.ts";
import { directionOf, provenanceNote } from "./Records.tsx";
import { project } from "./RouteOutline.tsx";
import { timeAt } from "./Strips.tsx";
import { mainRoad } from "./RouteSummary.tsx";
import { NOT_CHECKED, assessed, exposureBasis, headline, jrmText } from "./exposure.ts";

const FULL = new Intl.DateTimeFormat("en-IN", {
  timeZone: "Asia/Kolkata",
  weekday: "short",
  day: "numeric",
  month: "short",
  year: "numeric",
});
const SAVED = new Intl.DateTimeFormat("en-IN", { timeZone: "Asia/Kolkata", day: "numeric", month: "short", year: "numeric" });
const nameOf = (c: ContextResponse, id: string) => c.waypoints.find((w) => w.waypoint_id === id)?.name ?? id;
const fileName = (...parts: string[]) => ["WinterWay", ...parts].join("_").replace(/\s+/g, "-");

/** The area's own sources, as it lists them: "OpenStreetMap, … (ODbL 1.0). Copernicus DEM GLO-30, … (Copernicus DEM licence)." */
const areaSources = (area: AnyRouteCapability) =>
  [...new Set(area.sources.map((s) => `${s.name.split(",")[0]} (${s.licence.split(",")[0]})`))].join(". ") + ".";

/** The download button: the same in the planner's rail and under a trip that couldn't be worked out. */
export function SaveButton({ onSave }: { onSave: () => void }) {
  return (
    <button type="button" className="text savePdf" onClick={onSave}>
      <svg viewBox="0 0 20 20" aria-hidden="true">
        <path d="M10 3v10M5.5 8.5 10 13l4.5-4.5M4 16.5h12" />
      </svg>
      Download PDF
    </button>
  );
}

/**
 * The sheet joins the page only once printing starts, from the button, the browser's menu or Ctrl+P,
 * so on screen nothing says the plan twice. `save` names the file after the trip and opens the print
 * window, where "Save as PDF" keeps it.
 */
export function useSheet(name: string) {
  const [on, set] = useState(false);
  useEffect(() => {
    const show = () => flushSync(() => set(true));
    const media = window.matchMedia?.("print");
    const change = (e: MediaQueryListEvent) => e.matches && show();
    window.addEventListener("beforeprint", show);
    media?.addEventListener("change", change);
    return () => {
      window.removeEventListener("beforeprint", show);
      media?.removeEventListener("change", change);
    };
  }, []);
  function save() {
    const title = document.title;
    document.title = name;
    window.addEventListener("afterprint", () => void (document.title = title), { once: true });
    flushSync(() => set(true));
    window.print();
  }
  return [on, save] as const;
}

/** "WinterWay_Kufri_Theog": the name the browser offers for the PDF. */
export const sheetName = ({ context: c, trip: t }: TripProps) =>
  fileName(nameOf(c, t.normalized_inputs.origin_waypoint_id), nameOf(c, t.normalized_inputs.destination_waypoint_id));

/** 4:00<small> am</small>, with +1 when it is the next day. */
function Clock({ utc, start }: { utc: string; start: string }) {
  const [hm, ampm] = time(utc).split("\u00a0");
  return (
    <strong>
      {hm}
      <small> {ampm}</small>
      {day(utc) !== day(start) && <sup>+1</sup>}
    </strong>
  );
}

type Point = [number, number];
/** Where each town is on the road: the end of the stretch that starts or finishes there. */
function townAt(c: ContextResponse, chainage: number): Point | undefined {
  const s = c.segments.find((s) => s.start_chainage_m === chainage);
  if (s) return s.geometry_coordinates_lon_lat[0];
  return c.segments.find((s) => s.end_chainage_m === chainage)?.geometry_coordinates_lon_lat.at(-1);
}

/** The road from the plan's own geometry, fitted to a box. No tiles, so it needs no network. */
function RoadOutline({
  context: c,
  ids,
  width,
  height,
  pad,
  labels,
}: {
  context: ContextResponse;
  ids: string[];
  width: number;
  height: number;
  pad: number;
  labels: boolean;
}) {
  const lines = c.segments.map((s) => ({ on: ids.includes(s.segment_id), points: s.geometry_coordinates_lon_lat.map(project) }));
  const all = lines.flatMap((l) => l.points);
  const xs = all.map((p) => p[0]),
    ys = all.map((p) => p[1]);
  const left = Math.min(...xs),
    top = Math.min(...ys),
    w = Math.max(...xs) - left,
    h = Math.max(...ys) - top;
  const scale = Math.min((width - 2 * pad) / w, (height - 2 * pad) / h);
  if (!Number.isFinite(scale) || scale <= 0) return null;
  const place = ([x, y]: Point): Point => [width / 2 + (x - left - w / 2) * scale, height / 2 + (y - top - h / 2) * scale];
  const d = (points: Point[]) => "M" + points.map((p) => place(p).map((n) => n.toFixed(1)).join(" ")).join("L");
  const span = c.segments.filter((s) => ids.includes(s.segment_id));
  const [first, last] = [span[0]!.start_chainage_m, span.at(-1)!.end_chainage_m];
  const towns = c.waypoints.flatMap((t) => {
    const at = townAt(c, t.chainage_m);
    return at ? [{ ...t, xy: place(project(at)), end: t.chainage_m === first || t.chainage_m === last }] : [];
  });
  // A name goes right of its town, or left of it where it would run past the edge (about 9 px a letter at this size).
  const beside = (x: number, name: string) =>
    x + 9 + name.length * 9 > width ? { x: x - 9, textAnchor: "end" as const } : { x: x + 9 };
  return (
    <svg viewBox={`0 0 ${width} ${height}`} aria-hidden="true" fill="none" strokeLinecap="round" strokeLinejoin="round">
      {lines.map((l, i) => !l.on && <path key={i} d={d(l.points)} className="off" />)}
      {lines.map((l, i) => l.on && <path key={i} d={d(l.points)} className="on" />)}
      {towns.map((t) => (
        <g key={t.waypoint_id} className={t.end ? "town end" : "town"}>
          <circle cx={t.xy[0]} cy={t.xy[1]} r={t.end ? 5 : 3.2} />
          {labels && (
            <text {...beside(t.xy[0], t.name)} y={t.xy[1] - 7}>
              {t.name}
            </text>
          )}
        </g>
      ))}
    </svg>
  );
}

export function TripSheet({ context: c, trip: t, plan }: TripProps & { plan?: Drive }) {
  const [stamp, setStamp] = useState(() => new Date().toISOString());
  useEffect(() => {
    const update = () => flushSync(() => setStamp(new Date().toISOString()));
    window.addEventListener("beforeprint", update);
    return () => window.removeEventListener("beforeprint", update);
  }, []);
  const from = nameOf(c, t.normalized_inputs.origin_waypoint_id),
    to = nameOf(c, t.normalized_inputs.destination_waypoint_id);
  const start = t.outbound.departure_utc,
    end = t.home_arrival_utc;
  const ids = t.outbound.traversals.map((v) => v.segment_id);
  const times = [
    ["Leave " + from, start],
    ["Reach " + to, t.destination_arrival_utc],
    ["Leave " + to, t.return_departure_utc],
    ["Back in " + from, end],
  ] as const;
  const nextDay = times.some(([, utc]) => day(utc) !== day(start));
  // Every town on the trip, in the order you reach it, measured from where you start.
  const towns = c.waypoints.filter((w) => timeAt(t.outbound, w.chainage_m) && timeAt(t.return, w.chainage_m));
  const ordered = t.outbound.direction === "INCREASING_CHAINAGE" ? towns : [...towns].reverse();
  const zero = ordered[0]?.chainage_m ?? 0;
  const freshness = [...t.outbound.traversals, ...t.return.traversals].map((v) => v.freshness);
  const past = t.mode !== "LIVE";
  const age = past ? "Historical example." : freshness.includes("STALE")
    ? "Forecast out of date."
    : freshness.some((f) => f !== "FRESH")
      ? "Forecast age unconfirmed."
      : "Forecast in date.";
  const saved = new Date(c.reference_time_utc);
  const blocking = t.official_records.filter((r) => t.blocking_record_ids.includes(r.record_id));
  // The same leading outcome as on screen, from the API's own results (PRD 13).
  const verdict = assessed(t) ? headline(t, c.waypoints, c.route_summary?.facts) : null;
  const basis = exposureBasis(t);
  // A road found between two places (E6): named by its longest mapped road, with its facts and sources.
  const area = c.capabilities?.any_route;
  const facts = c.route_summary?.facts;
  const road = facts ? (mainRoad(facts) ?? area?.area_name ?? "Road found") : "NH 5";
  const at = (ms: number) => new Date(plan!.start + ms).toISOString();
  const events =
    plan?.events.map((e) => {
      const stage = plan.at(e.at).stage;
      const where =
        stage === "Stop" ? `during your stop in ${to}` : stage === "Outward" ? `on the way to ${to}` : `on the way back to ${from}`;
      return `${e.label} at ${time(at(e.at))} ${where}`;
    }) ?? [];
  const credit = (
    <>
      Route ©{" "}
      <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>. Weather ©{" "}
      <a href="https://open-meteo.com/">Open-Meteo</a> (<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>).
      {facts && area && <> Road found with: {areaSources(area)}</>}
    </>
  );
  return (
    <div className="tripSheet">
      <section className="sheetPage">
        <div className="sheetBanner">
          <div className="sheetRoute">
            <RoadOutline context={c} ids={ids} width={320} height={150} pad={10} labels={false} />
            <span>Your route on the road</span>
          </div>
          <div className="sheetBrand">
            <svg viewBox="0 0 44 32" aria-hidden="true">
              <path fill="currentColor" d="M0 3h7l9 17 5-9 3.7 6.8L16 32zm15 0h7l9 17L40 3h4L31 32z" />
              <path fill="currentColor" d="m27 3 3 6.3L33.5 3Z" />
            </svg>
            WinterWay
          </div>
          <h2>
            {from} <em>to</em>
            <br />
            {to}
          </h2>
          <div className="sheetDate">
            <span>{road}</span> {FULL.format(new Date(start)).replace(/,(?= \d{4}$)/, "")}
          </div>
        </div>
        <div className="sheetBody">
          <div className="sheetSection">
            <h3>Round trip</h3>
            <div>All times in IST{nextDay && " / +1 means the next day"}</div>
          </div>
          <div className="sheetTimes">
            {times.map(([label, utc]) => (
              <div key={label}>
                <span>{label}</span>
                <Clock utc={utc} start={start} />
              </div>
            ))}
          </div>
          <div className="sheetStats">
            <span>{km(t.outbound.length_m)} km each way</span>
            <span>{t.stay_minutes ? `${duration(t.stay_minutes)} in ${to}` : `No stop in ${to}`}</span>
            <span>{duration(Math.round((Date.parse(end) - Date.parse(start)) / 60_000))} total</span>
          </div>
          <div className="sheetAccess">
            {verdict ? (
              <>
                <h3>{verdict.title}</h3>
                {verdict.note && <p>{verdict.note}</p>}
                <p>{verdict.detail} {NOT_CHECKED}</p>
                {t.jrm && (
                  <p>
                    <b>Leaving home later.</b> {jrmText(t.jrm)}
                  </p>
                )}
              </>
            ) : (
              <>
                <h3>Winter exposure not assessed</h3>
                <p>{t.exposure_notice}</p>
              </>
            )}
            <p>
              <b>{t.access_summary === "UNKNOWN" ? "No road notices on record" : `Road access ${ACCESS[t.access_summary].toLowerCase()}`}.</b> Check official road notices and local
              conditions before you leave and again before you return.
            </p>
            {blocking.map((r) => (
              <p key={r.record_id}>
                <b>An official notice blocks this trip{provenanceNote(r)}.</b> {r.text} ({r.authority}, {r.reference})
              </p>
            ))}
          </div>
          <div className="sheetSection">
            <h3>When you pass each town</h3>
            <div>Estimated at {t.pace_kmh} km/h</div>
          </div>
          <table aria-label="Town timetable">
            <thead>
              <tr>
                <th scope="col">Town</th>
                <th scope="col">km from {from}</th>
                <th scope="col">Going out</th>
                <th scope="col">Coming back</th>
              </tr>
            </thead>
            <tbody>
              {ordered.map((w) => (
                <tr key={w.waypoint_id}>
                  <th scope="row">
                    <i />
                    {w.name}
                  </th>
                  <td>{km(Math.abs(w.chainage_m - zero))}</td>
                  <td>{time(timeAt(t.outbound, w.chainage_m)!)}</td>
                  <td>{time(timeAt(t.return, w.chainage_m)!)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {plan && (
            <div className="sheetLight">
              <div className="sheetSection">
                <h3>Light along the way</h3>
                <div>{events.join(". ")}</div>
              </div>
              <svg className="sheetBand" viewBox="0 0 671 13" preserveAspectRatio="none" aria-hidden="true">
                {Array.from({ length: 96 }, (_, i) => (
                  <rect key={i} x={i * 7} width="6" height="13" fill={palette(plan.frame(((i + 0.5) / 96) * plan.length).solar).band} />
                ))}
                {plan.events.map((e) => {
                  const x = (e.at / plan.length) * 671;
                  return (
                    <g key={e.at}>
                      <path d={`M${x} -4v21`} stroke="white" strokeWidth="5" />
                      <path d={`M${x} -4v21`} stroke="#0a1625" strokeWidth="2" />
                    </g>
                  );
                })}
              </svg>
              <div className="sheetKey">
                <span>
                  {time(start)} &nbsp; {plan.frame(0).solar.phase}
                </span>
                <span>
                  {plan.frame(plan.length).solar.phase} &nbsp; {time(end)}
                </span>
              </div>
            </div>
          )}
          <p className="sheetNote">
            <b>{age}</b> {past ? "Past weather from the ERA5 reanalysis, not a forecast." : `Last saved ${SAVED.format(saved)}, ${time(c.reference_time_utc)}.`} The light is worked out
            from where the sun is. Hills and weather can change the light you see.
          </p>
          <div className="sheetCredit">
            <div>{credit}</div>
            <span>1 / 2</span>
          </div>
        </div>
      </section>
      <section className="sheetPage sheetMapPage">
        <div className="sheetBody">
          <div className="sheetSection">
            <h3>Route map</h3>
            <div>
              {from} to {to}, {km(t.outbound.length_m)} km
            </div>
          </div>
          <div className="sheetMap">
            {/* Shorter where the found road's facts follow, so that the sheet stays two pages. */}
            <RoadOutline context={c} ids={ids} width={698} height={facts ? 270 : 430} pad={34} labels />
          </div>
          <p className="sheetNote">
            An outline of the road from the plan's own map data, for when there is no network. Your trip is in
            gold, the rest of the road in grey. It is not a navigation map.
          </p>
          {basis && (
            <p className="sheetNote">
              <b>How the weather level works.</b> {basis}
            </p>
          )}
          {facts && area && <RoadFacts facts={facts} limits={area.limits} />}
          <div className="sheetSection">
            <h3>Official road notices</h3>
            <div>{t.access_summary === "UNKNOWN" ? "No road notices on record" : `Road access ${ACCESS[t.access_summary].toLowerCase()}`}</div>
          </div>
          {t.official_records.length ? (
            <ul className="sheetNotices">
              {t.official_records.map((r) => {
                const areas = c.segments
                  .filter((s) => r.segment_ids.includes(s.segment_id))
                  .map((s) => between(c.waypoints, s.start_chainage_m, s.end_chainage_m));
                return (
                  <li key={r.record_id}>
                    <b>
                      {ACCESS[r.kind]}: {[...new Set(areas)].join(", ")}
                      {provenanceNote(r)}
                    </b>
                    <p>{r.text}</p>
                    <small>
                      {t.blocking_record_ids.includes(r.record_id) ? "Blocks this trip. " : "Does not block this trip. "}
                      {r.authority}, {r.reference}. In force {when(r.start_utc)} to{" "}
                      {r.end_utc ? when(r.end_utc) : "no end given"}. {directionOf(r, c)}.
                    </small>
                  </li>
                );
              })}
            </ul>
          ) : (
            <p className="sheetNone">
              No official notices were supplied for this trip. That does not mean the road is open. Check with
              local authorities before you leave.
            </p>
          )}
          <div className="sheetCredit">
            <div>
              <p>
                <b>
                  Printed {day(stamp)}, {time(stamp)} India time.
                </b>{" "}
                This page does not update. Check official notices again before you leave.
              </p>
              <p>
                Plan {t.plan_id}, data {c.context_id}, road {c.route_version}, forecast {c.snapshot_id}, {c.provider}{" "}
                {c.model_id}
                {c.route_summary && `, area ${c.route_summary.area_version}`}.
              </p>
              <p>{credit}</p>
            </div>
            <span>2 / 2</span>
          </div>
        </div>
      </section>
    </div>
  );
}

type Draft = {
  plan: Plan & { route: NonNullable<Plan["route"]> };
  /** The road found between the two places, if one was. */
  option: RouteOption | null;
  area?: AnyRouteCapability;
  failure: Failure;
};

/**
 * Two places were chosen but no trip could be worked out (no road, or no forecast for it yet): the plan as chosen,
 * the road if one was found, and why there are no times. Nothing is guessed in their place.
 */
function DraftSheet({ plan, option, area, failure }: Draft) {
  const [stamp, setStamp] = useState(() => new Date().toISOString());
  useEffect(() => {
    const update = () => flushSync(() => setStamp(new Date().toISOString()));
    window.addEventListener("beforeprint", update);
    return () => window.removeEventListener("beforeprint", update);
  }, []);
  const { origin, destination } = plan.route;
  const leave = `${plan.date}T${plan.time}:00+05:30`;
  return (
    <div className="tripSheet">
      <section className="sheetPage draftPage">
        <div className="draftLogo">
          <div className="sheetBrand">
            <svg viewBox="0 0 44 32" aria-hidden="true">
              <path fill="currentColor" d="M0 3h7l9 17 5-9 3.7 6.8L16 32zm15 0h7l9 17L40 3h4L31 32z" />
              <path fill="currentColor" d="m27 3 3 6.3L33.5 3Z" />
            </svg>
            WinterWay
          </div>
        </div>
        <div className="draftBody">
          <div className="draftHead">{area ? `${area.area_name}  /  Trip draft` : "Trip draft"}</div>
          <h2>
            {origin.name} <em>to</em> {destination.name}
          </h2>
          <div className="draftDate">{FULL.format(new Date(leave)).replace(/,(?= \d{4}$)/, "")}</div>
          <dl className="draftRows">
            <div>
              <dt>From</dt>
              <dd>{origin.name}</dd>
            </div>
            <div>
              <dt>To</dt>
              <dd>{destination.name}</dd>
            </div>
            <div>
              <dt>Planned departure</dt>
              <dd>{time(leave)} IST</dd>
            </div>
            <div>
              <dt>Stay in {destination.name}</dt>
              <dd>{duration(plan.stay)}</dd>
            </div>
          </dl>
          {option && area && <RoadFacts facts={option} limits={area.limits} />}
          <h3>{option ? "Trip times unavailable" : "Route data unavailable"}</h3>
          <p>
            {option
              ? `Travel times and forecasts aren’t available for this road. ${failure.message}`
              : "Travel times, distance, terrain and forecasts aren’t available for this pair."}{" "}
            Check local conditions before both drives.
          </p>
          <div className="sheetCredit draftCredit">
            <div>
              <p>
                <b>
                  Printed {day(stamp)}, {time(stamp)} India time.
                </b>{" "}
                This page does not update.
              </p>
              {area && <p>Places and roads: {areaSources(area)}</p>}
            </div>
            <span>1 / 1</span>
          </div>
        </div>
      </section>
    </div>
  );
}

/** Download PDF under a trip between two places that couldn't be worked out. */
export function DraftDownload(props: Draft) {
  const { origin, destination } = props.plan.route;
  const [on, save] = useSheet(fileName(origin.name, destination.name, "Draft"));
  return (
    <>
      <div className="draftSave">
        <SaveButton onSave={save} />
        <p className="fine">Keep what you chose, to check again without a network.</p>
      </div>
      {on && <DraftSheet {...props} />}
    </>
  );
}
