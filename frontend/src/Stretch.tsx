import { Compare } from "./Compare.tsx";
import type { ExposureTier } from "./contract/ww.v1.ts";
import { Evidence } from "./Evidence.tsx";
import type { Plan } from "./useTrip.ts";
import { stretchLink } from "./navigation.ts";
import type { TripProps } from "./Journey.tsx";
import { between, timeOn, km, ACCESS, EVIDENCE } from "./format.ts";
import { TIER, assessed } from "./exposure.ts";
import { Why } from "./Why.tsx";

export type PickProps = {
  selected: string;
  ids: string[];
  onSelect: (id: string) => void;
};
type Props = TripProps & PickProps & { inputs: Plan };

function legsOf({ trip, ids, selected }: Pick<Props, "trip" | "ids" | "selected">) {
  const index = ids.indexOf(selected);
  const out = trip.outbound.traversals[index]!,
    back = trip.return.traversals.find((t) => t.segment_id === selected)!;
  return { index, out, back, legs: [out, back] };
}

/** The picked stretch: where it is, when you pass it each way, and the buttons to the next one. */
export function Inspector({ trip, context, selected, ids, onSelect, inputs, detail }: Props & { detail?: boolean }) {
  const { index, out, legs } = legsOf({ trip, ids, selected });
  const [going, coming] = legs.map((v) => v.exposure_tier) as [ExposureTier, ExposureTier];
  const chip = (tier: ExposureTier) => <i className={`t-${tier}`} aria-hidden="true" />;
  const segment = context.segments.find((s) => s.segment_id === selected);
  // The stored road keeps its words. A road found between two places is named by its map labels (E6).
  const road = segment?.section === "AREA_ROAD" ? segment.road_label ?? "unnamed road" : segment?.section === "CITY_APPROACH" ? "city road" : "NH-5";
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
    <section className="stretch inspector" aria-labelledby="stretch-title">
      <div className="legName" aria-live="polite">
        <h2 id="stretch-title">{between(context.waypoints, out.start_chainage_m, out.end_chainage_m)}</h2>
        <p className="fine">
          Stretch {index + 1} of {ids.length}, {road}, {km(out.start_chainage_m)}–
          {km(out.end_chainage_m)} km from {context.waypoints[0]!.name}
        </p>
      </div>
      <dl className="passes">
        {legs.map((v, i) => (
          <div key={v.leg}>
            <dt>{i ? "Back" : "Out"}</dt>
            <dd>{timeOn(v.passage_utc, trip.outbound.departure_utc)}</dd>
          </div>
        ))}
        <div className="grade">
          <dt>Weather level</dt>
          <dd>
            {!assessed(trip) ? (
              "Not assessed"
            ) : going === coming ? (
              <>
                {chip(going)}
                {TIER[going]} both ways
              </>
            ) : (
              <>
                {chip(going)}
                {TIER[going]} out, {chip(coming)}
                {TIER[coming].toLowerCase()} back
              </>
            )}
          </dd>
        </div>
      </dl>
      <div className="arrows step">
        {step(-1)}
        {step(1)}
        {!detail && trip.mode === "LIVE" && (
          <a className="more" href={stretchLink(selected, inputs)}>
            Stretch details
          </a>
        )}
      </div>
    </section>
  );
}

/** The weather the model gave for the picked stretch, going and coming back, and its official access each way. */
export function StretchWeather({ trip, context, selected, ids }: Omit<Props, "onSelect" | "inputs">) {
  const { out, back, legs } = legsOf({ trip, ids, selected });
  const changed = trip.segment_pairs.some((p) => p.segment_id === selected && p.access_changed);
  return (
    <div className="stretchWeather">
      {legs.some((v) => v.accessibility !== "UNKNOWN") && <ul className="legAccess">
        {legs.map((v, i) => (
          <li key={v.leg}>
            <span>{i ? "Coming back" : "Going out"}</span> official access:{" "}
            <i className={v.accessibility} aria-hidden="true" />
            {ACCESS[v.accessibility].toLowerCase()} ({EVIDENCE[v.evidence_quality]})
          </li>
        ))}
      </ul>}
      {changed && (
        <p className="caution">
          <strong>Official access differs between going and coming back here.</strong>
        </p>
      )}
      <Compare result={trip} going={out} coming={back} segment={context.segments.find((s) => s.segment_id === selected)} />
      <Why context={context} result={trip} going={out} coming={back} />
    </div>
  );
}

/** A stretch's own page: the same panel, the weather, and the evidence behind both passages. */
export function Stretch(props: Props) {
  const { trip, ids, selected } = props;
  const { legs } = legsOf({ trip, ids, selected });
  const traces = legs.map((v) => trip.traces.find((t) => t.trace_id === v.trace_id));
  return (
    <>
      <Inspector {...props} detail />
      <StretchWeather {...props} />
      <div className="evidence">
        {legs.map((v, i) => (
          <Evidence key={v.leg} v={v} t={traces[i]} graded={assessed(trip)} />
        ))}
      </div>
    </>
  );
}
