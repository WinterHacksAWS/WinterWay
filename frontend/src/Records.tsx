import { when, words, Rows } from "./Evidence.tsx";
import { between } from "./format.ts";
import type { TripProps } from "./Journey.tsx";

const kind = {
  CLOSED: "Road closed",
  RESTRICTED: "Restriction",
  OPEN: "Road reported open",
};

export function Records({
  trip,
  context,
  standalone,
}: TripProps & { standalone?: boolean }) {
  if (!trip.official_records.length && !standalone) return null;
  return (
    <section className="records">
      <h2>Official notices</h2>
      {standalone && (
        <p>
          Times are in India time.{" "}
          {trip.official_records.length === 0 &&
            "No official notices were supplied for this trip. Check the road with local authorities before you leave."}
        </p>
      )}
      <ul className="notices">
        {trip.official_records.map((r) => {
          const areas = context.segments
            .filter((s) => r.segment_ids.includes(s.segment_id))
            .map((s) =>
              between(context.waypoints, s.start_chainage_m, s.end_chainage_m),
            );
          const direction = !r.directions_stated
            ? "Direction not stated, treated as both"
            : r.directions.length > 1
              ? "Both directions"
              : "Towards " +
                context.waypoints.at(
                  r.directions[0] === "INCREASING_CHAINAGE" ? -1 : 0,
                )?.name;
          const doubts = [
            r.verification === "UNVERIFIED" && "the source is not verified",
            r.spatial_match === "UNCERTAIN" && "the exact place is uncertain",
          ]
            .filter(Boolean)
            .join("; ");
          return (
            <li key={r.record_id}>
              <h3>
                {kind[r.kind]}: {[...new Set(areas)].join(", ")}
                {r.provenance === "SIMULATED"
                  ? " (simulated, not a real notice)"
                  : r.provenance === "HISTORICAL"
                    ? " (historical)"
                    : ""}
              </h3>
              <strong>
                {trip.blocking_record_ids.includes(r.record_id)
                  ? "Blocks it"
                  : "Does not block it"}
              </strong>
              <p>{r.text}</p>
              <dl className="rows">
                <div>
                  <dt>Source</dt>
                  <dd>
                    {r.authority},{" "}
                    {r.reference.startsWith("https://") ? (
                      <a href={r.reference} rel="noreferrer">
                        {r.reference}
                      </a>
                    ) : (
                      r.reference
                    )}
                  </dd>
                </div>
                <div>
                  <dt>In force</dt>
                  <dd>
                    {when(r.start_utc)} to{" "}
                    {r.end_utc ? when(r.end_utc) : "no end given"}
                  </dd>
                </div>
                <div>
                  <dt>Direction</dt>
                  <dd>{direction}</dd>
                </div>
                <div>
                  <dt>Confirmed</dt>
                  <dd>{when(r.confirmed_utc)}</dd>
                </div>
                {doubts && (
                  <div>
                    <dt>Uncertainty</dt>
                    <dd>{doubts}</dd>
                  </div>
                )}
                {r.vehicle_applicability.map((v) => (
                  <div key={v.vehicle_class}>
                    <dt>{v.vehicle_class}</dt>
                    <dd>{v.effect.toLowerCase()}</dd>
                  </div>
                ))}
                {r.superseded_by.length > 0 && (
                  <div>
                    <dt>Replaced by</dt>
                    <dd>{r.superseded_by.join(", ")}</dd>
                  </div>
                )}
              </dl>
              <Rows
                items={[
                  ["Published", when(r.published_utc)],
                  ["Added", when(r.ingested_utc)],
                  ["Time interpretation", r.time_interpretation],
                  [
                    "Age when requested",
                    r.stale ? "Out of date" : "Under 12 hours",
                  ],
                  ["Out of date from", when(r.stale_from_utc)],
                  ["Verification", words(r.verification)],
                  ["Place match", words(r.spatial_match)],
                  ["Quality", words(r.quality)],
                  ["Source type", words(r.provenance)],
                  ["Vehicle effect", words(r.vehicle_effect)],
                  ["Record", r.record_id],
                  ["Stretch references", r.segment_ids.join(", ")],
                ]}
              />
            </li>
          );
        })}
      </ul>
    </section>
  );
}
