// Holds the plan, asks the API about it, and keeps only the newest answer.
import { useCallback, useEffect, useRef, useState } from "react";
import { assess, Failure, getContext } from "./api.ts";
import type { AssessResponse, ContextResponse } from "./contract/ww.v1.ts";

export interface Plan { from: string; to: string; date: string; time: string; stay: number }

const SETTLE_MS = 200; // Dragging the stay slider sends one request, not fifty.
const HALF_HOUR = 30 * 60_000;

/** A starting point only: 9 am tomorrow, or the next half hour if the forecast ends before that. The server decides what is allowed. */
export function firstPlan(context: ContextResponse, now = Date.now()): Plan {
  const india = (at: number) => new Date(at + 330 * 60_000).toISOString(); // UTC+5:30 all year.
  let date = india(now + 86_400_000).slice(0, 10), time = "09:00";
  if (Date.parse(`${date}T09:00:00+05:30`) > Date.parse(context.data_end_utc)) {
    const next = india(Math.ceil((now + 1) / HALF_HOUR) * HALF_HOUR);
    date = next.slice(0, 10);
    time = next.slice(11, 16);
  }
  return {
    from: context.waypoints[0]!.waypoint_id, to: context.waypoints.at(-1)!.waypoint_id,
    date: context.local_dates.includes(date) ? date : context.local_dates.at(-1)!, time, stay: 120,
  };
}

const asFailure = (error: unknown) => (error instanceof Failure ? error : new Failure("Something went wrong. Try again later."));

export function useTrip(linked?: Plan, pause = false) {
  const [context, setContext] = useState<ContextResponse | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [result, setResult] = useState<AssessResponse | null>(null);
  const [failure, setFailure] = useState<Failure | null>(null);
  const [busy, setBusy] = useState(true);
  const [attempt, setAttempt] = useState(0);
  const reloaded = useRef(false);

  // A fragment may request a different trip. Check only choices offered by
  // this context. The server still decides time coverage and validity.
  const invalidLink = !!(linked && context && (
    !context.local_dates.includes(linked.date) ||
    ![linked.from, linked.to].every(id => context.waypoints.some(w => w.waypoint_id === id))
  ));
  const replacement = context && linked && !invalidLink && (!plan || linked.from !== plan.from ||
    linked.to !== plan.to || linked.date !== plan.date || linked.time !== plan.time ||
    linked.stay !== plan.stay) ? linked : null;

  const load = useCallback(() => { setFailure(null); setBusy(true); setAttempt((n) => n + 1); }, []);

  useEffect(() => {
    const cancel = new AbortController();
    getContext(cancel.signal).then(
      (loaded) => {
        if (cancel.signal.aborted) return;
        setContext(loaded);
        setPlan((old) => {
          if (!old) return firstPlan(loaded);
          if (loaded.local_dates.includes(old.date)) return old;
          const { date, time } = firstPlan(loaded); // The chosen day is no longer offered.
          return { ...old, date, time };
        });
      },
      (error: unknown) => {
        if (cancel.signal.aborted) return;
        setContext(null); setResult(null); setFailure(asFailure(error)); setBusy(false);
      },
    );
    return () => cancel.abort();
  }, [attempt]);

  useEffect(() => {
    if (!context || !plan) return;
    if (pause || invalidLink) { setResult(null); setBusy(false); return; }
    if (replacement) {
      setResult(null); setFailure(null); setBusy(true); setPlan(replacement); return;
    }
    if (!plan.time) { setResult(null); setFailure(null); setBusy(false); return; }
    const cancel = new AbortController(); // A newer plan cancels this one, so a late answer is never shown.
    setBusy(true);
    const timer = setTimeout(() => {
      assess({
        schema_version: "ww.v1", context_id: context.context_id, mode: "LIVE",
        origin_waypoint_id: plan.from, destination_waypoint_id: plan.to,
        travel_date_local: plan.date, departure_time_local: plan.time, timezone: "Asia/Kolkata",
        stay_minutes: plan.stay, vehicle_class: "UNSPECIFIED", selected_delay_min: 0,
      }, cancel.signal).then(
        (answer) => {
          if (cancel.signal.aborted) return;
          reloaded.current = false;
          setResult(answer); setFailure(null); setBusy(false);
        },
        (error: unknown) => {
          if (cancel.signal.aborted) return;
          const why = asFailure(error);
          if (why.code === "CONTEXT_CHANGED" && !reloaded.current) {
            reloaded.current = true; // New data since this page loaded: fetch it and ask again, once.
            load();
            return;
          }
          reloaded.current = false;
          setResult(null); setFailure(why); setBusy(false); // Never leave old times beside a refused plan.
        },
      );
    }, SETTLE_MS);
    return () => { clearTimeout(timer); cancel.abort(); };
  }, [context, plan, load, replacement, invalidLink, pause]);

  return { context, plan, setPlan, result, failure, busy: busy || !!replacement, load, invalidLink };
}
