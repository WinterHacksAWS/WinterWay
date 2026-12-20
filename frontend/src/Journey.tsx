import { lazy, useMemo, useLayoutEffect, Suspense, useEffect, useState, type KeyboardEvent } from "react";
import type { Accessibility, AssessResponse, ContextResponse, ExposureTier } from "./contract/ww.v1.ts";
import { Banner } from "./Banner.tsx";
import { Changes } from "./Changes.tsx";
import { assessed } from "./exposure.ts";
import { About, DataSummary, Sources } from "./Reading.tsx";
import { Guard } from "./Guard.tsx";
import { ACCESS, between, day, duration, time, timeOn, km } from "./format.ts";
import { Records } from "./Records.tsx";
import { RoadNotices } from "./Notices.tsx";
import { Inspector, Stretch, StretchWeather } from "./Stretch.tsx";
import { AccessKey, Strips, TierKey, timeAt } from "./Strips.tsx";
import { Warnings } from "./Warnings.tsx";

import type { Plan } from "./useTrip.ts";
import { stretchLink, type Page } from "./navigation.ts";
import { RouteOutline } from "./RouteOutline.tsx";
import { RoadFacts } from "./RouteSummary.tsx";
import { Daylight } from "./Daylight.tsx";
import { drive } from "./drive.ts";
import { SaveButton, TripSheet, sheetName, useSheet } from "./TripSheet.tsx";
const RoadMap = lazy(() => import("./RoadMap.tsx"));
const MAP_LEGS = [
  ["outbound", "Going"],
  ["return", "Coming back"],
] as const;
export type Tab = "map" | "time" | "wx" | "road";
// The map has its own tab on a phone only. On a wider screen it is always beside the tabs.
const TABS: [Tab, string][] = [
  ["map", "Map"],
  ["time", "Itinerary"],
  ["wx", "Weather"],
  ["road", "Road access"],
];
const PHONE = "(max-width:800px)";
function useNarrow() {
  const [narrow, set] = useState(() => window.matchMedia?.(PHONE).matches ?? false);
  useEffect(() => {
    const m = window.matchMedia?.(PHONE);
    const change = () => set(!!m?.matches);
    m?.addEventListener("change", change);
    return () => m?.removeEventListener("change", change);
  }, []);
  return narrow;
}
export type TripProps = { context: ContextResponse; trip: AssessResponse };
export function Journey({
  context,
  trip,
  page,
  inputs,
  rechecked = false,
  tab = "time",
  setTab = () => {},
  onEdit = () => {},
  onStay,
  restore,
}: TripProps & {
  page: Page;
  inputs: Plan;
  rechecked?: boolean;
  tab?: Tab;
  setTab?: (t: Tab) => void;
  onEdit?: () => void;
  onStay?: (minutes: number) => void;
  restore?: { stay: number; act: () => void } | null;
}) {
  const [selection, bump] = useState(0);
  const [picked, pick] = useState<string>();
  const plan = useMemo(() => drive(context, trip), [context, trip]);
  const [sheet, savePdf] = useSheet(sheetName({ context, trip }));
  const [offset, seek] = useState(0);
  const narrow = useNarrow();
  const shown: Tab = !narrow && tab === "map" ? "time" : tab;
  // The road on the map has one line, so it shows the official access of the direction picked (PRD 5.3).
  const [mapLeg, setMapLeg] = useState<"outbound" | "return">("outbound");
  const access = useMemo(
    () =>
      Object.fromEntries(trip[mapLeg].traversals.map((t) => [t.segment_id, t.accessibility])) as Record<
        string,
        Accessibility
      >,
    [trip, mapLeg],
  );
  const graded = assessed(trip);
  const tiers = useMemo(
    () => Object.fromEntries(trip[mapLeg].traversals.map((t) => [t.segment_id, t.exposure_tier])) as Record<string, ExposureTier>,
    [trip, mapLeg],
  );
  // Where exposure was assessed the map opens on it; official access is one tap away, never mixed into it.
  const [colourBy, setColourBy] = useState<"exposure" | "access">("exposure");
  const showing = graded ? colourBy : "access";
  const frame = plan?.frame(offset);
  const dark = frame && frame.solar.altitude < -3;
  useLayoutEffect(() => {
    if (!frame) return;
    document.documentElement.dataset.light = dark ? "dark" : "day";
    return () => {
      delete document.documentElement.dataset.light;
    };
  }, [dark]);
  const ids = useMemo(() => trip.outbound.traversals.map((t) => t.segment_id), [trip]);
  const linked = page.name === "stretch" ? page.id : null;
  useEffect(() => {
    if (linked && ids.includes(linked) && linked !== picked) select(linked);
  }, [linked]);
  if (linked && !ids.includes(linked))
    return (
      <section className="problem" role="alert">
        <h2>This stretch isn’t on your trip</h2>
        <a href="#/plan">Choose your trip</a>
      </section>
    );
  const selected = linked ?? picked ?? trip.critical_segment?.segment_id ?? ids[0]!;
  function scrub(ms: number) {
    seek(ms);
    pick(plan?.at(ms).id);
  }
  function select(id: string) {
    bump((x) => x + 1);
    pick(id);
    if (!plan) return;
    const leg = offset >= plan.leave ? trip.return : trip.outbound;
    const t = leg.traversals.find((v) => v.segment_id === id);
    if (t) seek(Date.parse(t.passage_utc) - plan.start);
  }
  /** From the itinerary: the drive is moved to that time, and on a phone the map is shown. */
  function goTo(utc: string) {
    if (!plan) return;
    bump((x) => x + 1);
    scrub(Math.max(0, Math.min(Date.parse(utc) - plan.start, plan.length)));
    if (narrow) setTab("map");
  }
  const fallback = (
    <RouteOutline frame={frame} context={context} ids={ids} selected={selected} onSelect={select} />
  );
  const warning = (
    <>
      <Banner trip={trip} context={context} />
      {trip.status === "NOT_ADVISABLE_OFFICIAL" && (
        <section className="block" role="alert">
          <h2>An official notice blocks this trip</h2>
          {trip.official_records
            .filter((r) => trip.blocking_record_ids.includes(r.record_id))
            .map((r) => (
              <p key={r.record_id}>
                {r.provenance === "SIMULATED" && "Simulated notice. "}
                {r.text}{" "}
                <cite>
                  {r.authority}, {r.reference}
                </cite>
              </p>
            ))}
        </section>
      )}
      {rechecked && ( // Below the notice, which has to stay on a phone's first screen (E2).
        <p role="status" className="updated">
          WinterWay's data changed while this page was open, so your trip was checked again. Check the day
          and departure time.
        </p>
      )}
    </>
  );
  if (page.name === "about") return <About />;
  if (page.name === "data")
    return (
      <>
        {warning}
        <Sources context={context} trip={trip} />
      </>
    );
  if (page.name === "notices") return <RoadNotices context={context} trip={trip} warning={warning} />;
  if (linked)
    return (
      <>
        <a className="backToTrip" href="#/plan">
          ← Back to your trip
        </a>
        {warning}
        <Stretch
          inputs={inputs}
          context={context}
          trip={trip}
          ids={ids}
          selected={selected}
          onSelect={(id) => (location.hash = stretchLink(id, inputs))}
        />
        <a href="#/notices">Official notices</a>
      </>
    );
  const out = trip.outbound.traversals[ids.indexOf(selected)]!;
  function arrows(e: KeyboardEvent<HTMLDivElement>) {
    const offered = TABS.filter(([t]) => narrow || t !== "map").map(([t]) => t);
    const at = offered.indexOf(shown);
    const next =
      e.key === "ArrowRight" ? offered[(at + 1) % offered.length] :
      e.key === "ArrowLeft" ? offered[(at + offered.length - 1) % offered.length] :
      e.key === "Home" ? offered[0] : e.key === "End" ? offered.at(-1) : undefined;
    if (!next) return;
    e.preventDefault();
    setTab(next);
    document.getElementById(`tab-${next}`)?.focus();
  }
  const panel = (t: Tab) => ({
    role: "tabpanel",
    id: `panel-${t}`,
    "aria-labelledby": `tab-${t}`,
    className: shown === t ? "panel on" : "panel",
  });
  return (
    <>
    <div className="plannerView" data-page={shown}>
      <div className="alerts">{warning}</div>
      <div className="workbench">
        <div className="leftPlan">
          <TripIntro trip={trip} context={context} onEdit={onEdit} />
          <div className="tabRail">
            <div className="tabList" role="tablist" aria-label="Your trip" onKeyDown={arrows}>
              {TABS.map(([t, name]) => (
                <button
                  key={t}
                  type="button"
                  role="tab"
                  id={`tab-${t}`}
                  className={t === "map" ? "mapTab" : undefined}
                  aria-selected={shown === t}
                  aria-controls={t === "map" ? "atlas" : `panel-${t}`}
                  tabIndex={shown === t ? 0 : -1}
                  onClick={() => setTab(t)}
                >
                  {name}
                </button>
              ))}
            </div>
          </div>
          <div className="panelHost">
            <div {...panel("time")}>
              <Warnings result={trip} />
              <Timetable trip={trip} context={context} goTo={goTo} />
              <Changes trip={trip} context={context} onStay={onStay} restore={restore} />
            </div>
            <div {...panel("wx")}>
              <h2 className="panelTitle">
                {between(context.waypoints, out.start_chainage_m, out.end_chainage_m)}
              </h2>
              <p className="fine">The model's weather when you pass, going and coming back.</p>
              <StretchWeather context={context} trip={trip} ids={ids} selected={selected} />
            </div>
            <div {...panel("road")}>
              {context.route_summary && context.capabilities?.any_route && (
                <RoadFacts facts={context.route_summary.facts} limits={context.capabilities.any_route.limits} />
              )}
              {graded && (
                <Strips
                  context={context}
                  outbound={trip.outbound}
                  back={trip.return}
                  selected={selected}
                  onSelect={select}
                  show="exposure"
                />
              )}
              <Strips
                context={context}
                outbound={trip.outbound}
                back={trip.return}
                selected={selected}
                onSelect={select}
              />
              <Records trip={trip} context={context} />
              <DataSummary context={context} trip={trip} />
            </div>
          </div>
          <RailFoot trip={trip} onAccess={() => setTab("road")} onSave={savePdf} />
        </div>
        <section className="atlas" id="atlas" aria-label="Journey map">
          <div className="viewport">
            <Guard instead={fallback}>
              <Suspense fallback={<p className="loading">Loading the map…</p>}>
                <RoadMap
                  frame={frame}
                  context={context}
                  ids={ids}
                  selected={selected}
                  onSelect={select}
                  access={access}
                  tiers={tiers}
                  colourBy={showing}
                />
              </Suspense>
            </Guard>
            <div className="mapLeg" role="group" aria-label="Direction the map colours show">
              <span>Map colours</span>
              <div className="segmented">
                {MAP_LEGS.map(([leg, label]) => (
                  <button key={leg} type="button" aria-pressed={mapLeg === leg} onClick={() => setMapLeg(leg)}>
                    {label}
                  </button>
                ))}
              </div>
              {graded && (
                <div className="segmented colourBy" role="group" aria-label="What the map colours show">
                  {([["exposure", "Winter exposure"], ["access", "Road access"]] as const).map(([by, label]) => (
                    <button key={by} type="button" aria-pressed={showing === by} onClick={() => setColourBy(by)}>
                      {label}
                    </button>
                  ))}
                </div>
              )}
              {showing === "exposure" ? (
                <TierKey label="Map colours for winter exposure" />
              ) : (
                <AccessKey label="Map colours for official road access" />
              )}
            </div>
          </div>
        </section>
        <div className="dock">
          {plan && <Daylight key={selection} plan={plan} offset={offset} seek={scrub} />}
          <Inspector inputs={inputs} context={context} trip={trip} selected={selected} onSelect={select} ids={ids} />
        </div>
      </div>
    </div>
    {sheet && <TripSheet context={context} trip={trip} plan={plan} />}
    </>
  );
}

const nameOf = (c: ContextResponse, id: string) => c.waypoints.find((w) => w.waypoint_id === id)?.name ?? id;

/** The trip at a glance: the day, the towns, when you leave and when you are back. */
function TripIntro({ trip: t, context: c, onEdit }: TripProps & { onEdit: () => void }) {
  const from = nameOf(c, t.normalized_inputs.origin_waypoint_id),
    to = nameOf(c, t.normalized_inputs.destination_waypoint_id);
  const start = t.outbound.departure_utc,
    end = t.home_arrival_utc;
  const total = Math.round((Date.parse(end) - Date.parse(start)) / 60_000);
  return (
    <div className="tripIntro">
      <div className="headingRow">
        <span className="period">{day(start)}</span>
        <button type="button" id="editTrip" onClick={onEdit}>
          Edit trip
        </button>
      </div>
      <h1>
        {from} <em>to</em> {to}
      </h1>
      <div className="bigTimes">
        <div>
          Leave <b>{time(start)}</b>
        </div>
        <div className="tripLength">{duration(total)}</div>
        <div>
          Back{" "}
          <b>
            {time(end)}
            {day(end) !== day(start) && <small> {day(end)}</small>}
          </b>
        </div>
      </div>
      <p className="metaTrip">
        <span>{km(t.outbound.length_m)} km each way</span>
        <span>
          {duration(t.stay_minutes)} in {to}
        </span>
      </p>
    </div>
  );
}

function RailFoot({ trip: t, onAccess, onSave }: { trip: AssessResponse; onAccess: () => void; onSave: () => void }) {
  const freshness = [...t.outbound.traversals, ...t.return.traversals].map((v) => v.freshness);
  const age = freshness.includes("STALE")
    ? "Forecast out of date"
    : freshness.some((f) => f !== "FRESH")
      ? "Forecast age unconfirmed"
      : "Forecast in date";
  return (
    <div className="railFoot">
      <button type="button" id="limits" onClick={onAccess}>
        <span>
          <b>Road access {ACCESS[t.access_summary].toLowerCase()}</b>
          <small>{age}</small>
        </span>
        <svg viewBox="0 0 20 20" aria-hidden="true">
          <path d="M7 4l6 6-6 6" />
        </svg>
      </button>
      <div className="railTools">
        <a href="#/data">Data &amp; sources</a>
        <SaveButton onSave={onSave} />
      </div>
    </div>
  );
}

function Timetable({ trip: t, context: c, goTo }: TripProps & { goTo: (utc: string) => void }) {
  const from = nameOf(c, t.normalized_inputs.origin_waypoint_id),
    to = nameOf(c, t.normalized_inputs.destination_waypoint_id);
  const start = t.outbound.departure_utc;
  const dates = [
    ["Leave " + from, start],
    ["Reach " + to, t.destination_arrival_utc],
    ["Leave " + to, t.return_departure_utc],
    ["Back in " + from, t.home_arrival_utc],
  ] as const;
  const freshness = [...t.outbound.traversals, ...t.return.traversals].map((v) => v.freshness);
  const age = freshness.includes("STALE")
    ? "It is out of date. Its weather values are not current."
    : freshness.some((f) => f !== "FRESH")
      ? "Its age can't be confirmed."
      : "";
  // The backend marks the stretches passed outside the forecast; this only says which way they are.
  const beyond = (["OUTBOUND", "RETURN"] as const)
    .filter((leg) =>
      t.missing.some((m) => m.leg === leg && m.reasons.some((r) => r.startsWith("OUTSIDE_DATA_COVERAGE"))),
    )
    .map((leg) => (leg === "OUTBOUND" ? "the way there" : "the way back"));
  // Each town on the trip, in the order you reach it, at the times the API gives for its stretch ends.
  const towns = c.waypoints.filter((w) => timeAt(t.outbound, w.chainage_m) && timeAt(t.return, w.chainage_m));
  const ordered = t.outbound.direction === "INCREASING_CHAINAGE" ? towns : [...towns].reverse();
  const origin = c.waypoints[0]!.name;
  return (
    <section className="schedule">
      {/* The panel above already shows both, so on screen the towns start at once. */}
      <h2 className="sr">
        {from} to {to} and back
      </h2>
      <p className="fine sr">
        {day(start)} in India time <span>{km(t.outbound.length_m)} km each way</span>
      </p>
      <table className="itinerary">
        <caption className="sr">Times at each town. Choose a time to see that moment on the map.</caption>
        <thead>
          <tr>
            <th scope="col">Town</th>
            <th scope="col">
              <abbr title={`Kilometres from ${origin}`}>km</abbr>
            </th>
            <th scope="col">Out</th>
            <th scope="col">Back</th>
          </tr>
        </thead>
        <tbody>
          {ordered.map((w) => {
            const [going, coming] = [timeAt(t.outbound, w.chainage_m)!, timeAt(t.return, w.chainage_m)!];
            return (
              <tr key={w.waypoint_id}>
                <th scope="row">{w.name}</th>
                <td>{km(w.chainage_m)}</td>
                <td>
                  <button type="button" className="text" onClick={() => goTo(going)}>
                    {timeOn(going, start)}
                  </button>
                </td>
                <td>
                  <button type="button" className="text" onClick={() => goTo(coming)}>
                    {timeOn(coming, start)}
                  </button>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <dl className="times">
        {dates.map(([label, utc]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>
              {time(utc)}
              {day(utc) !== day(start) && <small> {day(utc)}</small>}
            </dd>
          </div>
        ))}
      </dl>
      {beyond.length > 0 && (
        <p className="caution">
          <strong>Part of {beyond.join(" and of ")} is outside the weather forecast.</strong> The times above
          don't depend on it.
        </p>
      )}
      <p>
        <strong>Official road access: {ACCESS[t.access_summary].toLowerCase()}.</strong>
        {t.access_summary === "UNKNOWN" && " WinterWay has no official confirmation that this road is open."}
      </p>
      <p className="fine">
        {t.status === "INSUFFICIENT_DATA" && "There isn't enough information to assess this trip. "}
        Check official notices and the actual road conditions before you leave.
      </p>
      <p className="fine">
        Weather forecast fetched {day(c.reference_time_utc)}, {time(c.reference_time_utc)}.{" "}
        {age && <strong>{age} The times above don't depend on it.</strong>}
      </p>
      <p className="fine basis">
        Estimated at a steady {t.pace_kmh} km/h without stops, with {duration(t.stay_minutes)} in {to}. All
        times are India time. Town times are where the road passes each town, {km(0)} km being {origin}.
      </p>
    </section>
  );
}
