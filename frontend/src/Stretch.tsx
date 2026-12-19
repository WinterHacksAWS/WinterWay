import { Compare } from "./Compare.tsx";
import { Evidence } from "./Evidence.tsx";
import type { Plan } from "./useTrip.ts";
import { stretchLink } from "./navigation.ts";
import type { TripProps } from "./Journey.tsx";
import { between, timeOn, km, ACCESS, EVIDENCE } from "./format.ts";
import { Why } from "./Why.tsx";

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
  const changed = trip.segment_pairs.some((p) => p.segment_id === selected && p.access_changed);
  const step = (n: number) => {
    const target = ids[index + n];
    return (
      // aria-disabled, not disabled: a disabled button would drop the keyboard focus at either end of the road.
      <button
        type="button"
        aria-label={n === 1 ? "Next stretch" : "Previous stretch"}
        aria-disabled={!target}
        onClick={() => target && onSelect(target)}
      >
        <svg viewBox="0 0 20 20" aria-hidden="true">
          <path d={n === 1 ? "M7 4l6 6-6 6" : "M13 4l-6 6 6 6"} />
        </svg>
      </button>
    );
  };
  return (
    <section className="stretch" aria-labelledby="stretch-title">
      <div className="stretchHead">
        <div aria-live="polite">
          <h2 id="stretch-title">{between(context.waypoints, out.start_chainage_m, out.end_chainage_m)}</h2>
          <p className="fine">
            Stretch {index + 1} of {ids.length}, {city ? "city road" : "NH-5"},{" "}
            {km(out.start_chainage_m)}–{km(out.end_chainage_m)} km from {context.waypoints[0]!.name}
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
            <dd>{timeOn(v.passage_utc, trip.outbound.departure_utc)}</dd>
            <dd aria-hidden="true" className="track">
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
      <ul className="legAccess">
        {legs.map((v, i) => (
          <li key={v.leg}>
            <span>{i ? "Coming back" : "Going out"}</span> official access:{" "}
            <i className={v.accessibility} aria-hidden="true" />
            {ACCESS[v.accessibility].toLowerCase()} ({EVIDENCE[v.evidence_quality]})
          </li>
        ))}
      </ul>
      {changed && (
        <p className="caution">
          <strong>Official access differs between going and coming back here.</strong>
        </p>
      )}
      {!detail && (
        <a className="more" href={stretchLink(selected, inputs)}>
          Stretch details
        </a>
      )}
      <Compare result={trip} going={out} coming={back} />
      <Why context={context} result={trip} going={out} coming={back} open={detail} />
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
