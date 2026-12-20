// The decision trace for one stretch (PRD R11, 9.2), in plain words. It repeats
// what the API recorded and draws no conclusion from it.
import { useEffect } from "react";
import type { AssessResponse, ContextResponse, ExposureTier, ThresholdTest, Trace, Traversal } from "./contract/ww.v1.ts";
import { ACCESS, EVIDENCE, time } from "./format.ts";
import { TIER, assessed, exposureBasis } from "./exposure.ts";
import { inTunnel } from "./Compare.tsx";
import { reasonText } from "./reasons.ts";

const na = "Not available";
const NOTHING = "Nothing";
const OPERATOR: Record<string, string> = { "<": "less than", "<=": "at most", ">": "more than", ">=": "at least" };
const INPUT: Record<string, string> = {
  temperature_2m: "Air temperature", dew_point_2m: "Dew point", precipitation: "Precipitation in that hour",
  snowfall: "Snowfall in that hour", dew_point_depression: "Temperature above dew point",
  temperature_change_3h: "Temperature change over 3 hours", shade_fraction: "Share in shade", recent_shade_fraction: "Recent shade",
};
const round = (x: number) => Number(x.toFixed(1));
const phrase = (tier: ExposureTier) => (tier === "UNKNOWN" ? "ungraded" : TIER[tier].toLowerCase());
/** "Snowfall in that hour 0 cm; the rule needs more than 0 cm: not met". The API ran the test; this reads it out. */
const check = (x: ThresholdTest) =>
  `${INPUT[x.input] ?? x.input} ${x.value === null ? "not available" : `${round(x.value)} ${x.unit}`}; the rule needs ${OPERATOR[x.operator] ?? x.operator} ${x.threshold} ${x.unit}: ${
    x.met === null ? "could not be checked" : x.met ? "met" : "not met"
  }`;

/** One check to a line. */
const lines = (text: string) => text.split(". ").map((line) => <span className="line" key={line}>{line}</span>);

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
    return [...new Set([...trace.missing, ...absent].map(reasonText))].join("; ") || NOTHING;
  };
  const graded = assessed(result);
  const rows: [string, (trace: Trace, passage: Traversal) => string][] = [
    ...(graded
      ? ([
          ["Weather level", (_, v) => TIER[v.exposure_tier]],
          ["Rule checks", (t) => [...new Set(t.threshold_tests.map(check))].join(". ") || "None"],
        ] as [string, (trace: Trace, passage: Traversal) => string][])
      : []),
    ["Forecast hours used", hours],
    ...(graded ? [] : [["Exposure rules applied", () => "None exist"] as [string, () => string]]),
    ...([out, back].some((t) => t.omitted_rules.length) ? [["Rules not checked", (t) => t.omitted_rules.join(", ") || "None"] as [string, (t: Trace) => string]] : []),
    ...([out, back].some((t) => missing(t) !== NOTHING) ? [["Missing", missing] as [string, (t: Trace) => string]] : []),
    ["Official access", (_, v) => v.accessibility === "UNKNOWN" ? ACCESS.UNKNOWN : `${ACCESS[v.accessibility]}, ${EVIDENCE[v.evidence_quality]}`],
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
      <summary>
        {!graded
          ? "Why this stretch is not assessed"
          : going.exposure_tier === coming.exposure_tier
            ? `Why this stretch is ${phrase(going.exposure_tier)} both ways`
            : `Why this stretch is ${phrase(going.exposure_tier)} going and ${phrase(coming.exposure_tier)} coming back`}
      </summary>
      {graded ? (
        <p>
          {exposureBasis(result)} The values come from a weather model and describe the air, not the road surface.{" "}
          <strong>Zero snowfall here does not mean the road is clear.</strong>
        </p>
      ) : (
        <p>
          WinterWay has no approved rules to judge these values. They come from a weather model and describe the air,
          not the road surface. <strong>Zero snowfall here does not mean the road is clear.</strong>
        </p>
      )}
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
              <td>{lines(read(out, going))}</td>
              <td>{lines(read(back, coming))}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="fine">
        Weather point: {town}.
        {point.provider_height_m !== null && ` The model puts it at ${Math.round(point.provider_height_m)} m.`}
        {point.road_height_m !== null && !inTunnel(context.segments.find((s) => s.segment_id === going.segment_id)) && ` The road here is at about ${Math.round(point.road_height_m)} m.`}{" "}
        Temperatures are not corrected for the height of the road.
        {shared.length > 0 &&
          ` It shares a forecast grid cell with ${shared.join(" and ")}. Values can still differ with the height of each point.`}
      </p>
    </details>
  );
}
