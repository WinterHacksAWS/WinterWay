// The decision trace for one stretch (PRD R11, 9.2), in plain words. It repeats
// what the API recorded and draws no conclusion from it.
import { useEffect } from "react";
import type { AssessResponse, ContextResponse, Trace, Traversal } from "./contract/ww.v1.ts";
import { time } from "./format.ts";
import { reasonText } from "./reasons.ts";

export function Why({ context, result, going, coming }: { context: ContextResponse; result: AssessResponse; going: Traversal; coming: Traversal }) {
  const find = (t: Traversal) => result.traces.find((trace) => trace.trace_id === t.trace_id);
  const pair = [find(going), find(coming)];
  const [out, back] = pair;
  const lost = !out || !back;
  useEffect(() => {
    if (lost) console.error(`WinterWay: no decision trace for ${going.segment_id} (${going.trace_id}, ${coming.trace_id})`);
  }, [lost, going.segment_id, going.trace_id, coming.trace_id]);
  if (!out || !back) return <p className="fine">Decision details unavailable.</p>;

  const hours = (trace: Trace) => {
    const { interval_start_utc: from, interval_end_utc: to } = trace.inputs[0] ?? {};
    return from && to ? `${time(from)} to ${time(to)}` : "Not available";
  };
  const missing = (trace: Trace) => {
    const absent = trace.inputs.filter((i) => i.value === null && i.absence_reason).map((i) => `${i.absence_reason}:${i.name}`);
    return [...new Set([...trace.missing, ...absent].map(reasonText))].join("; ") || "Nothing listed";
  };
  const rows: [string, (trace: Trace) => string][] = [
    ["Forecast hour used", hours],
    ["Exposure rules applied", (t) => (t.triggered_rule_ids.length ? t.triggered_rule_ids.join(", ") : "None exist")],
    ["Rules not checked", (t) => t.omitted_rules.join(", ") || "None listed"],
    ["Missing", missing],
  ];
  const { source_point: point } = out;
  const town = context.waypoints.find((w) => w.waypoint_id === point.weather_point_id)?.name ?? point.weather_point_id;
  // Points answered from one grid cell are still adjusted to their own heights, so their values can differ.
  const cell = point.grid_lon_lat?.join();
  const shared = context.weather_points
    .filter((p) => cell && p.weather_point_id !== point.weather_point_id && p.returned_lon_lat?.join() === cell)
    .map((p) => context.waypoints.find((w) => w.waypoint_id === p.weather_point_id)?.name ?? p.weather_point_id);
  return (
    <details className="why">
      <summary>Why this stretch is not assessed</summary>
      <p>
        WinterWay has no approved rules to judge these values. They come from a weather model and describe the air, not the road
        surface. <strong>Zero snowfall here does not mean the road is clear.</strong>
      </p>
      <table>
        <thead><tr><th scope="col">Record</th><th scope="col">Going</th><th scope="col">Coming back</th></tr></thead>
        <tbody>
          {rows.map(([label, read]) => <tr key={label}><th scope="row">{label}</th>{[out, back].map((t) => <td key={t.leg}>{read(t)}</td>)}</tr>)}
        </tbody>
      </table>
      <p className="fine">
        Weather point: {town}.
        {point.provider_height_m !== null && ` The model puts it at ${Math.round(point.provider_height_m)} m.`}
        {point.road_height_m !== null && ` The road here is at about ${Math.round(point.road_height_m)} m.`}
        {" "}Temperatures are not corrected for that difference.
        {shared.length > 0 && ` It shares a forecast grid cell with ${shared.join(" and ")}. Values can still differ with the height of each point.`}
      </p>
      <p className="fine ids">Trace IDs: {out.trace_id} (going), {back.trace_id} (coming back)</p>
    </details>
  );
}
