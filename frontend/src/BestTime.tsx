// When to go (A01): a better plan if a tested one has a lower level, and every day's departures in one grid.
import type { ExposureTier } from "./contract/ww.v1.ts";
import { TIER } from "./exposure.ts";
import { dateLabel, duration, timeOn } from "./format.ts";
import { better, nearest, type DayGrid, type Grid } from "./useGrid.ts";
import type { Plan } from "./useTrip.ts";

const clock = (time: string) => {
  const hour = Number(time.slice(0, 2));
  return `${hour % 12 || 12} ${hour < 12 ? "am" : "pm"}`;
};

interface Props {
  grid: Grid;
  plan: Plan;
  /** The level of the trip on screen, from the API's own grades. */
  level: ExposureTier;
  /** Makes a tested trip the plan. Only the traveller's click does this (PRD 2.1). */
  onPlan: (change: Pick<Plan, "date" | "time" | "stay">) => void;
  back: (() => void) | null;
}

export function BestTime({ grid, plan, level, onPlan, back }: Props) {
  if (grid.failed) return <p className="fine">The grid of other departures can't be shown right now. Your trip is not affected.</p>;
  if (!grid.days) return <p className="fine" role="status">Comparing other departures…</p>;
  const stay = nearest(plan.stay);
  // A day the forecast doesn't reach to the end of is left out, as long as a whole one can be shown.
  const tested = (d: DayGrid) => d.cells.filter((c) => c.stay_minutes === stay);
  const open = grid.days.filter((d) => tested(d).some((c) => c.unavailable !== "PAST"));
  const whole = open.filter((d) => tested(d).every((c) => c.unavailable === "PAST" || (c.level !== null && c.level !== "UNKNOWN")));
  const days = whole.length ? whole : open;
  const times = [...new Set(grid.days[0]?.cells.map((c) => c.departure_time_local))];
  const idea = better(grid.days, plan, level);
  const change = !idea ? "" :
    idea.date !== plan.date ? `Go on ${dateLabel(idea.date)}, leaving at ${clock(idea.time)}` :
      idea.time !== plan.time ? `Leave at ${clock(idea.time)}` : `Stay ${duration(idea.stay)} instead of ${duration(plan.stay)}`;
  return (
    <section className="bestTime" aria-labelledby="best-title">
      <h2 id="best-title">Best time to go</h2>
      {idea ? (
        <div className="option">
          <p>
            <strong>{change}:</strong> <span className={`level t-${idea.cell.level}`}>{TIER[idea.cell.level!]}</span>
          </p>
          <p className="fine">
            Back {timeOn(idea.cell.home_arrival_utc!, idea.cell.departure_utc!)}. The nearest tested trip with a lower weather level.
          </p>
          <button type="button" onClick={() => onPlan(idea)}>
            Try it
          </button>
        </div>
      ) : (
        <p>
          {level === "LOW" ? "Your trip already has the lowest weather level." :
            level === "UNKNOWN" ? "Your trip has no full result to compare. Try an earlier departure or a shorter stay." :
              "No tested time has a lower weather level."}
        </p>
      )}
      {back && (
        <button type="button" onClick={back}>
          Back to my plan
        </button>
      )}
      <table className="grid">
        <caption>The whole trip's weather level, by day and departure, with a {duration(stay)} stay</caption>
        <thead>
          <tr>
            <td />
            {times.map((t) => <th scope="col" key={t}>{clock(t)}</th>)}
          </tr>
        </thead>
        <tbody>
          {days.map((d) => (
            <tr key={d.date}>
              <th scope="row">{dateLabel(d.date)}</th>
              {tested(d).map((c) => {
                const here = d.date === plan.date && c.departure_time_local === plan.time && stay === plan.stay;
                return (
                  <td key={c.departure_time_local}>
                    {c.level === null ? (
                      <span className="none">{c.unavailable === "PAST" ? "Past" : "–"}</span>
                    ) : (
                      <button
                        type="button"
                        className={`level t-${c.level}`}
                        aria-pressed={here}
                        aria-label={`${dateLabel(d.date)}, leave ${clock(c.departure_time_local)}: ${TIER[c.level]}`}
                        onClick={() => onPlan({ date: d.date, time: c.departure_time_local, stay })}
                      >
                        {TIER[c.level]}
                      </button>
                    )}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="fine">
        Choose an hour to open that trip.
        {grid.days.every((d) => d.cells.every((c) => c.level !== "HIGH")) && <> <a href="#/storm">See what a storm looks like</a></>}
      </p>
    </section>
  );
}
