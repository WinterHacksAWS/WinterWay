// Both directions against the same road, so one place is at one distance across, going and coming back (PRD 5.3).
import type { ContextResponse, Leg } from "./contract/ww.v1.ts";
import { ACCESS, km, time, timeOn } from "./format.ts";

/** When a leg is at a town, read from the API's own stretch boundaries. */
function timeAt(leg: Leg, chainage: number): string | null {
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
}

export function Strips({ context, outbound, back, selected, onSelect }: Props) {
  const forward = outbound.direction === "INCREASING_CHAINAGE"; // Shimla is always on the left.
  const low = Math.min(...outbound.traversals.map((t) => t.start_chainage_m));
  const at = (chainage: number) => `${((chainage - low) / outbound.length_m) * 100}%`;
  const towns = context.waypoints.filter((w) => timeAt(outbound, w.chainage_m) && timeAt(back, w.chainage_m));
  const origin = context.waypoints[0]!.name;
  // The strips are for mouse and touch. The stretch panel and the table give the same facts to everyone.
  const strip = (leg: Leg, label: string, rightwards: boolean) => (
    <div className={rightwards ? "leg" : "leg leftwards"} aria-hidden="true">
      <span>{rightwards ? `${label} →` : `← ${label}`}</span>
      <div className="strip">
        {leg.traversals.map((t) => (
          <button
            key={t.segment_id}
            type="button"
            tabIndex={-1}
            className={t.accessibility}
            data-segment={t.segment_id}
            data-selected={t.segment_id === selected || undefined}
            title={`${label}, estimated passage ${time(t.passage_utc)}. Official access: ${ACCESS[t.accessibility].toLowerCase()}`}
            style={{ left: at(t.start_chainage_m), width: `${(t.length_m / outbound.length_m) * 100}%` }}
            onClick={() => onSelect(t.segment_id)}
          />
        ))}
      </div>
    </div>
  );
  return (
    <section className="passing" aria-labelledby="strips-title">
      <h2 id="strips-title">When you pass each town</h2>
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
      <table className="townTimes">
        <caption className="sr">Times at each town</caption>
        <thead>
          <tr>
            <th scope="col">Town</th>
            <th scope="col">km from {origin}</th>
            <th scope="col">Going</th>
            <th scope="col">Coming back</th>
          </tr>
        </thead>
        <tbody>
          {(forward ? towns : [...towns].reverse()).map((w) => (
            <tr key={w.waypoint_id}>
              <th scope="row">{w.name}</th>
              <td>{km(w.chainage_m)}</td>
              <td>{timeOn(timeAt(outbound, w.chainage_m)!, outbound.departure_utc)}</td>
              <td>{timeOn(timeAt(back, w.chainage_m)!, outbound.departure_utc)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <AccessKey />
      <p className="fine">Colours show official road access only, not snow or ice.</p>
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
