import type { Trace, Traversal } from "./contract/ww.v1.ts";
import { ACCESS, EVIDENCE, day, time } from "./format.ts";
import { TIER } from "./exposure.ts";

const na = "Not available";
export const when = (utc?: string | null) => (utc ? day(utc) + ", " + time(utc) : na);
export const words = (s: string) => s.replaceAll("_", " ").toLowerCase();
export const measurement = (x: number | null | undefined, unit: string) =>
  x == null ? na : Number(x.toFixed(1)) + " " + unit;
const share = (x: number | null) => (x === null ? na : Math.round(x * 100) + "%");
export function Rows({ items }: { items: [string, string][] }) {
  return (
    <dl className="rows">
      {items.map(([k, v], i) => (
        <div key={i}>
          <dt>{k}</dt>
          <dd>{v}</dd>
        </div>
      ))}
    </dl>
  );
}
export function Evidence({ v, t, graded = false }: { v: Traversal; t: Trace | undefined; graded?: boolean }) {
  const h = t?.solar_terrain,
    p = t?.source_point;
  return (
    <section>
      {t && h && p ? (
        <details>
          <summary>Technical record, {v.leg === "OUTBOUND" ? "going" : "coming back"}</summary>
          <Rows
        items={[
          ["Enter", when(v.entry_utc)],
          ["Estimated passage", when(v.passage_utc)],
          ["Exit", when(v.exit_utc)],
          ["Official access", ACCESS[v.accessibility]],
          ["Evidence", EVIDENCE[v.evidence_quality]],
          ["Restriction references", v.restrictions.join(", ") || "None listed"],
          ["Weather", words(v.freshness)],
          ["Weather time", when(v.data_timestamp)],
          ["Basis", words(v.source_basis)],
          ["Origin", words(v.provenance)],
        ]}
      />
          <Rows
            items={[
              ["Trace", t.trace_id],
              ["Weather level", graded ? TIER[v.exposure_tier] : "Not assessed"],
              ["Data set", t.context_id],
              ["Stretch", t.segment_id],
              ["Direction", words(t.direction)],
              ["Weather point", p.weather_point_id ?? na],
              ["Grid longitude, latitude", p.grid_lon_lat?.map((x) => x.toFixed(3)).join(", ") ?? na],
              ["Weather grid height", measurement(p.provider_height_m, "m")],
              ["Road height", measurement(p.road_height_m, "m")],
              ["Height difference", measurement(p.height_difference_m, "m")],
              ["Light on the road", words(h.light)],
              ["Sun altitude", measurement(h.sun_altitude_deg, "°")],
              ["Sun bearing", measurement(h.sun_azimuth_deg, "°")],
              ["Maximum altitude", measurement(h.maximum_sun_altitude_deg, "°")],
              ["In shade", share(h.shade_fraction)],
              ["Recent shade", share(h.recent_shade_fraction)],
              ["Daylight length", measurement(h.daylight_length_m, "m")],
              ["Usable samples", String(h.samples_valid ?? na)],
              ["Total samples", String(h.samples_total ?? na)],
              ["Patched terrain", share(h.weak_terrain_fraction)],
              ["Tunnel length excluded", measurement(h.excluded_tunnel_length_m, "m")],
              ["Terrain version", h.terrain_version ?? na],
              ["Shade method", h.shade_config_version ?? na],
              ["Notices", t.evidence_record_ids.join(", ") || "None listed"],
              ["Rules used", t.triggered_rule_ids.join(", ") || "None"],
              ["Rules omitted", t.omitted_rules.join(", ") || "None"],
              ["Factors", v.contributing_factors.map(words).join(", ") || "None listed"],
              ["Missing inputs", t.missing.map(words).join(", ") || "None listed"],
            ]}
          />
          {t.inputs.map((x) => (
            <Rows
              key={x.name}
              items={[
                [
                  (
                    { temperature_2m: "Air temperature", dew_point_2m: "Dew point" } as Record<
                      string,
                      string
                    >
                  )[x.name] ?? words(x.name),
                  x.value === null ? na : (typeof x.value === "number" ? Number(x.value.toFixed(1)) : x.value) + " " + (x.unit ?? ""),
                ],
                ["From", when(x.interval_start_utc)],
                ["To", when(x.interval_end_utc)],
                ...(x.absence_reason
                  ? [["Unavailable because", words(x.absence_reason)] as [string, string]]
                  : []),
              ]}
            />
          ))}
          {t.evidence_freshness.map((e) => (
            <p key={e.record_id}>
              {e.record_id} was {e.stale_at_request ? "out of date" : "recent"} when requested and{" "}
              {e.stale_at_entry ? "out of date" : "recent"} at entry.
            </p>
          ))}
          {t.threshold_tests.map((x, i) => (
            <p key={i}>
              {x.rule_id} {words(x.input)} {x.value === null ? na : Number(x.value.toFixed(1))} {x.operator} {x.threshold} {x.unit} (
              {x.met === null ? (x.absence_reason ?? na) : x.met ? "met" : "not met"})
            </p>
          ))}
          {[...h.absent_values, ...p.absent_values].map((x, i) => (
            <p key={i}>
              {words(x.field)} — {words(x.reason)}. {x.detail}
            </p>
          ))}
        </details>
      ) : (
        <p>Decision details unavailable.</p>
      )}
    </section>
  );
}
