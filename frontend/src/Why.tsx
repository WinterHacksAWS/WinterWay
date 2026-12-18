// The decision trace for one stretch (PRD R11, 9.2), in plain words. It repeats
// what the API recorded and draws no conclusion from it.
import type { AssessResponse, ContextResponse, Trace, Traversal } from "./contract/ww.v1.ts";
import { time } from "./format.ts";

const VALUES: [name: string, label: string, digits: number, unit: string][] = [
  ["temperature_2m", "Air temperature", 1, "°C"],
  ["dew_point_2m", "Dew point", 1, "°C"],
  ["precipitation", "Precipitation in that hour", 1, "mm"],
  ["snowfall", "Snowfall in that hour", 1, "cm"],
];
const LIGHT = { DAYLIGHT: "Daylight", NIGHT: "Night", UNKNOWN: "Not available" };
const percent = (share: number) => `${Math.round(share * 100)}%`;

function shade({ solar_terrain: sun }: Trace): string {
  if (sun.light === "NIGHT") return "Night";
  return sun.shade_fraction === null ? "Not available" : percent(sun.shade_fraction);
}

export function Why({ context, result, going, coming }: { context: ContextResponse; result: AssessResponse; going: Traversal; coming: Traversal }) {
  const find = (t: Traversal) => result.traces.find((trace) => trace.trace_id === t.trace_id);
  const pair = [find(going), find(coming)];
  const [out, back] = pair;
  if (!out || !back) return <p className="fine">Decision details unavailable.</p>;

  const value = (trace: Trace, name: string, digits: number, unit: string) => {
    const input = trace.inputs.find((i) => i.name === name);
    return typeof input?.value === "number" ? `${input.value.toFixed(digits)} ${unit}` : "Not available";
  };
  const hours = (trace: Trace) => {
    const { interval_start_utc: from, interval_end_utc: to } = trace.inputs[0] ?? {};
    return from && to ? `${time(from)} to ${time(to)}` : "Not available";
  };
  const rows: [string, (trace: Trace) => string][] = [
    ["Forecast hour used", hours],
    ...VALUES.map(([name, label, digits, unit]): [string, (t: Trace) => string] => [label, (t) => value(t, name, digits, unit)]),
    ["Sunlight", (t) => LIGHT[t.solar_terrain.light]],
    ["Road shaded by hills (estimate)", shade],
    ["Exposure rules applied", (t) => (t.triggered_rule_ids.length ? t.triggered_rule_ids.join(", ") : "None exist")],
  ];
  const { source_point: point } = out;
  const town = context.waypoints.find((w) => w.waypoint_id === point.weather_point_id)?.name ?? point.weather_point_id;
  return (
    <details className="why">
      <summary>Why this stretch is not assessed</summary>
      <p>
        WinterWay has no approved rules to judge these values. They come from a weather model and describe the air, not the road
        surface. <strong>Zero snowfall here does not mean the road is clear.</strong>
      </p>
      <table>
        <thead><tr><th scope="col">Model value</th><th scope="col">Going</th><th scope="col">Coming back</th></tr></thead>
        <tbody>
          {rows.map(([label, read]) => <tr key={label}><th scope="row">{label}</th>{[out, back].map((t) => <td key={t.leg}>{read(t)}</td>)}</tr>)}
        </tbody>
      </table>
      <p className="fine">
        Weather point: {town}.
        {point.provider_height_m !== null && ` The model puts it at ${Math.round(point.provider_height_m)} m.`}
        {point.road_height_m !== null && ` The road here is at about ${Math.round(point.road_height_m)} m.`}
        {" "}Temperatures are not corrected for that difference.
      </p>
      <p className="fine ids">Trace IDs: {out.trace_id} (going), {back.trace_id} (coming back)</p>
    </details>
  );
}
