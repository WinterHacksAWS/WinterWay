// The road notices page, in the owner's design (WinterWay_Road_Notices.html).
// The list is the official notices the API returned for your trip, and nothing else.
import { useState, type ReactNode } from "react";
import type { ContextResponse, OfficialRecord, RecordKind } from "./contract/ww.v1.ts";
import type { TripProps } from "./Journey.tsx";
import { day, timeOn } from "./format.ts";
import { AlertList } from "./Alerts.tsx";
import type { Plan } from "./useTrip.ts";
import type { AlertsView } from "./useAlerts.ts";
import { mainRoad } from "./RouteSummary.tsx";
import { directionOf, provenanceNote, RecordDetail } from "./Records.tsx";

/** Names the road the notices below are for: the stored road, or the one found between two places (E6). */
export function NoticesHero({ context, chosen }: {
  context: ContextResponse | null;
  /** The two places chosen, so the page names them even while their road is being found or if that fails. */
  chosen: { origin: { name: string }; destination: { name: string } } | null;
}) {
  const road = context?.route_summary && mainRoad(context.route_summary.facts);
  const ends = chosen && [chosen.origin.name, chosen.destination.name];
  return (
    <div className="rnCover">
      <div className="rnHero">
        <div className="region">
          {ends ? (
            <>
              {road && <span className="shield">{road}</span>} {ends[0]} to {ends[1]}
            </>
          ) : (
            <>
              <span className="shield">NH 5</span> Shimla–Narkanda road
            </>
          )}
        </div>
        <h1 id="rnTitle">
          Road <em>notices</em>
        </h1>
        <p>Government alerts and road notices for your trip, in one place.</p>
      </div>
    </div>
  );
}

type Signal = "rnStop" | "rnLimited" | "rnReopen";
const SIGNAL: Record<RecordKind, [Signal, string]> = {
  CLOSED: ["rnStop", "Closed"],
  RESTRICTED: ["rnLimited", "Restricted"],
  OPEN: ["rnReopen", "Reported open"],
};
const RANK: Record<RecordKind, number> = { CLOSED: 3, RESTRICTED: 2, OPEN: 1 };

/** The stretches between towns a notice covers, by its road segments. */
function sectionsOf(r: OfficialRecord, c: ContextResponse) {
  const last = c.waypoints.length - 2;
  const found = new Set<number>();
  for (const s of c.segments)
    if (r.segment_ids.includes(s.segment_id)) {
      const i = c.waypoints.findLastIndex((w) => w.chainage_m <= s.start_chainage_m);
      found.add(Math.max(0, Math.min(i, last)));
    }
  return [...found].sort((a, b) => a - b);
}

export function RoadNotices({ trip, context: c, warning, alerts = null, route }: TripProps & { warning: ReactNode; alerts?: AlertsView; route?: Plan["route"] }) {
  const [section, setSection] = useState(-1);
  const [tips, setTips] = useState(false);
  const towns = c.waypoints;
  const name = (i: number) => `${towns[i]!.name} – ${towns[i + 1]!.name}`;
  const items = trip.official_records.map((r) => ({ key: r.record_id, sections: sectionsOf(r, c), kind: r.kind, record: r }));
  const strongest = (i: number) =>
    items.filter((n) => n.sections.includes(i)).sort((a, b) => RANK[b.kind] - RANK[a.kind])[0];
  const shown = items.filter((n) => section < 0 || n.sections.includes(section));
  const start = trip.outbound.departure_utc;
  const reset = () => setSection(-1);
  return (
    <div className="rnBody">
      {warning}
      {trip.mode === "LIVE" && (
        <section className="rnAlerts" aria-labelledby="rnAlerts">
          <h2 id="rnAlerts">Government alerts</h2>
          <AlertList view={alerts} />
        </section>
      )}
      <div className="rnHead">
        <h2>Notices along {route?.origin.name ?? towns[0]!.name} – {route?.destination.name ?? towns.at(-1)!.name}</h2>
      </div>
      <div className="rnLine" role="group" aria-label="Filter by stretch">
        {towns.map((w, i) => {
          const left = (i / (towns.length - 1)) * 100 + "%";
          const top = i < towns.length - 1 ? strongest(i) : undefined;
          const label = i < towns.length - 1 && `${name(i)}, ${top ? SIGNAL[top.kind][1].toLowerCase() : "no notices"}`;
          return [
            <div className="rnTown" style={{ left }} key={w.waypoint_id}>
              <span>{w.name}</span>
              <b />
              <small>{i ? (w.chainage_m / 1000).toFixed(1) : "0"} km</small>
            </div>,
            label && (
              <button
                key={w.waypoint_id + "-leg"}
                type="button"
                className={["rnLeg", top && SIGNAL[top.kind][0], section >= 0 && section !== i && "quietLeg"].filter(Boolean).join(" ")}
                style={{ left, width: 100 / (towns.length - 1) + "%" }}
                aria-label={label}
                title={label}
                aria-pressed={section === i}
                onClick={() => setSection(section === i ? -1 : i)}
              />
            ),
          ];
        })}
      </div>
      <div className="rnBar">
        <label className="rnFilter">
          <select aria-label="Road stretch" value={section} onChange={(e) => setSection(Number(e.target.value))}>
            <option value={-1}>All stretches</option>
            {towns.slice(0, -1).map((w, i) => (
              <option key={w.waypoint_id} value={i}>
                {name(i)}
              </option>
            ))}
          </select>
          <svg viewBox="0 0 20 20" aria-hidden="true">
            <path d="m5 8 5 5 5-5" />
          </svg>
        </label>
        <button type="button" id="rnHelp" aria-expanded={tips} aria-controls="rnTips" onClick={() => setTips(!tips)}>
          How notices work
          <svg viewBox="0 0 20 20" aria-hidden="true">
            <circle cx="10" cy="10" r="8" />
            <path d="M10 9v5m0-8v.3" />
          </svg>
        </button>
      </div>
      <div id="rnTips" hidden={!tips}>
        <p>
          A notice covers the named stretch, direction, vehicles and time period. Check each leg separately. A
          reopening only describes access. Snow, ice and visibility can still change.
        </p>
        <p>
          A dashed line has no notice. Select a section of the line or use the stretch menu to narrow the list.
        </p>
      </div>
      <div id="rnResults" aria-live="polite">
        {shown.length > 0 ? (
          <>
            <div className="rnDate">
              Official notices for your trip on {day(start)}
            </div>
            {shown.map((n) => {
              const [signal, tag] = SIGNAL[n.kind];
              const r = n.record;
              return (
                <details className={"rnRecord " + signal} key={n.key}>
                  <summary>
                    <span className="rnTag">{tag}</span>
                    <strong>
                      {n.sections.map(name).join(", ")}
                      {provenanceNote(r)}
                    </strong>
                    <span className="rnWay">{directionOf(r, c)}</span>
                    <span className="rnIssued">Issued {timeOn(r.published_utc, start)}</span>
                    <svg viewBox="0 0 20 20" aria-hidden="true">
                      <path d="M3 10h14M10 3v14" />
                    </svg>
                  </summary>
                  <div className="rnExtra">
                    <RecordDetail r={r} trip={trip} context={c} />
                  </div>
                </details>
              );
            })}
          </>
        ) : (
          <div className="rnEmpty">
            <svg viewBox="0 0 32 32" aria-hidden="true" className="rnMark">
              <path d="M14 5a2.3 2.3 0 0 1 4 0l12 20a2.3 2.3 0 0 1-2 3.5H4A2.3 2.3 0 0 1 2 25Z" />
              <path d="M16 12v7m0 4v.3" strokeWidth="2.4" />
            </svg>
            <div>
              <h3>No road notices right now</h3>
              <p>
                {section >= 0 && items.length
                  ? "No notice covers this stretch."
                  : "None has been recorded for this trip."}{" "}
                To ask whether the road is open, call the district helpline, <a href="tel:1077">1077</a>.
              </p>
            </div>
            {section >= 0 ? (
              <button type="button" className="cta" onClick={reset}>
                All stretches <Arrow />
              </button>
            ) : (
              <a className="cta" href="#/plan">
                Plan a trip <Arrow />
              </a>
            )}
          </div>
        )}
      </div>
      <div className="rnFoot">
        <a href="#/data">
          Data &amp; sources <Arrow />
        </a>
        <span>All times in IST</span>
      </div>
    </div>
  );
}

const Arrow = () => (
  <svg viewBox="0 0 24 24" aria-hidden="true">
    <path d="M4 12H20m-7-7 7 7-7 7" />
  </svg>
);
