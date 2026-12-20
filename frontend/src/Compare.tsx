// The same stretch going and coming back (PRD 9.2): what the API recorded for each
// passage, side by side, with plain subtractions. Grades are the API's; nothing is graded or explained away here.
import { Fragment, type ReactNode } from "react";
import type { AssessResponse, Segment, Trace, Traversal } from "./contract/ww.v1.ts";
import { duration, timeOn } from "./format.ts";
import { TIER } from "./exposure.ts";
import type { PairChange } from "./contract/ww.v1.ts";

/** An unknown pair is never called an improvement (PRD 13). */
const CHANGE: Record<PairChange, string> = {
  SAME: "No difference", WORSE_ON_RETURN: "Higher coming back", BETTER_ON_RETURN: "Lower coming back",
  UNKNOWN_PAIR: "Can't be compared: data is missing for one of the two",
};

const VALUES: [name: string, label: string, unit: string][] = [
  ["temperature_2m", "Air temperature", "°C"],
  ["dew_point_2m", "Dew point", "°C"],
  ["precipitation", "Precipitation in that hour", "mm"],
  ["snowfall", "Snowfall in that hour", "cm"],
];
/** These are totals for an hour, so each says which hour. */
const HOURLY = ["precipitation", "snowfall"];

interface Row { label: string; going: ReactNode; coming: ReactNode; difference: string | null; note?: string }

/** AR-13: a road this much higher or lower than its forecast point is pointed out. Pinned to config/areas.json by a test. */
export const HEIGHT_NOTE_M = 300;

/** "The road here is 420 m higher than the forecast point." Nothing is corrected (master PRD: diagnostic only). */
export function heightNote(going: Trace, segment?: Segment): string | undefined {
  if (inTunnel(segment)) return; // The height on record is the mountain above the tunnel, not the road.
  const by = going.source_point.height_difference_m;
  if (typeof by !== "number" || Math.abs(by) <= HEIGHT_NOTE_M) return;
  return `The road here is ${Math.round(Math.abs(by)).toLocaleString("en-IN")} m ${by > 0 ? "higher" : "lower"} than the point the forecast is for, so the air on the road can be ${by > 0 ? "colder" : "warmer"} than these values.`;
}

/** At least half of a stretch is in a tunnel, so the terrain height there is not the road's. */
export const inTunnel = (s?: Segment) => !!s?.tunnel_m && s.tunnel_m >= s.length_m / 2;

/** AR-12: a stretch partly in a tunnel says so beside sun and shade. */
export function tunnelNote(segment?: Segment): string | undefined {
  if (!segment?.tunnel_m) return;
  return `${Math.round(segment.tunnel_m).toLocaleString("en-IN")} m of this stretch is in a tunnel. The weather outside, and sun and shade, don't apply inside it.`;
}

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

export function Compare({ result, going, coming, segment }: { result: AssessResponse; going: Traversal; coming: Traversal; segment?: Segment }) {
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
  // The API's grade for each passage and what changed between them, with the rules behind it (PRD 13).
  const pair = result.segment_pairs.find((p) => p.segment_id === going.segment_id);
  const grade: Row | null = result.exposure_assessment === "ASSESSED" && pair ? {
    label: "Weather level", going: TIER[pair.outbound_tier], coming: TIER[pair.return_tier],
    difference: CHANGE[pair.change],
  } : null;
  // Only on a found road: the stored road's page stays as it is until the owner opens the gate (plan section 1).
  const found = segment?.section === "AREA_ROAD";
  weather[0]!.note = found ? heightNote(out, segment) : undefined;
  const conditions = [...weather, { ...sun(out, back), note: found ? tunnelNote(segment) : undefined }];
  return (
    <div className="compare">
      <table>
        <caption>Going vs Coming back</caption>
        <thead><tr><th scope="col">Model value</th><th scope="col">Going</th><th scope="col">Coming back</th></tr></thead>
        <tbody>
          {[passage, ...(grade ? [grade] : []), ...conditions].map((row) => (
            <Fragment key={row.label}>
              <tr><th scope="row">{row.label}</th><td>{row.going}</td><td>{row.coming}</td></tr>
              {row.difference && <tr className="difference"><td /><td colSpan={2}>{row.difference}</td></tr>}
              {row.note && <tr className="rowNote"><td /><td colSpan={2}>{row.note}</td></tr>}
            </Fragment>
          ))}
        </tbody>
      </table>
      <Sameness weather={weather} conditions={conditions} />
      <p className="fine">Weather values are a model's figures for the air, not the road surface. Shade is an estimate of shadow from hills. <strong>Zero rain or snowfall does not mean the road is clear.</strong></p>
    </div>
  );
}
