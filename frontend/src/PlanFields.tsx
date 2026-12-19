import type { ContextResponse } from "./contract/ww.v1.ts";
import { dateLabel, duration, time } from "./format.ts";
import { dayWindow, type Plan } from "./useTrip.ts";

export function PlanFields({
  context,
  plan,
  update,
}: {
  context: ContextResponse;
  plan: Plan;
  update: (p: Plan) => void;
}) {
  const towns = context.waypoints;
  const now = Date.now(); // Read once, so every part of the form agrees about which departures are left.
  const windows = new Map(context.local_dates.map((d) => [d, dayWindow(context, d, now)]));
  const hours = windows.get(plan.date) ?? null;
  const chosen = plan.time ? Date.parse(`${plan.date}T${plan.time}:00+05:30`) : null;
  const outside = chosen !== null && (hours === null || chosen < hours.from || chosen > hours.to);
  const at = (instant: number) => time(new Date(instant).toISOString());
  // The day of the trip on screen stays listed even once it is over, so the box never shows another one.
  const offered = context.local_dates.filter((d) => windows.get(d));
  const days = offered.includes(plan.date) ? offered : [...offered, plan.date].sort();
  function swap() {
    update({ ...plan, from: plan.to, to: plan.from });
  }
  function endpoint(key: "from" | "to", label: string) {
    return (
      <label htmlFor={key}>
        {label}
        <select
          id={key}
          value={plan[key]}
          onChange={(e) => {
            const id = e.target.value;
            if (id === plan[key === "from" ? "to" : "from"]) swap(); // Picking the other end's town turns the trip round.
            else update({ ...plan, [key]: id });
          }}
        >
          {towns.map((w) => (
            <option value={w.waypoint_id} key={w.waypoint_id}>
              {w.name}
            </option>
          ))}
        </select>
      </label>
    );
  }
  return (
    <form className="planner" onSubmit={(e) => e.preventDefault()}>
      <div className="towns">
        {endpoint("from", "Leave from")}
        <button type="button" aria-label="Swap towns" onClick={swap}>
          <svg viewBox="0 0 20 20" aria-hidden="true">
            <path d="M2 6h15l-4-4M18 14H3l4 4" />
          </svg>
        </button>
        {endpoint("to", "Go to")}
      </div>
      <label htmlFor="date">
        Day
        <select id="date" value={plan.date} onChange={(e) => update({ ...plan, date: e.target.value })}>
          {days.map((d) => {
            const left = windows.get(d);
            return (
              <option key={d} value={d}>
                {dateLabel(d)}
                {left ? left.partial && " (part day)" : " (no departures left)"}
              </option>
            );
          })}
        </select>
      </label>
      <label htmlFor="time">
        Departure
        <input
          id="time"
          type="time"
          aria-describedby="hours"
          aria-invalid={outside}
          value={plan.time}
          onChange={(e) => update({ ...plan, time: e.target.value })}
        />
      </label>
      <p id="hours" className={outside ? "hours outside" : "hours"} aria-live="polite">
        {hours && `Departures ${at(hours.from)} to ${at(hours.to)}${hours.gaps ? ", some hours missing" : ""}.`}
        {outside && <strong> Your time is outside this.</strong>}
      </p>
      <label htmlFor="stay" className="stay">
        Stay in {towns.find((w) => w.waypoint_id === plan.to)?.name}
        <output htmlFor="stay">{duration(plan.stay)}</output>
        <input
          id="stay"
          type="range"
          value={plan.stay}
          min={0}
          max={240}
          step={15}
          aria-valuetext={duration(plan.stay)}
          onChange={(e) => update({ ...plan, stay: Number(e.target.value) })}
        />
      </label>
    </form>
  );
}
