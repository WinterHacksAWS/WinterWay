// The January 2026 storm on Shimla–Narkanda, through the same API and the same page as a live trip (R14). It shows what
// High looks like on a day without a storm. It is always labelled, and never mixed with a live trip.
import { useEffect, useState } from "react";
import { assess, getContext, matrix } from "./api.ts";
import type { AssessResponse, ContextResponse, MatrixCell } from "./contract/ww.v1.ts";
import { dateLabel } from "./format.ts";
import { Guard } from "./Guard.tsx";
import { Journey, type Tab } from "./Journey.tsx";
import type { Grid } from "./useGrid.ts";
import { endsOf, type Plan } from "./useTrip.ts";

const MODE = "HISTORICAL_REPLAY" as const;

export function Storm({ tab, setTab }: { tab: Tab; setTab: (t: Tab) => void }) {
  const [context, setContext] = useState<ContextResponse | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [first, keepFirst] = useState<Plan | null>(null);
  const [trip, setTrip] = useState<AssessResponse | null>(null);
  const [grid, setGrid] = useState<Grid>({ days: null, failed: false });
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const cancel = new AbortController();
    const stop = () => { if (!cancel.signal.aborted) setFailed(true); };
    getContext(cancel.signal, MODE).then((c) => {
      if (cancel.signal.aborted) return;
      const [from, to] = endsOf(c);
      // The middle day of the stored three is the storm itself.
      const start = { from, to, date: c.local_dates[1] ?? c.local_dates[0]!, time: "08:00", stay: 120 };
      setContext(c); setPlan(start); keepFirst(start);
      Promise.all(c.local_dates.map(async (date) => ({
        date,
        cells: (await matrix({
          schema_version: "ww.v1", context_id: c.context_id, mode: MODE, date_local: date, origin_waypoint_id: from,
          destination_waypoint_id: to, vehicle_class: "UNSPECIFIED",
        }, cancel.signal)).cells as MatrixCell[],
      }))).then(
        (days) => { if (!cancel.signal.aborted) setGrid({ days, failed: false }); },
        () => { if (!cancel.signal.aborted) setGrid({ days: null, failed: true }); },
      );
    }, stop);
    return () => cancel.abort();
  }, []);

  useEffect(() => {
    if (!context || !plan) return;
    const cancel = new AbortController();
    assess({
      schema_version: "ww.v1", context_id: context.context_id, mode: MODE, origin_waypoint_id: plan.from,
      destination_waypoint_id: plan.to, travel_date_local: plan.date, departure_time_local: plan.time,
      timezone: "Asia/Kolkata", stay_minutes: plan.stay, vehicle_class: "UNSPECIFIED", selected_delay_min: 0,
    }, cancel.signal).then(
      (answer) => { if (!cancel.signal.aborted) setTrip(answer); },
      () => { if (!cancel.signal.aborted) setFailed(true); },
    );
    return () => cancel.abort();
  }, [context, plan]);

  if (failed)
    return (
      <section className="problem" role="alert">
        <h2>The storm example isn't available</h2>
        <p>Your live trips are not affected.</p>
        <a href="#/plan">Plan a live trip</a>
      </section>
    );
  if (!context || !plan || !trip) return <p className="loading" role="status">Loading the storm example…</p>;
  const moved = first && [first.date, first.time, first.stay].join() !== [plan.date, plan.time, plan.stay].join();
  return (
    <>
      <div className="historical" role="note">
        <strong>Historical example</strong>
        <span>
          The weather of {dateLabel(context.local_dates[0]!)} to {dateLabel(context.local_dates.at(-1)!)} 2026 on this road, from the
          ERA5 reanalysis. Not a forecast, and not a record of the road.
        </span>
        <a href="#/plan">Plan a live trip</a>
      </div>
      <Guard resetOn={trip} instead={<p className="problem">The storm example can't be shown.</p>}>
        <Journey
          key={trip.plan_id}
          inputs={plan}
          page={{ name: "home" }}
          context={context}
          trip={trip}
          tab={tab}
          setTab={setTab}
          grid={grid}
          onStay={(stay) => setPlan({ ...plan, stay })}
          onPlan={(change) => setPlan({ ...plan, date: change.date, time: change.time, stay: change.stay })}
          planBack={moved ? () => setPlan(first) : null}
        />
      </Guard>
    </>
  );
}
