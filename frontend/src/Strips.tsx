// Both directions against the same road, so one place is at one distance across, going and coming back (PRD 5.3).
import type { ContextResponse, ExposureTier, Leg } from "./contract/ww.v1.ts";
import { TIER } from "./exposure.ts";
import { ACCESS, time } from "./format.ts";

/** When a leg is at a town, read from the API's own stretch boundaries. */
export function timeAt(leg: Leg, chainage: number): string | null {
  for (const t of leg.traversals) {
    const [entry, exit] =
      t.direction === "INCREASING_CHAINAGE" ? [t.start_chainage_m, t.end_chainage_m] : [t.end_chainage_m, t.start_chainage_m];
    if (entry === chainage) return t.entry_utc;
    if (exit === chainage) return t.exit_utc;
  }
  return null;
}

interface Props {
  context: ContextResponse;
  outbound: Leg;
  back: Leg;
  selected: string;
  onSelect: (id: string) => void;
  /** Official access, or the API's winter exposure grade when the trip was assessed. Never both in one colour. */
  show?: "access" | "exposure";
}

const WORDS = {
  access: {
    title: "Official access along the road",
    note: "Colours show official road access only, not snow or ice.",
  },
  exposure: {
    title: "Winter exposure along the road",
    note: "Colours show the modelled winter exposure when you pass each stretch, from the forecast. They say nothing about official access.",
  },
};

export function Strips({ context, outbound, back, selected, onSelect, show = "access" }: Props) {
  const forward = outbound.direction === "INCREASING_CHAINAGE"; // The road's first place is always on the left.
  const low = Math.min(...outbound.traversals.map((t) => t.start_chainage_m));
  const at = (chainage: number) => `${((chainage - low) / outbound.length_m) * 100}%`;
  const towns = context.waypoints.filter((w) => timeAt(outbound, w.chainage_m) && timeAt(back, w.chainage_m));
  const origin = context.waypoints[0]!.name;
  const graded = show === "exposure";
  // The strips are for mouse and touch. The stretch panel and the itinerary give the same facts to everyone.
  const strip = (leg: Leg, label: string, rightwards: boolean) => (
    <div className={rightwards ? "leg" : "leg leftwards"} aria-hidden="true">
      <span>{rightwards ? `${label} →` : `← ${label}`}</span>
      <div className="strip">
        {leg.traversals.map((t) => (
          <button
            key={t.segment_id}
            type="button"
            tabIndex={-1}
            className={graded ? `t-${t.exposure_tier}` : t.accessibility}
            data-segment={t.segment_id}
            data-selected={t.segment_id === selected || undefined}
            title={`${label}, estimated passage ${time(t.passage_utc)}. ${
              graded ? `Winter exposure: ${TIER[t.exposure_tier].toLowerCase()}` : `Official access: ${ACCESS[t.accessibility].toLowerCase()}`
            }`}
            style={{ left: at(t.start_chainage_m), width: `${(t.length_m / outbound.length_m) * 100}%` }}
            onClick={() => onSelect(t.segment_id)}
          />
        ))}
      </div>
    </div>
  );
  return (
    <section className="passing" aria-labelledby={`${show}-strips-title`}>
      <h2 id={`${show}-strips-title`}>{WORDS[show].title}</h2>
      <div className="strips">
        {strip(outbound, "Going", forward)}
        {strip(back, "Coming back", !forward)}
        <div className="axis" aria-hidden="true">
          {towns.map((w) => (
            <span key={w.waypoint_id} style={{ left: at(w.chainage_m) }}>
              {w.name}
            </span>
          ))}
        </div>
        <p className="fine">Distance along the road from {origin}, left to right.</p>
      </div>
      {graded ? <TierKey /> : <AccessKey />}
      <p className="fine">{WORDS[show].note}</p>
    </section>
  );
}

export function AccessKey({ label = "Official road access colours" }: { label?: string }) {
  return (
    <ul className="key" aria-label={label}>
      {(["UNKNOWN", "OPEN", "RESTRICTED", "CLOSED"] as const).map((a) => (
        <li key={a}>
          <i className={a} />
          {ACCESS[a]}
        </li>
      ))}
    </ul>
  );
}

/** The grades the API can give. "Unknown" is missing data, never a grade. */
export function TierKey({ label = "Winter exposure colours" }: { label?: string }) {
  return (
    <ul className="key" aria-label={label}>
      {(["LOW", "MODERATE", "ELEVATED", "HIGH", "UNKNOWN"] as ExposureTier[]).map((t) => (
        <li key={t}>
          <i className={`t-${t}`} />
          {t === "UNKNOWN" ? "Data missing" : TIER[t]}
        </li>
      ))}
    </ul>
  );
}
