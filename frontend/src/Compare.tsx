// The same stretch going and coming back (PRD 9.2): what the API recorded for each
// passage, side by side, with plain subtractions. Nothing is graded or explained away.
import { Fragment, type ReactNode } from "react";
import type { AssessResponse, Trace, Traversal } from "./contract/ww.v1.ts";
import { duration, time, timeOn } from "./format.ts";

const VALUES: [name: string, label: string, unit: string][] = [
  ["temperature_2m", "Air temperature", "°C"],
  ["dew_point_2m", "Dew point", "°C"],
  ["precipitation", "Precipitation in that hour", "mm"],
  ["snowfall", "Snowfall in that hour", "cm"],
];
/** These are totals for an hour, so each says which hour. */
const HOURLY = ["precipitation", "snowfall"];

interface Row { label: string; going: ReactNode; coming: ReactNode; difference: string | null }

/** Subtracts the numbers as shown, to one decimal or to none, so the table always adds up. */
function change(going: number, coming: number, digits: number, unit: string): string {
  const by = Number(coming.toFixed(digits)) - Number(going.toFixed(digits));
  const size = Math.abs(by).toFixed(digits);
  const units = size === "1" ? unit.replace("points", "point") : unit;
  return Number(size) === 0 ? "No difference" : `${size} ${units} ${by > 0 ? "higher" : "lower"} coming back`;
}

function value(name: string, label: string, unit: string, going: Trace, coming: Trace, start: string): Row {
  const [a, b] = [going, coming].map((trace) => trace.inputs.find((i) => i.name === name));
  const cell = (input: typeof a) => typeof input?.value !== "number" ? "Not available" : (
    <>
      {input.value.toFixed(1)}{"\u00a0"}{unit}
      {HOURLY.includes(name) && input.interval_start_utc && input.interval_end_utc &&
        <small>{timeOn(input.interval_start_utc, start)} to {timeOn(input.interval_end_utc, start)}</small>}
    </>
  );
  const difference = typeof a?.value === "number" && typeof b?.value === "number" ? change(a.value, b.value, 1, unit) : null;
  return { label, going: cell(a), coming: cell(b), difference };
}

function sun(going: Trace, coming: Trace): Row {
  const [a, b] = [going.solar_terrain, coming.solar_terrain];
  const cell = ({ light, shade_fraction: share }: Trace["solar_terrain"]) =>
    light === "NIGHT" ? "Night" : light === "UNKNOWN" ? "Not available"
      : share === null ? "Daylight, shade not available" : `Daylight, ${Math.round(share * 100)}% shaded`;
  let difference: string | null = null;
  if (a.light !== "UNKNOWN" && b.light !== "UNKNOWN") {
    if (a.light !== b.light) difference = `${a.light === "NIGHT" ? "Night" : "Daylight"} going, ${b.light === "NIGHT" ? "night" : "daylight"} coming back`;
    else if (a.light === "NIGHT") difference = "No difference";
    else if (a.shade_fraction !== null && b.shade_fraction !== null) difference = change(a.shade_fraction * 100, b.shade_fraction * 100, 0, "points of shade");
  }
  return { label: "Sun and shade", going: cell(a), coming: cell(b), difference };
}

/** Says "the same" only of values that were compared, and names them. A missing value is never called a match. */
function Sameness({ weather, conditions }: { weather: Row[]; conditions: Row[] }) {
  const compared = conditions.filter((row) => row.difference !== null);
  const alike = compared.length > 0 && compared.every((row) => row.difference === "No difference");
  const names = compared.map((row) => row.label.replace(" in that hour", "").toLowerCase()).join(", ");
  return (
    <>
      {alike && <p>{compared.length === conditions.length ? "The weather and sunlight values are the same both ways." : `Same both ways: ${names}. Nothing else could be compared.`}</p>}
      {weather.every((row) => row.difference === null) && <p>The weather values could not be compared.</p>}
    </>
  );
}

export function Compare({ result, going, coming }: { result: AssessResponse; going: Traversal; coming: Traversal }) {
  const find = (t: Traversal) => result.traces.find((trace) => trace.trace_id === t.trace_id);
  const out = find(going), back = find(coming);
  if (!out || !back) return null; // "Why" says the details are unavailable.

  const minute = (utc: string) => Math.floor(Date.parse(utc) / 60_000);
  const start = result.outbound.departure_utc;
  const passage: Row = {
    label: "Estimated passage", going: timeOn(going.passage_utc, start), coming: timeOn(coming.passage_utc, start),
    difference: `${duration(minute(coming.passage_utc) - minute(going.passage_utc))} later coming back`,
  };
  const weather = VALUES.map(([name, label, unit]) => value(name, label, unit, out, back, start));
  const conditions = [...weather, sun(out, back)];
  return (
    <div className="compare">
      <table>
        <caption>Going vs Coming back</caption>
        <thead><tr><th scope="col">Model value</th><th scope="col">Going</th><th scope="col">Coming back</th></tr></thead>
        <tbody>
          {[passage, ...conditions].map((row) => (
            <Fragment key={row.label}>
              <tr><th scope="row">{row.label}</th><td>{row.going}</td><td>{row.coming}</td></tr>
              {row.difference && <tr className="difference"><td /><td colSpan={2}>{row.difference}</td></tr>}
            </Fragment>
          ))}
        </tbody>
      </table>
      <Sameness weather={weather} conditions={conditions} />
      <p className="fine">Weather values are a model's figures for the air, not the road surface. Shade is an estimate of shadow from hills. <strong>Zero rain or snowfall does not mean the road is clear.</strong></p>
    </div>
  );
}
