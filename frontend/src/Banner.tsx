// The leading outcome above every journey result (PRD 13), on screen and on the printed sheet alike.
import type { AssessResponse, ContextResponse } from "./contract/ww.v1.ts";
import { exposureDisclosure } from "./disclosure.ts";
import { NOT_CHECKED, exposureBasis, headline, shortDetail } from "./exposure.ts";

const WARNING_SIGN = (
  <>
    <path d="M12 3.5 2.8 19.5h18.4L12 3.5Z" />
    <path d="M12 10v4.4M12 16.9v.2" />
  </>
);
const SNOWFLAKE = <path d="M12 3v18M4.2 7.5l15.6 9M4.2 16.5l15.6-9M9.5 4.5 12 7l2.5-2.5M9.5 19.5 12 17l2.5 2.5" />;

/**
 * Not assessed: the owner's notice, or nothing (E2). Without its notice, exposureDisclosure throws and the
 * surrounding Guard shows no trip at all. Assessed: the API's status, ranges and access, in PRD 13's words, with
 * what the rules don't assess beside them.
 */
export function Banner({ trip, context, id = "notice-title", brief = false }: { trip: AssessResponse; context: ContextResponse; id?: string; brief?: boolean }) {
  const notice = exposureDisclosure(trip);
  if (notice !== null)
    return (
      <section className="notice" aria-labelledby={id}>
        <svg className="sign" viewBox="0 0 24 24" aria-hidden="true">
          {WARNING_SIGN}
        </svg>
        <h2 id={id}>Winter exposure not assessed</h2>
        <p>{notice}</p>
      </section>
    );
  const verdict = headline(trip, context.waypoints, context.route_summary?.facts);
  const basis = exposureBasis(trip);
  return (
    <section className={`notice verdict ${verdict.tone}`} aria-labelledby={id}>
      <svg className="sign" viewBox="0 0 24 24" aria-hidden="true">
        {verdict.tone === "low" ? SNOWFLAKE : WARNING_SIGN}
      </svg>
      <h2 id={id}>
        {verdict.title}
        <span className="accessLine">
          <span className="sr"> · </span>
          {verdict.access}
        </span>
      </h2>
      <div className="said">
        {verdict.note && <p className="highRoadNote">{verdict.note}</p>}
        <p>
          {(brief && shortDetail(trip)) || verdict.detail} {NOT_CHECKED}
        </p>
        {basis && !brief && (
          <details className="basis">
            <summary>How this is graded</summary>
            <p>{basis}</p>
          </details>
        )}
      </div>
    </section>
  );
}
