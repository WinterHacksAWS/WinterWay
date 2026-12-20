// The decision trace for one stretch (PRD R11, 9.2), in plain words. It repeats
// what the API recorded and draws no conclusion from it.
import { useEffect } from "react";
import type { AssessResponse, ContextResponse, Trace, Traversal } from "./contract/ww.v1.ts";
import { ACCESS, EVIDENCE, time } from "./format.ts";
import { reasonText } from "./reasons.ts";

const na = "Not available";

interface Props {
  context: ContextResponse;
  result: AssessResponse;
  going: Traversal;
  coming: Traversal;
  open?: boolean;
}

export function Why({ context, result, going, coming, open }: Props) {
  const find = (t: Traversal) => result.traces.find((trace) => trace.trace_id === t.trace_id);
  const [out, back] = [find(going), find(coming)];
  const lost = !out || !back;
  useEffect(() => {
    if (lost) console.error(`WinterWay: no decision trace for ${going.segment_id} (${going.trace_id}, ${coming.trace_id})`);
  }, [lost, going.segment_id, going.trace_id, coming.trace_id]);
  if (!out || !back) return <p className="fine">Decision details unavailable.</p>;

  /** Every forecast hour the values were read from, once each. */
  const hours = (trace: Trace) =>
    [
      ...new Set(
        trace.inputs.map((x) =>
          x.interval_start_utc && x.interval_end_utc ? `${time(x.interval_start_utc)} to ${time(x.interval_end_utc)}` : na,
        ),
      ),
    ].join(", ") || na;
  const missing = (trace: Trace) => {
    const absent = trace.inputs.filter((i) => i.value === null && i.absence_reason).map((i) => `${i.absence_reason}:${i.name}`);
    return [...new Set([...trace.missing, ...absent].map(reasonText))].join("; ") || "Nothing listed";
  };
  const rows: [string, (trace: Trace, passage: Traversal) => string][] = [
    ["Forecast hours used", hours],
    ["Exposure rules applied", (t) => (t.triggered_rule_ids.length ? t.triggered_rule_ids.join(", ") : "None exist")],
    ["Rules not checked", (t) => t.omitted_rules.join(", ") || "None listed"],
    ["Missing", missing],
    ["Official access", (_, v) => `${ACCESS[v.accessibility]}, ${EVIDENCE[v.evidence_quality]}`],
  ];
  const { source_point: point } = out;
  // A town's own point on the stored road; elsewhere, "near" the place the server names (not a place the forecast is for).
  const label = (id: string | null) => {
    const named = context.weather_points.find((p) => p.weather_point_id === id)?.name;
    return context.waypoints.find((w) => w.waypoint_id === id)?.name ?? (named ? `point near ${named.replace(/^Near /, "")}` : id ?? "unknown point");
  };
  const town = label(point.weather_point_id);
  // Points answered from one grid cell are still adjusted to their own heights, so their values can differ.
  const cell = point.grid_lon_lat?.join();
  const shared = context.weather_points
    .filter((p) => cell && p.weather_point_id !== point.weather_point_id && p.returned_lon_lat?.join() === cell)
    .map((p) => label(p.weather_point_id));
  return (
    <details className="why" open={open}>
      <summary>Why this stretch is not assessed</summary>
      <p>
        WinterWay has no approved rules to judge these values. They come from a weather model and describe the air,
        not the road surface. <strong>Zero snowfall here does not mean the road is clear.</strong>
      </p>
      <table>
        <thead>
          <tr>
            <th scope="col">Record</th>
            <th scope="col">Going</th>
            <th scope="col">Coming back</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(([label, read]) => (
            <tr key={label}>
              <th scope="row">{label}</th>
              <td>{read(out, going)}</td>
              <td>{read(back, coming)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="fine">
        Weather point: {town}.
        {point.provider_height_m !== null && ` The model puts it at ${Math.round(point.provider_height_m)} m.`}
        {point.road_height_m !== null && ` The road here is at about ${Math.round(point.road_height_m)} m.`}{" "}
        Temperatures are not corrected for that difference.
        {shared.length > 0 &&
          ` It shares a forecast grid cell with ${shared.join(" and ")}. Values can still differ with the height of each point.`}
      </p>
      <p className="fine ids">
        Trace IDs: {out.trace_id} (going), {back.trace_id} (coming back)
      </p>
    </details>
  );
}
