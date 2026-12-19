import type { ContextResponse } from "./contract/ww.v1.ts";
import { dateLabel, duration } from "./format.ts";
import type { Plan } from "./useTrip.ts";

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
  function swap() {
    update({ ...plan, from: plan.to, to: plan.from });
  }
  function endpoint(key: "from" | "to", label: string) {
    return (
      <label>
        {label}
        <select
          value={plan[key]}
          onChange={(e) => {
            const id = e.target.value;
            if (id === plan[key === "from" ? "to" : "from"]) swap();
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
      <label>
        Day
        <select value={plan.date} onChange={(e) => update({ ...plan, date: e.target.value })}>
          {context.local_dates.map((d) => (
            <option key={d} value={d}>
              {dateLabel(d)}
            </option>
          ))}
        </select>
      </label>
      <label>
        Departure
        <input
          type="time"
          value={plan.time}
          onChange={(e) => update({ ...plan, time: e.target.value })}
        />
      </label>
      <label className="stay">
        Stay in {towns.find((w) => w.waypoint_id === plan.to)?.name}
        <span>{duration(plan.stay) || "0 min"}</span>
        <input
          type="range"
          value={plan.stay}
          min={0}
          max={240}
          step={15}
          aria-valuetext={duration(plan.stay) || "0 min"}
          onChange={(e) => update({ ...plan, stay: e.target.valueAsNumber })}
        />
      </label>
    </form>
  );
}
