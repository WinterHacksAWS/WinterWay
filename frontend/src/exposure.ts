// Words for what the API decided about winter exposure (PRD 13). The API grades every stretch, finds the
// ranges and runs every check; this file only says the results in the traveller's language.
import type {
  Accessibility,
  AdjustmentState,
  AssessResponse,
  ExposureTier,
  Jrm,
  LegDistances,
  RouteFacts,
  TierDistances,
  TierRange,
  TripStatus,
  Waypoint,
} from "./contract/ww.v1.ts";
import { duration, km, timeOn } from "./format.ts";

export const TIER: Record<ExposureTier, string> = {
  LOW: "Low", MODERATE: "Medium", ELEVATED: "Medium-high", HIGH: "High", UNKNOWN: "No data",
};
/** Raising tiers, strongest first. LOW is not a warning and UNKNOWN is missing data, never a grade. */
const WARNING_TIERS = ["HIGH", "ELEVATED", "MODERATE"] as const;

export const assessed = (trip: Pick<AssessResponse, "exposure_assessment">) => trip.exposure_assessment === "ASSESSED";

/** A stretch's grade in words. Nothing is graded where exposure was not assessed. */
export const tierWords = (trip: Pick<AssessResponse, "exposure_assessment">, tier: ExposureTier) =>
  assessed(trip) ? TIER[tier] : "Not assessed";

/**
 * What the rules assess and what they don't, in their own words. The API lists the rules' limits first among a
 * trip's source limitations (pinned by tests/test_c1_snowfall_prototype.py).
 */
export function exposureBasis(trip: AssessResponse): string | null {
  return assessed(trip) ? (trip.source_limitations[0] ?? null) : null;
}

export const STATUS: Record<TripStatus, string> = {
  NOT_ADVISABLE_OFFICIAL: "Blocked by an official notice",
  HIGH_EXPOSURE: "High weather level",
  INSUFFICIENT_DATA: "Assessment incomplete",
  MODEL_CHECKS_PASS_ACCESS_VERIFIED: "Passes the weather checks",
  MODEL_CHECKS_PASS_ACCESS_UNVERIFIED: "Passes the weather checks",
};
/** The whole trip's level, from the API's ranges: a known High first, then missing data, then the strongest grade. */
export function tripLevel(trip: Pick<AssessResponse, "contiguous_ranges" | "complete">): ExposureTier {
  const has = (t: ExposureTier) => trip.contiguous_ranges.some((r) => r.tier === t);
  return has("HIGH") ? "HIGH" : !trip.complete ? "UNKNOWN" : has("ELEVATED") ? "ELEVATED" : has("MODERATE") ? "MODERATE" : "LOW";
}

/** A leg's level from the API's distances: a known High first, then missing data, then the strongest grade. */
export const levelOf = (d: TierDistances): ExposureTier =>
  (["HIGH", "UNKNOWN", "ELEVATED", "MODERATE"] as const).find((t) => d[t] > 0) ?? "LOW";

/** Why a check stopped passing, as the end of a sentence. */
const CAUSE: Record<TripStatus, string> = {
  NOT_ADVISABLE_OFFICIAL: "an official notice blocks the trip",
  HIGH_EXPOSURE: "high weather level",
  INSUFFICIENT_DATA: "data needed for the assessment is missing",
  MODEL_CHECKS_PASS_ACCESS_VERIFIED: "",
  MODEL_CHECKS_PASS_ACCESS_UNVERIFIED: "",
};
const ACCESS_LINE: Record<Accessibility, string> = {
  UNKNOWN: "No official closure notices",
  OPEN: "Officially reported open",
  RESTRICTED: "Official restriction applies",
  CLOSED: "Official closure applies",
};

/** "between Kufri and Theog": the towns either side of a range of road. */
export function span(waypoints: Waypoint[], a: number, b: number): string {
  const [low, high] = a < b ? [a, b] : [b, a];
  const before = waypoints.findLast((w) => w.chainage_m <= low)?.name;
  const after = waypoints.find((w) => w.chainage_m >= high)?.name;
  return before && after && before !== after ? `between ${before} and ${after}` : before || after ? `near ${before ?? after}` : "";
}

/** "3.2 km between Kufri and Theog coming back, passed 3:10 pm to 3:40 pm". */
export function rangeText(r: TierRange, waypoints: Waypoint[], start: string): string {
  const passed = r.first_passage_utc === r.last_passage_utc
    ? `passed about ${timeOn(r.first_passage_utc, start)}`
    : `passed ${timeOn(r.first_passage_utc, start)} to ${timeOn(r.last_passage_utc, start)}`;
  const place = span(waypoints, r.start_chainage_m, r.end_chainage_m);
  return `${km(r.length_m)} km${place && ` ${place}`} ${r.leg === "OUTBOUND" ? "going" : "coming back"}, ${passed}`;
}

// The packaged rules, strongest first, as the end of a sentence (config/c1_ruleset.json). An unknown rule says nothing.
const REASON: [string, string][] = [
  ["C1-FREEZING-PRECIPITATION", "freezing air with 1 mm or more of snow or rain in an hour"],
  ["C1-SNOWFALL-FORECAST", "snowfall forecast"],
  ["C1-FREEZING-AIR", "freezing air"],
];
/** Why the API gave a range its level: the rules that fired on its stretches. */
export function reason(r: TierRange, trip: Pick<AssessResponse, "traces">): string {
  const ids = new Set(r.segment_ids);
  const fired = new Set(trip.traces.filter((t) => t.leg === r.leg && ids.has(t.segment_id)).flatMap((t) => t.triggered_rule_ids));
  const said = REASON.filter(([id]) => fired.has(id)).map(([, words]) => words);
  // Freezing air is already in the strongest reason.
  return said.filter((w, i) => !(i > 0 && said[0]!.startsWith("freezing air") && w === "freezing air")).join(" and ");
}

const where = (ranges: TierRange[]) => {
  const legs = new Set(ranges.map((r) => r.leg));
  return legs.size > 1 ? "both ways" : legs.has("OUTBOUND") ? "on the way there" : "on the way back";
};

export type Tone = "low" | "caution" | "moderate" | "elevated" | "high" | "incomplete" | "block";
export interface Headline {
  title: string;
  access: string;
  detail: string;
  tone: Tone;
  /** The owner's high-road notice (AD-6), or null. It leads, because the forecast can't tell whether a pass is open. */
  note: string | null;
}

/** What every grade leaves out, in a traveller's words. The rules' own text is one tap away (exposureBasis). */
export const NOT_CHECKED = "Ice, snow already on the road and closures are not checked.";

/** Plain facts from the API's own traces: how much of the drive is in the dark, and the coldest air on the way. */
export function onTheWay(trip: AssessResponse, waypoints: Waypoint[]): string {
  const traces = new Map(trip.traces.map((t) => [t.trace_id, t]));
  let dark = 0;
  let coldest: { value: number; at: string; place: string } | null = null;
  for (const v of [...trip.outbound.traversals, ...trip.return.traversals]) {
    const trace = traces.get(v.trace_id);
    if (trace?.solar_terrain.light === "NIGHT") dark += v.length_m;
    const air = trace?.inputs.find((i) => i.name === "temperature_2m")?.value;
    if (typeof air === "number" && (!coldest || air < coldest.value)) {
      const middle = (v.start_chainage_m + v.end_chainage_m) / 2;
      const near = waypoints.reduce<Waypoint | null>((best, w) =>
        !best || Math.abs(w.chainage_m - middle) < Math.abs(best.chainage_m - middle) ? w : best, null);
      coldest = { value: air, at: v.passage_utc, place: near?.name ?? "the road" };
    }
  }
  const said = [];
  if (dark > 0) said.push(`${km(dark)} km of the drive is in the dark.`);
  if (coldest) said.push(`Coldest air on the way: ${coldest.value.toFixed(1)} °C near ${coldest.place}, ${timeOn(coldest.at, trip.outbound.departure_utc)}.`);
  return said.join(" ");
}

/**
 * The leading outcome of an assessed trip (PRD 13's table), from the API's status, ranges and distances. An assessed
 * answer always carries its distances and checks (the contract requires them); without them it throws, so the
 * surrounding Guard shows no trip rather than a half-graded one.
 */
export function headline(trip: AssessResponse, waypoints: Waypoint[], facts?: RouteFacts | null): Headline {
  const note = facts?.high_road ? facts.high_road_notice : null;
  return { ...outcome(trip, waypoints, note !== null), note };
}

function outcome(trip: AssessResponse, waypoints: Waypoint[], highRoad: boolean): Omit<Headline, "note"> {
  if (!trip.distance_by_tier_m || !trip.jrm || !trip.overrun_result || !trip.adjustment)
    throw new Error("an assessed result came without its distances or its checks");
  const access = trip.mode === "HISTORICAL_REPLAY" && trip.access_summary === "UNKNOWN" ? "Road access isn't part of this example" : ACCESS_LINE[trip.access_summary];
  if (trip.status === "NOT_ADVISABLE_OFFICIAL")
    return { title: "Official restriction applies", access, tone: "block",
      detail: "The notice, who issued it and the road it covers are below. No model result overrides it." };
  const strongest = WARNING_TIERS.find((t) => trip.contiguous_ranges.some((r) => r.tier === t));
  const warned = trip.contiguous_ranges.filter((r) => r.tier === strongest);
  const listed = warned.slice(0, 2).map((r) => {
    const why = reason(r, trip);
    return rangeText(r, waypoints, trip.outbound.departure_utc) + (why && `: ${why}`);
  }).join("; ")
    + (warned.length > 2 ? `; and ${warned.length - 2} more` : "");
  if (strongest === "HIGH") return { title: `High weather level ${where(warned)}`, access, tone: "high", detail: `${listed}.` };
  if (!trip.complete) {
    const missing = both(trip.distance_by_tier_m).UNKNOWN;
    const known = strongest ? ` ${TIER[strongest]} weather level ${where(warned)}: ${listed}.` : "";
    // The usual reason: the trip runs past the last forecast hour. Then say what to do about it.
    const past = trip.missing.length > 0 && trip.missing.every((m) => m.reasons.every((r) => r.startsWith("OUTSIDE_DATA_COVERAGE")));
    return { title: past ? "This trip runs past the forecast" : "Assessment incomplete", access, tone: "incomplete",
      detail: past ? `There is no forecast yet for ${km(missing)} km of it. Choose an earlier day or hour.${known}`
        : `Data needed for the assessment is missing on ${km(missing)} km of the trip.${known}` };
  }
  if (strongest)
    return { title: `${TIER[strongest]} weather level ${where(warned)}`, access, tone: strongest.toLowerCase() as Tone, detail: `${listed}.` };
  // The forecast has nothing to warn about, but on a high road that must not look like a good answer.
  return {
    title: highRoad ? "High road: ask if it is open" : "Low weather level both ways", access, tone: highRoad ? "caution" : "low",
    detail: ["No snowfall or freezing air is forecast for the hours you drive.", onTheWay(trip, waypoints)].filter(Boolean).join(" "),
  };
}

/** The same outcome in one line, where each stretch is listed below it. */
export function shortDetail(trip: AssessResponse): string | null {
  if (!trip.complete || trip.status === "NOT_ADVISABLE_OFFICIAL") return null;
  const strongest = WARNING_TIERS.find((t) => trip.contiguous_ranges.some((r) => r.tier === t));
  if (!strongest) return null;
  const warned = trip.contiguous_ranges.filter((r) => r.tier === strongest);
  const why = [...new Set(warned.map((r) => reason(r, trip)).filter(Boolean))].sort((a, b) => b.length - a.length)[0] ?? "";
  const length = km(warned.reduce((sum, r) => sum + r.length_m, 0));
  return `${length} km of the drive, there and back: ${why || "see below"}.`;
}

/** Both legs' distances added up, tier by tier. */
export function both(d: LegDistances): TierDistances {
  const out = { ...d.outbound };
  for (const t of Object.keys(out) as ExposureTier[]) out[t] += d.return[t];
  return out;
}

/** "Medium on 3.2 km, no data on 1.0 km", or "Low all the way". */
export function distances(d: TierDistances): string {
  const parts = ([...WARNING_TIERS, "UNKNOWN"] as const).filter((t) => d[t] > 0).map((t) => `${TIER[t].toLowerCase()} on ${km(d[t])} km`);
  return parts.length ? parts.join(", ").replace(/^./, (c) => c.toUpperCase()) : "Low all the way";
}

/** The Journey Resilience Margin, said in words before it is named (PRD 13). */
export function jrmText(j: Jrm): string {
  const cause = j.limiting_status ? CAUSE[j.limiting_status] : "";
  switch (j.state) {
    case "CAPPED":
      return `Leaving home up to ${duration(j.margin_min ?? 0)} later still passes the model checks. Later starts were tested every 15 minutes up to that limit.`;
    case "LIMITED":
      return `Leaving home up to ${duration(j.margin_min ?? 0)} later still passes the model checks. ${duration(j.limiting_offset_min ?? 0)} later it doesn't${cause && `: ${cause}`}.`;
    case "ZERO_SLACK":
      return `Leaving home even 15 minutes later no longer passes the model checks${cause && `: ${cause}`}.`;
    case "INFEASIBLE_AT_BASELINE":
      return "The trip as planned doesn't pass the model checks, so no later start is offered as a margin.";
    case "INSUFFICIENT_DATA":
      return j.observed_lower_bound_min === null
        ? "The data can't tell how much later you could leave: some of it is missing for the trip as planned."
        : j.observed_lower_bound_min === 0
          ? "The trip passes as planned, but the forecast doesn't reach far enough to test a later start."
          : `Starts up to ${duration(j.observed_lower_bound_min)} later passed, then the data ran out, so no margin is claimed.`;
  }
}

export const ADJUSTMENT: Record<AdjustmentState, string> = {
  KEEP_PLAN: "Your planned stay passes the model checks, so no shorter stay is suggested.",
  CHANGE_FOUND: "A shorter stay passes the model checks.",
  OUTBOUND_UNRESOLVED: "The way there doesn't pass the model checks or is incomplete, so a shorter stay can't help.",
  OFFICIAL_BLOCK: "An official notice blocks this trip, so no change of stay is suggested.",
  MINIMUM_REQUIRED: "To compare shorter stays, WinterWay needs the shortest stay you would accept.",
  NO_GRID_POINT: "No 15-minute step fits between your stay and the shortest stay you would accept.",
  NO_PASSING_TIME_FOUND: "No tested stay met the model checks.",
  INSUFFICIENT_DATA: "Data is missing, so no shorter stay can be suggested.",
};

/** "Leave Narkanda at 1:15 pm, back at 4:05 pm". */
export const leaveAndBack = (to: string, leave: string, home: string, start: string) =>
  `Leave ${to} at ${timeOn(leave, start)}, back at ${timeOn(home, start)}`;
