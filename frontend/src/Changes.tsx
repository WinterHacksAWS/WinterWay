// What happens if plans change (PRD 8.3 to 8.5): leaving home later, leaving the destination 15 minutes late, and a
// shorter stay. The API runs every one of these checks on the same forecast; this only puts its answers in words.
import type { AssessResponse, ContextResponse, StayOption } from "./contract/ww.v1.ts";
import { ADJUSTMENT, STATUS, both, distances, jrmText, leaveAndBack } from "./exposure.ts";
import { duration, timeOn } from "./format.ts";

interface Props {
  trip: AssessResponse;
  context: ContextResponse;
  /** Makes a tested stay the plan. Only the traveller's click does this (PRD 2.1). */
  onStay?: (minutes: number) => void;
  /** The stay before "Use this plan", to go back to. */
  restore?: { stay: number; act: () => void } | null;
}

export function Changes({ trip, context, onStay, restore }: Props) {
  if (trip.exposure_assessment !== "ASSESSED" || !trip.jrm) return null;
  const start = trip.outbound.departure_utc;
  const to = context.waypoints.find((w) => w.waypoint_id === trip.normalized_inputs.destination_waypoint_id)?.name ?? "your destination";
  const late = trip.overrun_result, change = trip.adjustment;
  const longest = Math.max(...trip.jrm.tested_offsets_min);
  const option = (o: StayOption, note: string) => (
    <div className="option">
      <p>
        <strong>Stay {duration(o.stay_minutes)}</strong>, {o.stay_reduction_min} min less. {leaveAndBack(to, o.return_departure_utc, o.home_arrival_utc, start)}.
      </p>
      <p>{STATUS[o.status]}. {distances(both(o.distance_by_tier_m))}. {note}</p>
      {onStay && (
        <button type="button" onClick={() => onStay(o.stay_minutes)}>
          Use this plan
        </button>
      )}
    </div>
  );
  return (
    <section className="changes" aria-labelledby="changes-title">
      <h2 id="changes-title">If your plans change</h2>
      <h3>Leaving home later</h3>
      <p>{jrmText(trip.jrm)}</p>
      {context.route_summary?.facts.high_road && (
        <p className="caution">
          <strong>These checks use the forecast only.</strong> They don't know whether the high part of this road is open.
        </p>
      )}
      <table className="delays">
        <caption className="sr">The whole trip checked again when you leave later</caption>
        <thead>
          <tr>
            <th scope="col">Leave</th>
            <th scope="col">Back</th>
            <th scope="col">Result</th>
          </tr>
        </thead>
        <tbody>
          {trip.delay_cases.map((c) => (
            <tr key={c.delay_min}>
              <th scope="row">
                {timeOn(c.effective_departure_utc, start)} <small>{c.delay_min ? `${c.delay_min} min later` : "as planned"}</small>
              </th>
              <td>{timeOn(c.home_arrival_utc, start)}</td>
              <td>
                {STATUS[c.status]}
                <small>{distances(both(c.distance_by_tier_m))}</small>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="fine">
        This is the trip's Journey Resilience Margin: {longest > 0 ? `later starts tested every 15 minutes up to ${duration(longest)}` : "no later start could be tested"}, at the
        steady {trip.pace_kmh} km/h of every estimate here. It is not a measured driving buffer.
      </p>
      {late && (
        <>
          <h3>Leaving {to} 15 minutes late</h3>
          <p>
            {STATUS[late.status]}. Back at {timeOn(late.home_arrival_utc, start)}. On the way back:{" "}
            {distances(late.return_distance_by_tier_m).replace(/^./, (c) => c.toLowerCase())}.
          </p>
          <p className="fine">Only the way back moves. The way there stays as planned.</p>
        </>
      )}
      {change && (
        <>
          <h3>Length of your stay</h3>
          <p>{ADJUSTMENT[change.state]}</p>
          {change.state === "CHANGE_FOUND" && change.candidate && option(change.candidate,
            change.overrun_result ? `If you then leave ${to} 15 minutes late: ${STATUS[change.overrun_result.status].toLowerCase()}.` : "")}
          {change.state === "CHANGE_FOUND" && change.earlier_option && option(change.earlier_option, "Also passed the 15-minute overrun test.")}
          {change.tested_stays.length > 0 && change.state !== "CHANGE_FOUND" && (
            <p className="fine">Stays tested: {change.tested_stays.map((s) => duration(s.stay_minutes)).join(", ")}.</p>
          )}
          {restore && (
            <button type="button" onClick={restore.act}>
              Restore original stay ({duration(restore.stay)})
            </button>
          )}
        </>
      )}
    </section>
  );
}
