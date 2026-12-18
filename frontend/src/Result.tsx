import { lazy, Suspense, useEffect, useMemo, useState } from "react";
import { flushSync } from "react-dom";
import type { Accessibility, AssessResponse, ContextResponse, Leg, Traversal } from "./contract/ww.v1.ts";
import { exposureDisclosure } from "./disclosure.ts";
import { ACCESS, between, day, duration, EVIDENCE, km, time } from "./format.ts";
import { Guard } from "./Guard.tsx";
import { Notices } from "./Notices.tsx";
import { Why } from "./Why.tsx";

const RoadMap = lazy(() => import("./RoadMap.tsx"));
const MILDEST_FIRST: Accessibility[] = ["OPEN", "UNKNOWN", "RESTRICTED", "CLOSED"];

/** Always inside a Guard: if the notice is missing this throws, and no result is shown (owner condition, E2). */
export function Result({ context, result }: { context: ContextResponse; result: AssessResponse }) {
  const notice = exposureDisclosure(result);
  if (notice === null) throw new Error("this page cannot show an assessed trip yet");

  const { outbound, return: back } = result;
  const [picked, setPicked] = useState<string | null>(null);
  const ids = outbound.traversals.map((t) => t.segment_id);
  const selected = picked && ids.includes(picked) ? picked : (result.critical_segment?.segment_id ?? ids[0]!);

  // The map has one line for both directions, so it shows the more restrictive one.
  const access = useMemo(() => {
    const shown: Record<string, Accessibility> = {};
    for (const t of [...result.outbound.traversals, ...result.return.traversals]) {
      const known = shown[t.segment_id];
      if (!known || MILDEST_FIRST.indexOf(t.accessibility) > MILDEST_FIRST.indexOf(known)) shown[t.segment_id] = t.accessibility;
    }
    return shown;
  }, [result]);

  const name = (id: string) => context.waypoints.find((w) => w.waypoint_id === id)?.name ?? id;
  const start = name(result.normalized_inputs.origin_waypoint_id), end = name(result.normalized_inputs.destination_waypoint_id);
  const blocking = result.official_records.filter((r) => result.blocking_record_ids.includes(r.record_id));
  const ages = [...outbound.traversals, ...back.traversals].map((t) => t.freshness);
  const age = ages.includes("STALE") ? "It is out of date." : ages.some((a) => a !== "FRESH") ? "Its age can't be confirmed." : "";
  const gaps = context.gap_flags.filter((flag) => flag.startsWith("GAP:")).length;
  const moments: [string, string][] = [
    [`Leave ${start}`, outbound.departure_utc], [`Reach ${end}`, result.destination_arrival_utc],
    [`Leave ${end}`, result.return_departure_utc], [`Back in ${start}`, result.home_arrival_utc],
  ];

  return (
    <>
      <section className="notice" aria-labelledby="notice-title">
        <h2 id="notice-title">Winter exposure not assessed</h2>
        <p>{notice}</p>
      </section>

      {result.status === "NOT_ADVISABLE_OFFICIAL" && (
        <section className="blocked" role="alert">
          <h2>An official notice blocks this trip</h2>
          {blocking.map((r) => <p key={r.record_id}>{r.text} <cite>{r.authority}, {r.reference}</cite></p>)}
        </section>
      )}

      <section aria-labelledby="times-title">
        <h2 id="times-title">{start} to {end} and back, {day(outbound.departure_utc)}</h2>
        <dl className="times">
          {moments.map(([label, at]) => (
            <div key={label}>
              <dt>{label}</dt>
              <dd>{time(at)}{day(at) !== day(outbound.departure_utc) && <small> {day(at)}</small>}</dd>
            </div>
          ))}
        </dl>
        <p className="fine">
          Estimates at a steady {result.pace_kmh} km/h without stops, {km(outbound.length_m)} km each way,
          with {duration(result.stay_minutes)} in {end}. All times are India time.
        </p>
        <p className="access">
          <strong>Official road access: {ACCESS[result.access_summary].toLowerCase()}.</strong>
          {result.access_summary === "UNKNOWN" && " WinterWay has no official confirmation that this road is open."}
          {" "}Check official notices and the actual road conditions before you leave.
        </p>
        <p className="fine source">
          Weather forecast fetched {day(context.reference_time_utc)}, {time(context.reference_time_utc)}.
          {age && <strong> {age} The times above don't depend on it.</strong>}
        </p>
        <button type="button" className="print" onClick={() => window.print()}>Print this plan</button>
        <PrintedOn />
      </section>

      <Notices context={context} result={result} />

      <div className="road">
        <Strips context={context} outbound={outbound} back={back} selected={selected} onSelect={setPicked} />
        <div className="place">
          <Guard instead={<p className="map-missing">The map couldn't load. The times still work.</p>}>
            <Suspense fallback={<p className="map-missing">Loading the map…</p>}>
              <RoadMap context={context} access={access} selected={selected} onSelect={setPicked} />
            </Suspense>
          </Guard>
          <Stretch context={context} result={result} id={selected} ids={ids} onSelect={setPicked} />
        </div>
      </div>

      <section className="about" aria-labelledby="about-title">
        <h2 id="about-title">About this data</h2>
        <ul>
          <li>
            Weather forecast by {context.provider === "open-meteo" ? <a href="https://open-meteo.com/">Open-Meteo.com</a> : context.provider} (CC BY 4.0),
            model {context.model_id}. It covers departures until {day(context.data_end_utc)}, {time(context.data_end_utc)}.
          </li>
          {context.live_pipeline_health.status !== "OK" && <li>Automatic forecast updates are not running.</li>}
          {gaps > 0 && <li>The forecast is missing {gaps} hourly {gaps === 1 ? "value" : "values"}.</li>}
          {result.source_limitations.filter((text) => text !== notice).map((text) => <li key={text}>{text}</li>)}
        </ul>
        <p className="fine ids printed">Plan {result.plan_id}, data {context.context_id}, road {context.route_version}, forecast {context.snapshot_id}</p>
      </section>
    </>
  );
}

/** A printed plan goes out of date, so it says when it was made. Works for the browser's own print command too. */
function PrintedOn() {
  const [now, setNow] = useState(() => new Date().toISOString());
  useEffect(() => {
    const stamp = () => flushSync(() => setNow(new Date().toISOString()));
    window.addEventListener("beforeprint", stamp);
    return () => window.removeEventListener("beforeprint", stamp);
  }, []);
  return <p className="printed"><strong>Printed {day(now)}, {time(now)} India time.</strong> This page does not update. Check official notices again before you leave.</p>;
}

/** When a leg is at a town, read from the API's own stretch boundaries. */
function timeAt(leg: Leg, chainage: number): string | null {
  for (const t of leg.traversals) {
    const [entry, exit] = t.direction === "INCREASING_CHAINAGE" ? [t.start_chainage_m, t.end_chainage_m] : [t.end_chainage_m, t.start_chainage_m];
    if (entry === chainage) return t.entry_utc;
    if (exit === chainage) return t.exit_utc;
  }
  return null;
}

interface StripsProps { context: ContextResponse; outbound: Leg; back: Leg; selected: string; onSelect: (id: string) => void }

/** Both directions against the same road, so one height is one place, going and coming back. */
function Strips({ context, outbound, back, selected, onSelect }: StripsProps) {
  const reversed = outbound.direction === "DECREASING_CHAINAGE"; // The start of the trip is always at the top.
  const low = Math.min(...outbound.traversals.map((t) => t.start_chainage_m));
  const at = (chainage: number) => {
    const share = (chainage - low) / outbound.length_m;
    return `${(reversed ? 1 - share : share) * 100}%`;
  };
  // The strips are for mouse and touch. The stretch panel gives the same facts to everyone.
  const strip = (leg: Leg, label: string) => (
    <div className="strip" aria-hidden="true">
      {leg.traversals.map((t) => (
        <button key={t.segment_id} type="button" tabIndex={-1} className={t.accessibility} data-selected={t.segment_id === selected || undefined}
          title={`${label}, estimated passage ${time(t.passage_utc)}. Official access: ${ACCESS[t.accessibility].toLowerCase()}`}
          style={{ top: at(reversed ? t.end_chainage_m : t.start_chainage_m), height: `${(t.length_m / outbound.length_m) * 100}%` }}
          onClick={() => onSelect(t.segment_id)} />
      ))}
    </div>
  );
  return (
    <section aria-labelledby="strips-title">
      <h2 id="strips-title">When you pass each town</h2>
      <div className="strip-head" aria-hidden="true"><span>Going</span><span>Coming back</span></div>
      <div className="strip-body">
        {strip(outbound, "Going")}
        {strip(back, "Coming back")}
        <ul>
          {context.waypoints.map((w) => {
            const going = timeAt(outbound, w.chainage_m), coming = timeAt(back, w.chainage_m);
            return going && coming && (
              <li key={w.waypoint_id} style={{ top: at(w.chainage_m) }}>
                <span><span className="sr">Going </span>{time(going)}</span>
                <b>{w.name}</b>
                <span className="coming"><span className="sr">Coming back </span>{time(coming)}</span>
              </li>
            );
          })}
        </ul>
      </div>
      <ul className="key" aria-label="Official road access colours">
        {(["UNKNOWN", "OPEN", "RESTRICTED", "CLOSED"] as const).map((a) => <li key={a}><i className={a} />{ACCESS[a]}</li>)}
      </ul>
      <p className="fine">Colours show official road access only, not snow or ice.</p>
    </section>
  );
}

interface StretchProps { context: ContextResponse; result: AssessResponse; id: string; ids: string[]; onSelect: (id: string) => void }

function Stretch({ context, result, id, ids, onSelect }: StretchProps) {
  const index = ids.indexOf(id);
  const going = result.outbound.traversals[index]!, coming = result.return.traversals.find((t) => t.segment_id === id)!;
  const city = context.segments.find((s) => s.segment_id === id)?.section === "CITY_APPROACH";
  const passage = (label: string, t: Traversal) => (
    <div>
      <dt>{label}</dt>
      <dd>Estimated passage {time(t.passage_utc)}<br />Official access: {ACCESS[t.accessibility].toLowerCase()} ({EVIDENCE[t.evidence_quality]})</dd>
    </div>
  );
  return (
    <section className="stretch" aria-labelledby="stretch-title">
      <div aria-live="polite">
        <h2 id="stretch-title">{between(context.waypoints, going.start_chainage_m, going.end_chainage_m)}</h2>
        <p className="fine">
          Stretch {index + 1} of {ids.length}, {city ? "city road" : "NH-5"}, {km(going.start_chainage_m)} to {km(going.end_chainage_m)} km
          from {context.waypoints[0]!.name}
        </p>
        <dl>
          {passage("Going", going)}
          {passage("Coming back", coming)}
          <div><dt>Winter exposure</dt><dd>Not assessed</dd></div>
        </dl>
      </div>
      <Why context={context} result={result} going={going} coming={coming} />
      <div className="step">
        <button type="button" disabled={index === 0} onClick={() => onSelect(ids[index - 1]!)}>Previous stretch</button>
        <button type="button" disabled={index === ids.length - 1} onClick={() => onSelect(ids[index + 1]!)}>Next stretch</button>
      </div>
    </section>
  );
}
