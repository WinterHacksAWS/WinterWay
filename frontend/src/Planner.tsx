import type { ContextResponse } from "./contract/ww.v1.ts";
import { dateLabel, duration, time } from "./format.ts";
import { dayWindow, type Plan } from "./useTrip.ts";

interface Props { context: ContextResponse; plan: Plan; onChange: (plan: Plan) => void }

export function Planner({ context, plan, onChange }: Props) {
  const set = (change: Partial<Plan>) => onChange({ ...plan, ...change });
  const swapped = { from: plan.to, to: plan.from }; // Picking the other end's town turns the trip round.
  const towns = context.waypoints.map((w) => <option key={w.waypoint_id} value={w.waypoint_id}>{w.name}</option>);
  const destination = context.waypoints.find((w) => w.waypoint_id === plan.to)?.name;
  const now = Date.now(); // Read once, so every part of the form agrees about which departures are left.
  const windows = new Map(context.local_dates.map((d) => [d, dayWindow(context, d, now)]));
  const hours = windows.get(plan.date) ?? null;
  const chosen = plan.time ? Date.parse(`${plan.date}T${plan.time}:00+05:30`) : null;
  const outside = chosen !== null && (hours === null || chosen < hours.from || chosen > hours.to);
  const at = (instant: number) => time(new Date(instant).toISOString());
  // The day of the trip on screen stays listed even once it is over, so the box never shows another one.
  const offered = context.local_dates.filter((d) => windows.get(d));
  const days = offered.includes(plan.date) ? offered : [...offered, plan.date].sort();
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
          {days.map((d) => {
            const left = windows.get(d);
            return <option key={d} value={d}>{dateLabel(d)}{left ? left.partial && " (part day)" : " (no departures left)"}</option>;
          })}
        </select>
      </label>
      <label htmlFor="time">Departure
        <input id="time" type="time" aria-describedby="hours" aria-invalid={outside} value={plan.time} onChange={(e) => set({ time: e.target.value })} />
      </label>
      <p id="hours" className="hours wide" aria-live="polite">
        {hours && `Departures ${at(hours.from)} to ${at(hours.to)}${hours.gaps ? ", some hours missing" : ""}.`}
        {outside && <strong> Your time is outside this.</strong>}
      </p>
      <label htmlFor="stay" className="wide">
        <span>Stay in {destination} <output htmlFor="stay">{duration(plan.stay)}</output></span>
        <input id="stay" type="range" min={0} max={240} step={15} value={plan.stay} aria-valuetext={duration(plan.stay)}
          onChange={(e) => set({ stay: Number(e.target.value) })} />
      </label>
    </form>
  );
}
