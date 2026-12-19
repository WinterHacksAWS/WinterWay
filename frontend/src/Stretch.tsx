import { Evidence } from "./Evidence.tsx";
import type { Plan } from "./useTrip.ts";
import { stretchLink } from "./navigation.ts";
import type { TripProps } from "./Journey.tsx";
import type { Trace } from "./contract/ww.v1.ts";
import { between, day, time, km, ACCESS, EVIDENCE } from "./format.ts";

export type PickProps = {
  selected: string;
  ids: string[];
  onSelect: (id: string) => void;
};
export function Stretch({
  trip,
  context,
  selected,
  ids,
  onSelect,
  detail,
  inputs,
}: TripProps & PickProps & { detail?: boolean; inputs: Plan }) {
  const index = ids.indexOf(selected);
  const out = trip.outbound.traversals[index]!,
    back = trip.return.traversals.find((t) => t.segment_id === selected)!;
  const legs = [out, back];
  const city = context.segments.find((s) => s.segment_id === selected)?.section === "CITY_APPROACH";
  const traces = legs.map((v) => trip.traces.find((t) => t.trace_id === v.trace_id));
  const axis = [...trip.outbound.traversals].sort(
    (a, b) => a.start_chainage_m - b.start_chainage_m,
  );
  const step = (n: number) => (
    <button
      type="button"
      aria-label={n === 1 ? "Next stretch" : "Previous stretch"}
      disabled={!ids[index + n]}
      onClick={() => onSelect(ids[index + n]!)}
    >
      <svg viewBox="0 0 20 20" aria-hidden="true">
        <path d={n === 1 ? "M7 4l6 6-6 6" : "M13 4l-6 6 6 6"} />
      </svg>
    </button>
  );
  return (
    <section className="stretch">
      <div className="stretchHead">
        <div aria-live="polite">
          <h2>{between(context.waypoints, out.start_chainage_m, out.end_chainage_m)}</h2>
          <p className="fine">
            Stretch {index + 1} of {ids.length}, {city ? "city road" : "NH-5"},{" "}
            {km(out.start_chainage_m)}–{km(out.end_chainage_m)} km from Shimla
          </p>
        </div>
        <div className="step">
          {step(-1)}
          {step(1)}
        </div>
      </div>
      <dl className="passes">
        {legs.map((v, i) => (
          <div key={v.leg}>
            <dt>{i ? "Coming back" : "Going out"}</dt>
            <dd>
              {time(v.passage_utc)}
              {day(v.passage_utc) !== day(trip.outbound.departure_utc) && " " + day(v.passage_utc)}
            </dd>
            <dd aria-hidden="true" className="strip">
              {axis.map((s) => (
                <i
                  className={s.segment_id === selected ? "picked" : ""}
                  style={{ flex: s.length_m }}
                  key={s.segment_id}
                />
              ))}
            </dd>
          </div>
        ))}
        <div className="grade">
          <dt>Winter exposure</dt>
          <dd>Not assessed</dd>
        </div>
      </dl>
      {!detail && (
        <a className="more" href={stretchLink(selected, inputs)}>
          Stretch details
        </a>
      )}
      <details className="why" open={detail}>
        <summary>Why this stretch is not assessed</summary>
        <p>
          There are no approved exposure rules. Air conditions can differ from the road surface.
          Zero snowfall here does not mean the road is clear.
        </p>
        {traces[0] && traces[1] ? (
          <table>
            <thead>
              <tr>
                <th scope="col">Model value</th>
                <th scope="col">Going</th>
                <th scope="col">Coming back</th>
              </tr>
            </thead>
            <tbody>
              {weatherRows.map(([label, read]) => (
                <tr key={label}>
                  <th scope="row">{label}</th>
                  {traces.map((t) => (
                    <td key={t!.leg}>{read(t!)}</td>
                  ))}
                </tr>
              ))}
              <tr>
                <th scope="row">Official access</th>
                {legs.map((t) => (
                  <td key={t.leg}>
                    {ACCESS[t.accessibility]}, {EVIDENCE[t.evidence_quality]}
                  </td>
                ))}
              </tr>
            </tbody>
          </table>
        ) : (
          <p>Decision details unavailable.</p>
        )}
      </details>
      {detail && (
        <div className="evidence">
          {legs.map((v, i) => (
            <Evidence key={v.leg} v={v} t={traces[i]} />
          ))}
        </div>
      )}
    </section>
  );
}

const na = "Not available";
const measure = (name: string) => (t: Trace) => {
  const x = t.inputs.find((v) => v.name === name);
  return typeof x?.value === "number" ? x.value.toFixed(1) + " " + x.unit : na;
};
const weatherRows: [string, (v: Trace) => string][] = [
  [
    "Forecast intervals",
    (t) =>
      [
        ...new Set(
          t.inputs.map((x) =>
            x.interval_start_utc && x.interval_end_utc
              ? time(x.interval_start_utc) + " – " + time(x.interval_end_utc)
              : na,
          ),
        ),
      ].join(", ") || na,
  ],
  ["Air temperature", measure("temperature_2m")],
  ["Dew point", measure("dew_point_2m")],
  ["Precipitation in that hour", measure("precipitation")],
  ["Snowfall in that hour", measure("snowfall")],
  [
    "Road in shade",
    (t) =>
      t.solar_terrain.light === "NIGHT"
        ? "Night"
        : t.solar_terrain.shade_fraction === null
          ? na
          : Math.round(100 * t.solar_terrain.shade_fraction) + "%",
  ],
  ["Exposure rules applied", (t) => t.triggered_rule_ids.join(", ") || "None exist"],
];
