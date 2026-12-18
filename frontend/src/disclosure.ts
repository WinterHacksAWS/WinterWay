// Owner condition of 18 December 2026: any public view of journey results must
// prominently display the exposure-not-assessed disclosure. Every result view
// must take its banner text from here; a view that cannot show it must not
// show the results.
import type { AssessResponse, ContextResponse } from "./contract/ww.v1.ts";

type WithExposure = Pick<AssessResponse | ContextResponse, "exposure_assessment" | "exposure_notice">;

/** The text that must be shown above any journey result, or null when exposure was assessed. */
export function exposureDisclosure(response: WithExposure): string | null {
  if (response.exposure_assessment === "ASSESSED") return null;
  const notice = response.exposure_notice?.trim();
  if (!notice) throw new Error("exposure was not assessed but no disclosure was supplied");
  return notice;
}

/** Withheld values are absent, never zero: a view must show them as not available. */
export function isWithheld(response: Pick<AssessResponse, "withheld_fields">, field: string): boolean {
  return (response.withheld_fields as string[]).includes(field);
}
