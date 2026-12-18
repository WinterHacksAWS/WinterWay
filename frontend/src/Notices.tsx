// Every official notice on this trip, in full, whether or not it blocks (PRD 9.1, 13).
import type { AssessResponse, ContextResponse, OfficialRecord } from "./contract/ww.v1.ts";
import { between, day, time } from "./format.ts";

const KIND = { CLOSED: "Road closed", RESTRICTED: "Restriction", OPEN: "Road reported open" };
const QUALITY = {
  FRESH: "Confirmed in the last 12 hours", STALE: "Last confirmed 12 hours ago or more",
  CONTESTED: "Other official notices disagree", INSUFFICIENT: "Not enough to rely on",
};
const EFFECT = { BLOCKS: "not allowed", PERMITS: "allowed", UNRESOLVED: "unclear" };
const when = (utc: string) => `${day(utc)}, ${time(utc)}`;

function directions(record: OfficialRecord, first: string, last: string): string {
  if (!record.directions_stated) return "Direction not stated, so treated as both";
  if (record.directions.length > 1) return "Both directions";
  return record.directions[0] === "INCREASING_CHAINAGE" ? `Towards ${last}` : `Towards ${first}`;
}

export function Notices({ context, result }: { context: ContextResponse; result: AssessResponse }) {
  if (result.official_records.length === 0) return null;
  const places = (record: OfficialRecord) => [...new Set(context.segments
    .filter((s) => record.segment_ids.includes(s.segment_id))
    .map((s) => between(context.waypoints, s.start_chainage_m, s.end_chainage_m)))].join(", ");
  return (
    <section aria-labelledby="notices-title">
      <h2 id="notices-title">Official notices</h2>
      <ul className="notices">
        {result.official_records.map((r) => (
          <li key={r.record_id}>
            <h3>
              {KIND[r.kind]}: {places(r)}
              {r.provenance !== "REAL" && ` (${r.provenance === "SIMULATED" ? "simulated, not a real notice" : "historical"})`}
            </h3>
            <p>{r.text}</p>
            <dl>
              <div><dt>Effect on this trip</dt><dd>{result.blocking_record_ids.includes(r.record_id) ? "Blocks it" : "Does not block it"}</dd></div>
              <div><dt>Source</dt><dd>{r.authority}, {/^https:\/\//.test(r.reference) ? <a href={r.reference} rel="noreferrer">{r.reference}</a> : r.reference}</dd></div>
              <div><dt>In force</dt><dd>{when(r.start_utc)} to {r.end_utc ? when(r.end_utc) : "no end given"}</dd></div>
              <div><dt>Last confirmed</dt><dd>{when(r.confirmed_utc)}. {QUALITY[r.quality]}</dd></div>
              <div><dt>Direction</dt><dd>{directions(r, context.waypoints[0]!.name, context.waypoints.at(-1)!.name)}</dd></div>
              {r.vehicle_applicability.length > 0 && (
                <div><dt>Vehicles</dt><dd>{r.vehicle_applicability.map((v) => `${v.vehicle_class}: ${EFFECT[v.effect]}`).join("; ")}</dd></div>
              )}
              {(r.verification === "UNVERIFIED" || r.spatial_match === "UNCERTAIN") && (
                <div><dt>Doubts</dt><dd>{[r.verification === "UNVERIFIED" && "the source is not verified", r.spatial_match === "UNCERTAIN" && "the exact place is uncertain"].filter(Boolean).join("; ")}</dd></div>
              )}
              {r.superseded_by.length > 0 && <div><dt>Replaced by</dt><dd>{r.superseded_by.join(", ")}</dd></div>}
            </dl>
          </li>
        ))}
      </ul>
    </section>
  );
}
