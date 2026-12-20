// Holds the plan, asks the API about it, and keeps only the newest answer.
import { useCallback, useEffect, useRef, useState } from "react";
import { assess, Failure, findRoutes, getAreaContext, getContext } from "./api.ts";
import type { AssessResponse, ContextResponse, RoutesResponse } from "./contract/ww.v1.ts";
import type { Spot } from "./places.ts";

/**
 * E6. A trip on another road: the two chosen places, and the road found between them. key is null until the road
 * is found; choice keeps a or b when the road is found again (a new area version, or the trip turned round).
 */
export interface RoutePick { origin: Spot; destination: Spot; choice: "a" | "b" | null; key: string | null }

/** from and to are stored towns. With route, the trip is on the road found between two places instead. */
export interface Plan { from: string; to: string; date: string; time: string; stay: number; route?: RoutePick }

const spotsOf = (r: RoutePick) => [r.origin.lon, r.origin.lat, r.destination.lon, r.destination.lat].join();

/** The two ends of a context's road, in the order it runs. */
export function endsOf(context: ContextResponse): [string, string] {
  const sorted = [...context.waypoints].sort((a, b) => a.chainage_m - b.chainage_m);
  return [sorted[0]!.waypoint_id, sorted.at(-1)!.waypoint_id];
}

const SETTLE_MS = 200; // Dragging the stay slider sends one request, not fifty.
const HALF_HOUR = 30 * 60_000;

const india = (at: number) => new Date(at + 330 * 60_000).toISOString(); // UTC+5:30 all year.

const MINUTE = 60_000;

/**
 * The departures on one day in India that the stored forecast covers and that haven't passed (PRD 6.3), or null if none.
 * `partial` means that isn't the whole day, or an hour in it is missing. A guide only: the server decides what is allowed.
 */
export function dayWindow(context: ContextResponse, date: string, now = Date.now()) {
  const start = Date.parse(`${date}T00:00:00+05:30`), end = start + 24 * 60 * MINUTE - MINUTE;
  const from = Math.max(start, Date.parse(context.data_start_utc), Math.ceil(now / MINUTE) * MINUTE);
  const to = Math.min(end, Date.parse(context.data_end_utc));
  if (from > to) return null;
  const gaps = context.gap_flags.some((flag) => flag.startsWith("GAP:") && india(Date.parse(flag.split(":").slice(2).join(":"))).slice(0, 10) === date);
  return { from, to, gaps, partial: gaps || from > start || to < end };
}

/** The days still worth offering: one with no departure left is not. */
export const offeredDays = (context: ContextResponse, now = Date.now()) => context.local_dates.filter((d) => dayWindow(context, d, now) !== null);

/** A starting point only: 9 am tomorrow, or the next half hour if the forecast ends before that. The server decides what is allowed. */
export function firstPlan(context: ContextResponse, now = Date.now()): Plan {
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

// The trip stays for this tab only, so a visit to the fog camera doesn't lose it.
const KEPT = "winterway.trip";

/** Whether this tab holds a trip on another road, so a stretch link without the trip in it can still be shown. */
export function keptRoute(): boolean {
  return !!recall()?.route;
}

/** The trip chosen earlier in this tab, unless its departure has passed. */
function recall(): Plan | null {
  try {
    const kept = JSON.parse(sessionStorage.getItem(KEPT)!) as Plan;
    return Date.parse(`${kept.date}T${kept.time}:00+05:30`) > Date.now() ? kept : null;
  } catch { return null; } // Nothing kept, or storage is blocked.
}

function keep(plan: Plan) {
  try { sessionStorage.setItem(KEPT, JSON.stringify(plan)); } catch { /* Then the trip starts afresh. */ }
}

const asFailure = (error: unknown) => (error instanceof Failure ? error : new Failure("Something went wrong. Try again later."));

export function useTrip(linked?: Plan, pause = false) {
  const [base, setContext] = useState<ContextResponse | null>(null); // The stored road's context
  const [plan, setPlan] = useState<Plan | null>(recall);
  const [found, setFound] = useState<{ spots: string; answer: RoutesResponse } | null>(null);
  const [area, setArea] = useState<ContextResponse | null>(null); // The context of the road found, for plan.route.key
  const route = plan?.route;
  const areaKey = area?.route_summary?.facts.route_key ?? null;
  // The context the trip is planned in: the stored road's, or the found road's once it has arrived.
  const context = route ? (route.key && areaKey === route.key ? area : null) : base;
  const relinked = useRef(false); // A road key refused as old has been looked up again once.
  const [result, setResult] = useState<AssessResponse | null>(null);
  const [failure, setFailure] = useState<Failure | null>(null);
  const [busy, setBusy] = useState(true);
  const [attempt, setAttempt] = useState(0);
  const reloaded = useRef(false);
  const [rechecked, setRechecked] = useState(false); // The data changed under the traveller.

  // A fragment may request a different trip. Check only choices offered by
  // this context. The server still decides time coverage and validity.
  const invalidLink = !!(linked && base && (
    !base.local_dates.includes(linked.date) ||
    ![linked.from, linked.to].every(id => base.waypoints.some(w => w.waypoint_id === id))
  ));
  const replacement = base && linked && !invalidLink && (!plan || !!plan.route || linked.from !== plan.from ||
    linked.to !== plan.to || linked.date !== plan.date || linked.time !== plan.time ||
    linked.stay !== plan.stay) ? linked : null;

  // Everything is asked again: the stored context, then the road and its context, then the trip.
  const load = useCallback(() => {
    setFailure(null); setBusy(true); setFound(null); setArea(null); setAttempt((n) => n + 1);
  }, []);

  useEffect(() => {
    const cancel = new AbortController();
    getContext(cancel.signal).then(
      (loaded) => {
        if (cancel.signal.aborted) return;
        setContext(loaded);
        setPlan((old) => {
          if (!old) return firstPlan(loaded);
          if (offeredDays(loaded).includes(old.date)) return old;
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

  // E6. The road between the two chosen places, asked again only when a place changes or everything is reloaded.
  const spots = route ? spotsOf(route) : null;
  const known = !!(route && found?.spots === spots);
  useEffect(() => {
    if (!base || !route || pause) return;
    if (known) {
      if (!route.key) choose(found!.answer); // The same places again: the road already found is used.
      return;
    }
    if (!base.capabilities?.any_route) {
      // A road kept in this tab from before, with other roads not offered now: no position is sent (AT-21).
      setResult(null); setBusy(false);
      setFailure(new Failure("Trips on other roads aren't available right now.", { code: "AREA_UNAVAILABLE" }));
      return;
    }
    const cancel = new AbortController();
    setBusy(true); setResult(null); setFailure(null);
    findRoutes([route.origin.lon, route.origin.lat], [route.destination.lon, route.destination.lat], cancel.signal).then(
      (answer) => {
        if (cancel.signal.aborted) return;
        setFound({ spots: spots!, answer });
        choose(answer);
      },
      (error: unknown) => {
        if (cancel.signal.aborted) return;
        setResult(null); setArea(null); setFailure(asFailure(error)); setBusy(false); // Never leave old times on screen.
      },
    );
    return () => cancel.abort();
  }, [base, spots, known, route?.key, pause, attempt]); // route.choice is read when the road is asked for; it alone asks nothing

  /** The road to plan on: the one chosen before (a or b) if it is still offered, else the one the server selects. */
  function choose(answer: RoutesResponse) {
    setPlan((old) => {
      if (!old?.route || spotsOf(old.route) !== spots) return old; // The places changed meanwhile.
      const option = answer.options.find((o) => o.choice === old.route!.choice) ?? answer.options.find((o) => o.selected) ?? answer.options[0];
      if (old.route.key === option.route_key) return old;
      const next = { ...old, route: { ...old.route, key: option.route_key, choice: option.choice } };
      keep(next);
      return next;
    });
  }

  // E6. The context of the road found, when its key changes.
  const key = route?.key ?? null;
  useEffect(() => {
    if (!base || !key || pause || areaKey === key) return;
    if (!base.capabilities?.any_route) return; // Other roads not offered: no key is sent (AT-21); the road effect says why.
    const cancel = new AbortController();
    setBusy(true); setResult(null); setFailure(null);
    getAreaContext(key, cancel.signal).then(
      (loaded) => {
        if (cancel.signal.aborted) return;
        relinked.current = false;
        setArea(loaded);
      },
      (error: unknown) => {
        if (cancel.signal.aborted) return;
        const why = asFailure(error);
        if (why.code === "CONTEXT_CHANGED" && !relinked.current) {
          relinked.current = true; // The area was rebuilt since the road was found: find it again, once.
          setFound(null);
          setPlan((old) => (old?.route ? { ...old, route: { ...old.route, key: null } } : old));
          return;
        }
        setResult(null); setFailure(why); setBusy(false);
      },
    );
    return () => cancel.abort();
  }, [base, key, areaKey, pause, attempt]);

  useEffect(() => {
    if (!base || !plan) return;
    if (pause || invalidLink) { setResult(null); setBusy(false); return; }
    if (replacement) {
      setResult(null); setFailure(null); setBusy(true); setPlan(replacement); return;
    }
    if (!context) return; // The road or its context is still being found.
    if (!plan.time || offeredDays(context).length === 0) { setResult(null); setFailure(null); setBusy(false); return; }
    const cancel = new AbortController(); // A newer plan cancels this one, so a late answer is never shown.
    setBusy(true);
    const [first, last] = plan.route ? endsOf(context) : [plan.from, plan.to];
    const timer = setTimeout(() => {
      assess({
        schema_version: "ww.v1", context_id: context.context_id, mode: "LIVE",
        origin_waypoint_id: first, destination_waypoint_id: last,
        travel_date_local: plan.date, departure_time_local: plan.time, timezone: "Asia/Kolkata",
        stay_minutes: plan.stay, vehicle_class: "UNSPECIFIED", selected_delay_min: 0,
        ...(plan.route && { route_key: plan.route.key }),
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
            setResult(null); // Answers from the old data are not shown as current.
            setRechecked(true);
            load();
            return;
          }
          reloaded.current = false;
          setResult(null); setFailure(why); setBusy(false); // Never leave old times beside a refused plan.
        },
      );
    }, SETTLE_MS);
    return () => { clearTimeout(timer); cancel.abort(); };
  }, [base, context, plan, load, replacement, invalidLink, pause]);

  const change = useCallback((next: Plan) => {
    setRechecked(false); keep(next); setPlan(next);
    if (!next.route) setArea(null);
  }, []);

  return {
    /** The context of the trip on screen: the stored road's, or the found road's. Null while it is being found. */
    context: context ?? (route ? null : base),
    base,
    /** The roads found between the two chosen places (E6). */
    routes: route && found?.spots === spots ? found.answer : null,
    plan, setPlan: change, result, failure, busy: busy || !!replacement, load, invalidLink, rechecked,
  };
}
