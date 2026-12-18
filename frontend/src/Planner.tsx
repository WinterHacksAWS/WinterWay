import type { ContextResponse } from "./contract/ww.v1.ts";
import { dateLabel, duration } from "./format.ts";
import type { Plan } from "./useTrip.ts";

interface Props { context: ContextResponse; plan: Plan; onChange: (plan: Plan) => void }

export function Planner({ context, plan, onChange }: Props) {
  const set = (change: Partial<Plan>) => onChange({ ...plan, ...change });
  const swapped = { from: plan.to, to: plan.from }; // Picking the other end's town turns the trip round.
  const towns = context.waypoints.map((w) => <option key={w.waypoint_id} value={w.waypoint_id}>{w.name}</option>);
  const destination = context.waypoints.find((w) => w.waypoint_id === plan.to)?.name;
  return (
    <form className="planner" onSubmit={(event) => event.preventDefault()}>
      <label htmlFor="from">Leave from
        <select id="from" value={plan.from} onChange={(e) => set(e.target.value === plan.to ? swapped : { from: e.target.value })}>{towns}</select>
      </label>
      <label htmlFor="to">Go to
        <select id="to" value={plan.to} onChange={(e) => set(e.target.value === plan.from ? swapped : { to: e.target.value })}>{towns}</select>
      </label>
      <label htmlFor="date">Day
        <select id="date" value={plan.date} onChange={(e) => set({ date: e.target.value })}>
          {context.local_dates.map((d) => <option key={d} value={d}>{dateLabel(d)}</option>)}
        </select>
      </label>
      <label htmlFor="time">Departure
        <input id="time" type="time" value={plan.time} onChange={(e) => set({ time: e.target.value })} />
      </label>
      <label htmlFor="stay" className="wide">
        <span>Stay in {destination} <output htmlFor="stay">{duration(plan.stay)}</output></span>
        <input id="stay" type="range" min={0} max={240} step={15} value={plan.stay} aria-valuetext={duration(plan.stay)}
          onChange={(e) => set({ stay: Number(e.target.value) })} />
      </label>
    </form>
  );
}
