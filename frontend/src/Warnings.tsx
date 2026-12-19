// What the API warns about, leg by leg, and whether its assessment is incomplete
// (PRD 2.1.3, 13). The words restate the codes; nothing here judges the trip.
import type { AssessResponse, LegName, WarningCode } from "./contract/ww.v1.ts";
import { km } from "./format.ts";
import { reasonText } from "./reasons.ts";

const WORDS: Record<WarningCode, (distance: string) => string> = {
  OFFICIAL_BLOCK: (d) => `An official notice blocks ${d}.`,
  HIGH_EXPOSURE: (d) => `High modelled exposure on ${d}.`,
  DATA_MISSING: (d) => `Data needed for the assessment is missing on ${d}.`,
  RESTRICTION_UNRESOLVED: (d) => `A restriction on ${d} could not be resolved for your vehicle.`,
  ELEVATED_EXPOSURE: (d) => `Elevated modelled exposure on ${d}.`,
  MODERATE_EXPOSURE: (d) => `Moderate modelled exposure on ${d}.`,
  RESTRICTION_APPLIES: (d) => `An official restriction applies on ${d}.`,
  ACCESS_UNVERIFIED: (d) => `Official road access is unverified on ${d}.`,
  EXPOSURE_NOT_ASSESSED: (d) => `Winter exposure is not assessed on ${d}.`,
};
const GRADES: WarningCode[] = ["HIGH_EXPOSURE", "ELEVATED_EXPOSURE", "MODERATE_EXPOSURE"];
const LEGS: [LegName, string][] = [["OUTBOUND", "Going"], ["RETURN", "Coming back"]];

/**
 * Leaves out what the page already says: the exposure notice, and the access line when the whole trip is unverified.
 * Where exposure was not assessed, no grade of it is ever worded, whatever arrives.
 */
export function Warnings({ result }: { result: AssessResponse }) {
  const ungraded = result.exposure_assessment !== "ASSESSED";
  const shown = result.warnings.filter((w) => w.code !== "EXPOSURE_NOT_ASSESSED" && !(ungraded && GRADES.includes(w.code))
    && !(w.code === "ACCESS_UNVERIFIED" && result.access_summary === "UNKNOWN"));
  const unresolved = result.warnings.some((w) => w.code === "RESTRICTION_UNRESOLVED");
  const gaps = result.missing.length > 0 || result.warnings.some((w) => w.code === "DATA_MISSING");
  if (!gaps && !unresolved && shown.length === 0) return null;
  return (
    <section className="warnings" aria-labelledby="warnings-title">
      <h2 id="warnings-title">{gaps || unresolved ? "Assessment incomplete" : "Warnings on this trip"}</h2>
      {gaps && <p>Some of the data for this trip is missing.</p>}
      {unresolved && <p>A restriction could not be resolved for your vehicle.</p>}
      {LEGS.map(([leg, label]) => {
        const items = shown.filter((w) => w.leg === leg);
        // Each reason once, with how many stretches it affects.
        const reasons = new Map<string, number>();
        for (const m of result.missing) if (m.leg === leg) for (const r of new Set(m.reasons)) reasons.set(r, (reasons.get(r) ?? 0) + 1);
        return (items.length > 0 || reasons.size > 0) && (
          <div key={leg}>
            <p><strong>{label}</strong></p>
            <ul>
              {items.map((w) => <li key={w.code}>{WORDS[w.code](`${km(w.distance_m)} km`)}</li>)}
              {[...reasons].map(([r, count]) => <li key={r}>Missing on {count} {count === 1 ? "stretch" : "stretches"}: {reasonText(r)}.</li>)}
            </ul>
          </div>
        );
      })}
    </section>
  );
}
