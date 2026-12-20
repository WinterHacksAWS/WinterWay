// The day grids of the trip on screen (A01): one request a day, kept while the road and its forecast stay the same.
// The API works out every cell. Choosing one asks for that trip itself.
import { useEffect, useState } from "react";
import { matrix } from "./api.ts";
import type { ContextResponse, ExposureTier, MatrixCell } from "./contract/ww.v1.ts";
import { endsOf, offeredDays, type Plan } from "./useTrip.ts";

export interface DayGrid { date: string; cells: MatrixCell[] }
/** days is null until they arrive. A grid that can't be had never hides the trip. */
export interface Grid { days: DayGrid[] | null; failed: boolean }

const NONE: Grid = { days: null, failed: false };

export function useGrid(context: ContextResponse | null, plan: Plan | null, ready: boolean): Grid {
  const [kept, keep] = useState<{ key: string; grid: Grid }>({ key: "", grid: NONE });
  const [from, to] = context && plan ? (plan.route ? endsOf(context) : [plan.from, plan.to]) : ["", ""];
  const key = context?.capabilities.matrix && plan ? [context.context_id, from, to].join() : "";
  const route = plan?.route?.key ?? null;
  useEffect(() => {
    if (!key || !context || !ready || kept.key === key) return;
    const cancel = new AbortController();
    // One day after another: the server answers few requests at once, and the trip itself is already on screen.
    (async () => {
      const days: DayGrid[] = [];
      for (const date of offeredDays(context))
        days.push({
          date,
          cells: (await matrix({
            schema_version: "ww.v1", context_id: context.context_id, mode: "LIVE", date_local: date, origin_waypoint_id: from,
            destination_waypoint_id: to, vehicle_class: "UNSPECIFIED", ...(route && { route_key: route }),
          }, cancel.signal)).cells as MatrixCell[],
        });
      return days;
    })().then(
      (days) => { if (!cancel.signal.aborted) keep({ key, grid: { days, failed: false } }); },
      () => { if (!cancel.signal.aborted) keep({ key, grid: { days: null, failed: true } }); },
    );
    return () => cancel.abort();
  }, [key, ready]);
  return kept.key === key ? kept.grid : NONE;
}

export interface Better { date: string; time: string; stay: number; cell: MatrixCell }
const RANK: Record<ExposureTier, number> = { LOW: 0, MODERATE: 1, ELEVATED: 2, HIGH: 3, UNKNOWN: 9 };
const hour = (time: string) => Number(time.slice(0, 2)) + Number(time.slice(3)) / 60;

/**
 * The nearest tested trip with a lower level than this one: a shorter stay first, then another hour of the same day,
 * then a Low trip on another day. Null if there is none, or if this trip's own level isn't known.
 */
export function better(days: DayGrid[], plan: Pick<Plan, "date" | "time" | "stay">, level: ExposureTier): Better | null {
  if (level === "LOW" || level === "UNKNOWN") return null;
  const all = days.flatMap((d) => d.cells.filter((c) => c.level !== null && c.status !== "NOT_ADVISABLE_OFFICIAL")
    .map((cell) => ({ date: d.date, time: cell.departure_time_local, stay: cell.stay_minutes, cell })));
  const lower = all.filter((o) => RANK[o.cell.level!] < RANK[level]);
  const first = (list: Better[], far: (o: Better) => number) => [...list].sort((a, b) => far(a) - far(b))[0] ?? null;
  const late = (o: Better) => Math.abs(hour(o.time) - hour(plan.time));
  const days_ = (o: Better) => Math.abs(Date.parse(o.date) - Date.parse(plan.date));
  const same = lower.filter((o) => o.date === plan.date);
  return (
    first(same.filter((o) => o.time === plan.time && o.stay < plan.stay), (o) => plan.stay - o.stay) ??
    first(same.filter((o) => o.stay === nearest(plan.stay)), late) ??
    first(lower.filter((o) => o.date !== plan.date && o.stay === nearest(plan.stay) && o.cell.level === "LOW"), (o) => days_(o) + late(o))
  );
}

/** The tested stay nearest to the planned one: the grid has 1, 2, 3 and 4 hours. */
export const nearest = (stay: number) => Math.min(240, Math.max(60, Math.round(stay / 60) * 60));
