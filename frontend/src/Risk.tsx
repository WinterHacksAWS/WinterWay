// Risk analysis: the planner's first tab. The API grades every stretch, finds the ranges and tests the other times;
// this puts its answers in one place: how high, what was checked, where and when, and what to do instead.
import type { AssessResponse, ContextResponse, ExposureTier, Leg, Trace } from "./contract/ww.v1.ts";
import { Banner } from "./Banner.tsx";
import { BestTime } from "./BestTime.tsx";
import { Changes } from "./Changes.tsx";
import { TIER, exposureBasis, levelOf, reason, span, tripLevel } from "./exposure.ts";
import { between, km, time, timeOn } from "./format.ts";
import { Strips } from "./Strips.tsx";
import { applying, type AlertsView } from "./useAlerts.ts";
import type { Grid } from "./useGrid.ts";
import type { Plan } from "./useTrip.ts";

const STEPS = [["LOW", "Low"], ["MODERATE", "Medium"], ["HIGH", "High"]] as const;

function Meter({ level }: { level: ExposureTier }) {
  return (
    <ol className="meter" aria-hidden="true">
      {STEPS.map(([t, word]) => <li key={t} className={t === (level === "ELEVATED" ? "HIGH" : level) ? `on t-${t}` : undefined}>{word}</li>)}
    </ol>
  );
}

interface Extreme { value: number; trace: Trace; leg: Leg }

/** The lowest or highest model value anywhere on the trip, with the stretch and time it belongs to. */
function extreme(trip: AssessResponse, name: string, pick: "min" | "max"): Extreme | null {
  let best: Extreme | null = null;
  for (const trace of trip.traces) {
    const value = trace.inputs.find((i) => i.name === name)?.value;
    if (typeof value !== "number") continue;
    if (!best || (pick === "min" ? value < best.value : value > best.value))
      best = { value, trace, leg: trace.leg === "OUTBOUND" ? trip.outbound : trip.return };
  }
  return best;
}

interface Props {
  trip: AssessResponse;
  context: ContextResponse;
  inputs: Plan;
  selected: string;
  onSelect: (id: string) => void;
  grid?: Grid;
  alerts: AlertsView;
  onAlerts: () => void;
  onPlan: (change: Pick<Plan, "date" | "time" | "stay">) => void;
  planBack: (() => void) | null;
  onStay?: (minutes: number) => void;
  restore?: { stay: number; act: () => void } | null;
}

export function Risk({ trip, context, inputs, selected, onSelect, grid, alerts, onAlerts, onPlan, planBack, onStay, restore }: Props) {
  const start = trip.outbound.departure_utc;
  const fired = new Set(trip.traces.flatMap((t) => t.triggered_rule_ids));
  const where = (x: Extreme) => {
    const v = x.leg.traversals.find((t) => t.segment_id === x.trace.segment_id);
    return v ? `${between(context.waypoints, v.start_chainage_m, v.end_chainage_m)}, ${time(v.passage_utc)}` : "";
  };
  const cold = extreme(trip, "temperature_2m", "min"), snow = extreme(trip, "snowfall", "max"), wet = extreme(trip, "precipitation", "max");
  const tile = (title: string, value: string, note: string, flagged: boolean) => (
    <li key={title} className={flagged ? "flagged" : undefined}>
      <span>{title}</span>
      <b>{value}</b>
      <small>{note}</small>
    </li>
  );
  const ranges = trip.contiguous_ranges.filter((r) => r.tier !== "LOW" && r.tier !== "UNKNOWN");
  const mine = applying(alerts);
  const basis = exposureBasis(trip);
  return (
    <div className="risk">
      <div className="verdictCard">
        <Banner trip={trip} context={context} brief />
        <Meter level={tripLevel(trip)} />
        {trip.distance_by_tier_m && (
          <dl className="legLevels">
            {([["Going", trip.outbound, trip.distance_by_tier_m.outbound], ["Coming back", trip.return, trip.distance_by_tier_m.return]] as const).map(
              ([label, leg, d]) => (
                <div key={label}>
                  <dt>{label}, {timeOn(leg.departure_utc, start)}</dt>
                  <dd><span className={`level t-${levelOf(d)}`}>{TIER[levelOf(d)]}</span></dd>
                </div>
              ),
            )}
          </dl>
        )}
      </div>

      <section aria-labelledby="checked-title">
        <h2 id="checked-title">What we checked</h2>
        <ul className="factors">
          {cold && tile("Coldest air", `${cold.value.toFixed(1)} °C`, where(cold), fired.has("C1-FREEZING-AIR"))}
          {snow && tile("Snowfall", snow.value > 0 ? `${snow.value.toFixed(1)} cm/h` : "None", snow.value > 0 ? where(snow) : "On the whole trip", fired.has("C1-SNOWFALL-FORECAST"))}
          {wet && tile("Rain or snow", wet.value > 0 ? `${wet.value.toFixed(1)} mm/h` : "None", wet.value > 0 ? where(wet) : "On the whole trip", fired.has("C1-FREEZING-PRECIPITATION"))}
          {trip.mode === "LIVE" && (
            <li className={mine.length ? "flagged" : undefined}>
              <span>Official alerts</span>
              <b>{!alerts ? "Checking…" : alerts.state === "UNAVAILABLE" ? "Not reached" : mine.length || "None"}</b>
              <small><button type="button" className="text" onClick={onAlerts}>{mine.length ? mine[0]!.event : "See road and alerts"}</button></small>
            </li>
          )}
        </ul>
      </section>

      <section aria-labelledby="where-title">
        <h2 id="where-title">Where and when</h2>
        {ranges.length > 0 && (
          <ul className="flags">
            {ranges.map((r) => (
              <li key={r.leg + r.start_chainage_m}>
                <button type="button" onClick={() => onSelect(r.segment_ids[0]!)}>
                  <span className={`level t-${r.tier}`}>{TIER[r.tier]}</span>
                  <span>
                    <b>{span(context.waypoints, r.start_chainage_m, r.end_chainage_m).replace(/^./, (c) => c.toUpperCase())}</b>
                    <small>
                      {r.leg === "OUTBOUND" ? "Going" : "Coming back"}, {timeOn(r.first_passage_utc, start)} to {timeOn(r.last_passage_utc, start)},{" "}
                      {km(r.length_m)} km. {reason(r, trip).replace(/^./, (c) => c.toUpperCase())}.
                    </small>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
        {ranges.length === 0 && trip.complete && <p>Nothing is flagged on any of the {trip.outbound.traversals.length} stretches, either way.</p>}
        <Strips context={context} outbound={trip.outbound} back={trip.return} selected={selected} onSelect={onSelect} show="exposure" />
      </section>

      {grid && context.capabilities.matrix && <BestTime grid={grid} plan={inputs} level={tripLevel(trip)} onPlan={onPlan} back={planBack} />}
      <Changes trip={trip} context={context} onStay={onStay} restore={restore} />

      {basis && (
        <details className="how">
          <summary>How the levels work</summary>
          <p>{basis}</p>
        </details>
      )}
    </div>
  );
}
