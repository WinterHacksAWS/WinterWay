import { lazy, useMemo, useLayoutEffect, Suspense, useEffect, useState } from "react";
import { flushSync } from "react-dom";
import type { AssessResponse, ContextResponse } from "./contract/ww.v1.ts";
import { exposureDisclosure } from "./disclosure.ts";
import { About, Sources } from "./Reading.tsx";
import { Guard } from "./Guard.tsx";
import { ACCESS, day, duration, time, km } from "./format.ts";
import { Records } from "./Records.tsx";
import { Stretch } from "./Stretch.tsx";

import type { Plan } from "./useTrip.ts";
import { stretchLink, type Page } from "./navigation.ts";
import { RouteOutline } from "./RouteOutline.tsx";
import { Daylight } from "./Daylight.tsx";
import { drive } from "./drive.ts";
const RoadMap = lazy(() => import("./RoadMap.tsx"));
export type TripProps = { context: ContextResponse; trip: AssessResponse };
export function Journey({ context, trip, page, inputs }: TripProps & { page: Page; inputs: Plan }) {
  const [selection, bump] = useState(0);
  const [picked, pick] = useState<string>();
  const plan = useMemo(() => drive(context, trip), [context, trip]);
  const [offset, seek] = useState(0);
  const frame = plan?.frame(offset);
  const dark = frame && frame.solar.altitude < -3;
  useLayoutEffect(() => {
    if (!frame) return;
    document.documentElement.dataset.light = dark ? "dark" : "day";
    return () => {
      delete document.documentElement.dataset.light;
    };
  }, [dark]);
  const disclosure = exposureDisclosure(trip);
  if (!disclosure) throw Error("Unsupported assessment");
  const ids = useMemo(() => trip.outbound.traversals.map((t) => t.segment_id), [trip]);
  const linked = page.name === "stretch" ? page.id : null;
  useEffect(() => {
    if (linked && ids.includes(linked) && linked !== picked) select(linked);
  }, [linked]);
  if (linked && !ids.includes(linked))
    return (
      <section className="problem" role="alert">
        <h2>This stretch isn’t on your trip</h2>
        <a href="#/">Choose your trip</a>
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
  const fallback = (
    <RouteOutline frame={frame} context={context} ids={ids} selected={selected} onSelect={select} />
  );
  const warning = (
    <>
      <div className="notice">
        <h2>Winter exposure not assessed</h2>
        <p>{trip.exposure_notice}</p>
      </div>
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
  if (page.name === "notices")
    return (
      <>
        {warning}
        <Records context={context} trip={trip} standalone />
      </>
    );
  if (linked)
    return (
      <>
        {warning}
        <Stretch
          inputs={inputs}
          context={context}
          trip={trip}
          ids={ids}
          selected={selected}
          onSelect={(id) => (location.hash = stretchLink(id, inputs))}
          detail
        />
        <a href="#/notices">Official notices</a>
      </>
    );
  return (
    <>
      <section className="journey">
        {warning}
        <Timetable trip={trip} context={context} />
        <Records trip={trip} context={context} />
        <PrintInfo trip={trip} context={context} />
      </section>
      <section className="atlas" aria-label="Journey map and passages">
        <div className="viewport">
          <Guard instead={fallback}>
            <Suspense fallback={<p className="loading">Loading the map…</p>}>
              <RoadMap
                frame={frame}
                context={context}
                ids={ids}
                selected={selected}
                onSelect={select}
              />
            </Suspense>
          </Guard>
        </div>
        {plan && <Daylight key={selection} plan={plan} offset={offset} seek={scrub} />}
        <Stretch
          inputs={inputs}
          context={context}
          trip={trip}
          selected={selected}
          onSelect={select}
          ids={ids}
        />
      </section>
    </>
  );
}

function Timetable({ trip: t, context: c }: TripProps) {
  const name = (id: string) => c.waypoints.find((w) => w.waypoint_id === id)?.name ?? id;
  const from = name(t.normalized_inputs.origin_waypoint_id),
    to = name(t.normalized_inputs.destination_waypoint_id);
  const start = t.outbound.departure_utc;
  const dates = [
    ["Leave " + from, start],
    ["Reach " + to, t.destination_arrival_utc],
    ["Leave " + to, t.return_departure_utc],
    ["Back in " + from, t.home_arrival_utc],
  ] as const;
  const freshness = [...t.outbound.traversals, ...t.return.traversals].map((v) => v.freshness);
  const age = freshness.includes("STALE")
    ? "It is out of date."
    : freshness.some((f) => f !== "FRESH")
      ? "Its age can't be confirmed."
      : "";
  return (
    <section className="schedule">
      <h2>
        {from} to {to} and back
      </h2>
      <p className="fine">
        {day(start)} in India time <span>{km(t.outbound.length_m)} km each way</span>
      </p>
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
      <p>
        <strong>Official road access: {ACCESS[t.access_summary].toLowerCase()}.</strong>
      </p>
      <p className="fine">
        {t.status === "INSUFFICIENT_DATA" && "There isn't enough information to assess this trip. "}
        Check official notices and road conditions before leaving.
      </p>
      <p className="fine">
        Weather forecast fetched {day(c.reference_time_utc)}, {time(c.reference_time_utc)}.{" "}
        {age && <strong>{age} The times above don't depend on it.</strong>}
      </p>
      <p className="fine">
        Estimated at {t.pace_kmh} km/h with {duration(t.stay_minutes) || "0 min"} in {to}.
      </p>
      <button className="text" onClick={() => window.print()}>
        Print this plan
      </button>
    </section>
  );
}
function PrintInfo({ context: c, trip }: TripProps) {
  const [stamp, setStamp] = useState(new Date().toISOString());
  useEffect(() => {
    const update = () => flushSync(() => setStamp(new Date().toISOString()));
    window.addEventListener("beforeprint", update);
    return () => window.removeEventListener("beforeprint", update);
  }, []);
  return (
    <footer className="printOnly">
      <p>
        Printed {day(stamp)}, {time(stamp)} India time.
      </p>
      <p>
        Plan {trip.plan_id}, data {c.context_id}, road {c.route_version}, forecast {c.snapshot_id}
      </p>
      <p>
        {c.provider} {c.model_id}. Road © OpenStreetMap contributors. Weather by Open-Meteo, CC BY
        4.0.
      </p>
    </footer>
  );
}
