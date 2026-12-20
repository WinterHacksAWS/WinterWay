import { lazy, useMemo, useLayoutEffect, Suspense, useEffect, useState, type KeyboardEvent } from "react";
import type { Accessibility, AssessResponse, ContextResponse, ExposureTier, Leg } from "./contract/ww.v1.ts";
import { Banner } from "./Banner.tsx";
import { AlertList } from "./Alerts.tsx";
import { Risk } from "./Risk.tsx";
import { TIER, assessed, tripLevel } from "./exposure.ts";
import { applying, useAlerts } from "./useAlerts.ts";
import { About, Sources } from "./Reading.tsx";
import { Guard } from "./Guard.tsx";
import { between, day, duration, time, timeOn, km } from "./format.ts";
import { Records } from "./Records.tsx";
import { RoadNotices } from "./Notices.tsx";
import { Inspector, Stretch, StretchWeather } from "./Stretch.tsx";
import { AccessKey, Strips, TierKey, timeAt } from "./Strips.tsx";
import { Warnings } from "./Warnings.tsx";

import type { Plan } from "./useTrip.ts";
import type { Grid } from "./useGrid.ts";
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
export type Tab = "map" | "risk" | "time" | "wx" | "road";
// The map has its own tab on a phone only. On a wider screen it is always beside the tabs.
const TABS: [Tab, string][] = [
  ["risk", "Risk analysis"],
  ["map", "Map"],
  ["time", "Itinerary"],
  ["wx", "Weather"],
  ["road", "Road & alerts"],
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
  tab = "risk",
  setTab = () => {},
  onEdit = () => {},
  onStay,
  restore,
  grid,
  onPlan = () => {},
  planBack = null,
}: TripProps & {
  page: Page;
  inputs: Plan;
  rechecked?: boolean;
  tab?: Tab;
  setTab?: (t: Tab) => void;
  onEdit?: () => void;
  onStay?: (minutes: number) => void;
  restore?: { stay: number; act: () => void } | null;
  grid?: Grid;
  onPlan?: (change: Pick<Plan, "date" | "time" | "stay">) => void;
  planBack?: (() => void) | null;
}) {
  const [selection, bump] = useState(0);
  const [picked, pick] = useState<string>();
  const plan = useMemo(() => drive(context, trip), [context, trip]);
  const [sheet, savePdf] = useSheet(sheetName({ context, trip }));
  const [offset, seek] = useState(0);
  const narrow = useNarrow();
  const graded = assessed(trip);
  const tabs = TABS.filter(([t]) => (t !== "risk" || graded) && (narrow || t !== "map"));
  const alerts = useAlerts(page.name === "stretch" ? null : trip, inputs.route?.key ?? null);
  const shown: Tab = !narrow && tab === "map" ? (graded ? "risk" : "time") : tab === "risk" && !graded ? "time" : tab;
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
  const tiers = useMemo(
    () => Object.fromEntries(trip[mapLeg].traversals.map((t) => [t.segment_id, t.exposure_tier])) as Record<string, ExposureTier>,
    [trip, mapLeg],
  );
  // Where exposure was assessed the map opens on it; official access is one tap away, never mixed into it.
  const [colourBy, setColourBy] = useState<"exposure" | "access">("exposure");
  // Road access has colours of its own only when an official notice covers some of the road.
  const noticed = [...trip.outbound.traversals, ...trip.return.traversals].some((t) => t.accessibility !== "UNKNOWN");
  const showing = !graded ? "access" : noticed ? colourBy : "exposure";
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
  const urgent = (
    <>
      {!graded && <Banner trip={trip} context={context} />}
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
  const warning = <>{graded && <Banner trip={trip} context={context} />}{urgent}</>;
  if (page.name === "about") return <About />;
  if (page.name === "data")
    return (
      <>
        {warning}
        <Sources context={context} trip={trip} />
      </>
    );
  if (page.name === "notices") return <RoadNotices context={context} trip={trip} warning={urgent} alerts={alerts} route={inputs.route} />;
  if (linked)
    return (
      <>
        {urgent}
        <a className="backLink" href="#/plan">← Back to your trip</a>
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
    const offered = tabs.map(([t]) => t);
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
      <TripBar trip={trip} context={context} route={inputs.route} onEdit={onEdit} onSave={savePdf} />
      <div className="alerts">{urgent}</div>
      <div className="workbench">
        <div className="leftPlan">
          <div className="tabRail">
            <div className="tabList" role="tablist" aria-label="Your trip" onKeyDown={arrows}>
              {tabs.map(([t, name]) => (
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
            {graded && (
              <div {...panel("risk")}>
                <Risk
                  trip={trip}
                  context={context}
                  inputs={inputs}
                  selected={selected}
                  onSelect={select}
                  grid={grid}
                  alerts={alerts}
                  onAlerts={() => setTab("road")}
                  onPlan={onPlan}
                  planBack={planBack}
                  onStay={onStay}
                  restore={restore}
                />
              </div>
            )}
            <div {...panel("time")}>
              <Warnings result={trip} />
              <Timetable trip={trip} context={context} goTo={goTo} />
            </div>
            <div {...panel("wx")}>
              <TownWeather trip={trip} context={context} />
              <h2 className="panelTitle">
                {between(context.waypoints, out.start_chainage_m, out.end_chainage_m)}
              </h2>
              <p className="fine">The stretch picked on the map, going and coming back.</p>
              <StretchWeather context={context} trip={trip} ids={ids} selected={selected} />
            </div>
            <div {...panel("road")}>
              {trip.mode === "LIVE" && (
                <section className="roadAlerts" aria-labelledby="alerts-title">
                  <h2 id="alerts-title">Official alerts</h2>
                  <AlertList view={alerts} />
                </section>
              )}
              <Records trip={trip} context={context} />
              {noticed && (
                <Strips context={context} outbound={trip.outbound} back={trip.return} selected={selected} onSelect={select} />
              )}
              {context.route_summary && context.capabilities?.any_route && (
                <RoadFacts title="Your road" facts={context.route_summary.facts} limits={context.capabilities.any_route.limits} />
              )}
              <section className="beforeYouGo">
                <h2>Before you go</h2>
                <ul>
                  <li>Call the district helpline, <a href="tel:1077">1077</a>, to ask whether the road is open. There is no live feed of closures.</li>
                  <li>Save the trip as a PDF for places without signal.</li>
                  <li>Check again before you head back.</li>
                </ul>
              </section>
            </div>
          </div>
          <p className="railFoot">
            {freshness(trip, context)} <a href="#/data">Data &amp; sources</a>
          </p>
        </div>
        <section className="atlas" id="atlas" aria-label="Journey map">
          <div className="mapBar">
            <div className="segmented" role="group" aria-label="Direction the map colours show">
              {MAP_LEGS.map(([leg, label]) => (
                <button key={leg} type="button" aria-pressed={mapLeg === leg} onClick={() => setMapLeg(leg)}>
                  {label}
                </button>
              ))}
            </div>
            {graded && noticed && (
              <div className="segmented" role="group" aria-label="What the map colours show">
                {([["exposure", "Weather level"], ["access", "Road access"]] as const).map(([by, label]) => (
                  <button key={by} type="button" aria-pressed={showing === by} onClick={() => setColourBy(by)}>
                    {label}
                  </button>
                ))}
              </div>
            )}
            {showing === "exposure" ? (
              <TierKey label="Map colours for the weather level" missing={!trip.complete} />
            ) : (
              <AccessKey label="Map colours for official road access" />
            )}
          </div>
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

/** The trip at a glance, across the page: the towns, when you leave and are back, its level, and what you can do with it. */
function TripBar({ trip: t, context: c, route, onEdit, onSave }: TripProps & { route: Plan["route"]; onEdit: () => void; onSave: () => void }) {
  // The places as the traveller chose them; the road's own end can have a smaller place's name.
  const from = route?.origin.name ?? nameOf(c, t.normalized_inputs.origin_waypoint_id),
    to = route?.destination.name ?? nameOf(c, t.normalized_inputs.destination_waypoint_id);
  const start = t.outbound.departure_utc,
    end = t.home_arrival_utc;
  return (
    <div className="tripIntro">
      <div className="tripName">
        <h1>
          {from} <em>to</em> {to}
        </h1>
        <p className="metaTrip">
          <span className="period">{day(start)}</span> <span>{km(t.outbound.length_m)} km each way</span>{" "}
          <span>
            {duration(t.stay_minutes)} in {to}
          </span>
        </p>
      </div>
      <div className="bigTimes">
        <div>
          Leave <b>{time(start)}</b>
        </div>
        <div className="tripLength">{duration(Math.round((Date.parse(end) - Date.parse(start)) / 60_000))}</div>
        <div>
          Back{" "}
          <b>
            {time(end)}
            {day(end) !== day(start) && <small> {day(end)}</small>}
          </b>
        </div>
      </div>
      {assessed(t) && (
        <p className="tripLevel">
          Weather level <span className={`level t-${tripLevel(t)}`}>{TIER[tripLevel(t)]}</span>
          {c.route_summary?.facts.high_road && <small>High road: ask if it is open</small>}
        </p>
      )}
      <div className="tripTools">
        <SaveButton onSave={onSave} />
        {t.mode === "LIVE" && (
          <button type="button" id="editTrip" onClick={onEdit}>
            Edit trip
          </button>
        )}
      </div>
    </div>
  );
}

/** One line under every tab: how old the weather is. */
function freshness(t: AssessResponse, c: ContextResponse) {
  if (t.mode !== "LIVE") return "Past weather from the ERA5 reanalysis, not a forecast.";
  const ages = [...t.outbound.traversals, ...t.return.traversals].map((v) => v.freshness);
  return (
    <>
      Forecast updated {day(c.reference_time_utc)}, {time(c.reference_time_utc)}.
      {ages.includes("STALE") && <strong> It is out of date.</strong>}
      {!ages.includes("STALE") && ages.some((f) => f !== "FRESH") && <strong> Its age can't be confirmed.</strong>}
    </>
  );
}

/** The model's weather at every town, when you pass it each way. */
function TownWeather({ trip: t, context: c }: TripProps) {
  const start = t.outbound.departure_utc;
  const towns = c.waypoints.filter((w) => timeAt(t.outbound, w.chainage_m) && timeAt(t.return, w.chainage_m));
  const ordered = t.outbound.direction === "INCREASING_CHAINAGE" ? towns : [...towns].reverse();
  const cell = (leg: Leg, chainage: number) => {
    const at = leg.traversals.find((v) => v.start_chainage_m === chainage) ?? leg.traversals.find((v) => v.end_chainage_m === chainage);
    const read = (name: string) => {
      const value = t.traces.find((x) => x.trace_id === at?.trace_id)?.inputs.find((i) => i.name === name)?.value;
      return typeof value === "number" ? value : null;
    };
    const [air, snow, wet] = [read("temperature_2m"), read("snowfall"), read("precipitation")];
    return (
      <td>
        <small>{timeOn(timeAt(leg, chainage)!, start)}</small>
        <b>{typeof air === "number" ? `${Math.round(air) || 0} °C` : "–"}</b>
        <small>{snow ? `Snow ${snow.toFixed(1)} cm` : wet ? `Rain ${wet.toFixed(1)} mm` : typeof wet === "number" ? "Dry" : ""}</small>
      </td>
    );
  };
  return (
    <section className="townWeather">
      <h2>Weather when you pass each town</h2>
      <table>
        <thead>
          <tr>
            <th scope="col">Town</th>
            <th scope="col">Going</th>
            <th scope="col">Coming back</th>
          </tr>
        </thead>
        <tbody>
          {ordered.map((w) => (
            <tr key={w.waypoint_id}>
              <th scope="row">{w.name}</th>
              {cell(t.outbound, w.chainage_m)}
              {cell(t.return, w.chainage_m)}
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

function Timetable({ trip: t, context: c, goTo }: TripProps & { goTo: (utc: string) => void }) {
  const to = nameOf(c, t.normalized_inputs.destination_waypoint_id);
  const start = t.outbound.departure_utc;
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
      <h2>When you reach each town</h2>
      <p className="fine">Choose a time to see that moment on the map.</p>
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
      {beyond.length > 0 && (
        <p className="caution">
          <strong>Part of {beyond.join(" and of ")} is outside the weather forecast.</strong> The times above
          don't depend on it.
        </p>
      )}
      <p className="fine basis">
        Times assume a steady {t.pace_kmh} km/h without stops, with {duration(t.stay_minutes)} in {to}. All times are India time.
      </p>
    </section>
  );
}
