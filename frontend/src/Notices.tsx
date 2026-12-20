// The road notices page, in the owner's design (WinterWay_Road_Notices.html).
// The real list is the official notices the API returned for your trip. "Sample notices" swaps in three
// made-up ones, marked as fictional everywhere they appear. They never reach the trip or the planner.
import { useState, type ReactNode } from "react";
import type { ContextResponse, OfficialRecord, RecordKind } from "./contract/ww.v1.ts";
import type { TripProps } from "./Journey.tsx";
import { day, timeOn } from "./format.ts";
import { directionOf, provenanceNote, RecordDetail } from "./Records.tsx";

export function NoticesHero() {
  return (
    <div className="rnCover">
      <div className="rnHero">
        <div className="region">
          <span className="shield">NH 5</span> Shimla–Narkanda road
        </div>
        <h1 id="rnTitle">
          Road <em>notices</em>
        </h1>
        <p>Check for closures, restrictions and reopenings on both legs of your trip.</p>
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

// Fictional, as the design has them. Section 0 is the first town to the second.
const SAMPLES = [
  { i: 2, kind: "CLOSED", direction: "Both directions", issued: "8:15 am", when: "8:30 am until further notice", why: "Snow clearance near Fagu. The stretch is closed to all vehicles.", reference: "DEMO-03" },
  { i: 4, kind: "RESTRICTED", direction: "Towards Narkanda", issued: "7:40 am", when: "8:00 am to 1:00 pm", why: "Only vehicles fitted with snow chains may pass towards Narkanda. Access towards Shimla is unverified.", reference: "DEMO-02" },
  { i: 0, kind: "OPEN", direction: "Both directions", issued: "6:50 am", when: "7:00 am", why: "The earlier closure has been lifted for all vehicles. This notice gives no information about the road surface.", reference: "DEMO-01" },
] as const;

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

export function RoadNotices({ trip, context: c, warning }: TripProps & { warning: ReactNode }) {
  const [sample, setSample] = useState(false);
  const [section, setSection] = useState(-1);
  const [tips, setTips] = useState(false);
  const towns = c.waypoints;
  const name = (i: number) => `${towns[i]!.name} – ${towns[i + 1]!.name}`;
  // One list for both: the API's notices, or the fictional ones.
  const items = sample
    ? SAMPLES.map((s) => ({ key: s.reference, sections: [s.i] as number[], kind: s.kind as RecordKind, sample: s, record: undefined }))
    : trip.official_records.map((r) => ({ key: r.record_id, sections: sectionsOf(r, c), kind: r.kind, sample: undefined, record: r }));
  const strongest = (i: number) =>
    items.filter((n) => n.sections.includes(i)).sort((a, b) => RANK[b.kind] - RANK[a.kind])[0];
  const shown = items.filter((n) => section < 0 || n.sections.includes(section));
  const start = trip.outbound.departure_utc;
  const reset = () => setSection(-1);
  return (
    <div className="rnBody">
      {warning}
      <div className="rnHead">
        <h2>Route overview</h2>
        <button
          type="button"
          id="sampleToggle"
          role="switch"
          aria-checked={sample}
          aria-describedby="rnExplanation"
          onClick={() => {
            setSample(!sample);
            reset();
          }}
        >
          <span>Sample notices</span>
          <i />
        </button>
        <span id="rnExplanation" hidden>
          Show fictional examples only. Your plan stays the same.
        </span>
      </div>
      {sample && <p id="rnFake">Fictional examples only. Do not use these notices for travel.</p>}
      <div className="rnLine" role="group" aria-label="Filter by stretch">
        {towns.map((w, i) => {
          const left = (i / (towns.length - 1)) * 100 + "%";
          const top = i < towns.length - 1 ? strongest(i) : undefined;
          const label = i < towns.length - 1 && `${name(i)}, ${top ? SIGNAL[top.kind][1].toLowerCase() : "unverified"}`;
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
          Dashed lines mean access is unverified. Select a section of the line or use the stretch menu to narrow
          the list. Sample notices never change your trip plan.
        </p>
      </div>
      <div id="rnResults" aria-live="polite">
        {shown.length > 0 ? (
          <>
            <div className="rnDate">
              {sample ? "Sample notices, fictional" : `Official notices for your trip on ${day(start)}`}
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
                      {r && provenanceNote(r)}
                    </strong>
                    <span className="rnWay">{r ? directionOf(r, c) : n.sample!.direction}</span>
                    <span className="rnIssued">Issued {r ? timeOn(r.published_utc, start) : n.sample!.issued}</span>
                    <svg viewBox="0 0 20 20" aria-hidden="true">
                      <path d="M3 10h14M10 3v14" />
                    </svg>
                  </summary>
                  <div className="rnExtra">
                    {r ? (
                      <RecordDetail r={r} trip={trip} context={c} />
                    ) : (
                      <>
                        <p>{n.sample!.why}</p>
                        <p>Applies from {n.sample!.when}</p>
                        <p>Fictional road office (sample {n.sample!.reference})</p>
                      </>
                    )}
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
              <h3>Road access unverified</h3>
              <p>
                {sample
                  ? "No sample notice covers this stretch. Its status is unknown."
                  : section >= 0 && items.length
                    ? "No official notice covers this stretch, so its access is unverified."
                    : "No official notices were supplied for this trip. Check with local authorities before you leave and again before you head back."}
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
