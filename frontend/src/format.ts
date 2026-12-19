// Wording for times, distances and official access. Nothing here judges a trip.
import type { Accessibility, EvidenceQuality, Waypoint } from "./contract/ww.v1.ts";

const india = (options: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat("en-IN", { timeZone: "Asia/Kolkata", ...options });
const TIME = india({ hour: "numeric", minute: "2-digit", hour12: true });
const DAY = india({ weekday: "short", day: "numeric", month: "short" });

/** The time never breaks from its am or pm at the end of a line. */
export const time = (utc: string) => TIME.format(new Date(utc)).replace(/\s/g, "\u00a0");
export const day = (utc: string) => DAY.format(new Date(utc));
/** The time, with its date when that is not the day the trip starts in India (PRD 4). */
export const timeOn = (utc: string, start: string) => (day(utc) === day(start) ? time(utc) : `${time(utc)}, ${day(utc)}`);
/** A calendar date such as 2026-12-19, read as a day in India. */
export const dateLabel = (date: string) => day(`${date}T12:00:00+05:30`);
export const km = (metres: number) => (metres / 1000).toFixed(1);

export function duration(minutes: number): string {
  const hours = Math.floor(minutes / 60), rest = minutes % 60;
  return [hours && `${hours} h`, (rest || !hours) && `${rest} min`].filter(Boolean).join(" ");
}

export const ACCESS: Record<Accessibility, string> = {
  UNKNOWN: "Unverified", OPEN: "Reported open", RESTRICTED: "Restricted", CLOSED: "Closed",
};
export const EVIDENCE: Record<EvidenceQuality, string> = {
  FRESH: "recent official notice", STALE: "official notice is 12 hours old or more",
  CONTESTED: "official notices disagree", INSUFFICIENT: "no usable official notice",
};

/** "Kufri to Fagu", for a stretch of road between two towns. */
export function between(waypoints: Waypoint[], start_m: number, end_m: number): string {
  const middle = (start_m + end_m) / 2;
  const before = waypoints.findLast((w) => w.chainage_m <= middle), after = waypoints.find((w) => w.chainage_m > middle);
  return [before?.name, after?.name].filter(Boolean).join(" to ");
}
