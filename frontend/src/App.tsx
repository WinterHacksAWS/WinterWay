import { useState, useEffect, useRef } from "react";
import { usePage } from "./navigation.ts";
import { About, Sources } from "./Reading.tsx";
import { Guard } from "./Guard.tsx";
import { offeredDays, useTrip } from "./useTrip.ts";
import { PlanFields } from "./PlanFields.tsx";
import { Journey, type Tab } from "./Journey.tsx";
import { Problem } from "./Problem.tsx";
import { SiteHeader, type Here } from "./SiteHeader.tsx";
import { NoticesHero } from "./Notices.tsx";

const narrow = () => window.matchMedia?.("(max-width:800px)").matches ?? false;

export function App() {
  const page = usePage();
  const home = page.name === "home"; // The trip planner. The home page is /home.html, outside this app.
  const linked = page.name === "stretch" ? page.plan : undefined;
  const [started, start] = useState(false);
  const notices = page.name === "notices";
  const active = home || !!linked || notices;
  useEffect(() => {
    if (active) start(true);
  }, [active]);
  const pause = (!started && !active) || page.name === "invalid";
  const { context, plan, result, setPlan, load, busy, failure, invalidLink, rechecked } = useTrip(
    linked,
    pause,
  );
  // Every day in the stored forecast has passed: there is nothing to plan, so nothing is asked.
  const over = context !== null && offeredDays(context).length === 0;
  const [editing, edit] = useState(false);
  // On a phone the planner opens on its map, as the design does; on a wider screen, on the itinerary.
  const [tab, setTab] = useState<Tab>(() => (narrow() ? "map" : "time"));
  const planning = home && !!context && !!plan && !over;
  const shown = planning && !!result && !busy && !failure && !!plan?.time;
  // Without a trip on screen there is nothing to go back to, so the fields stay open in the page.
  const inline = planning && !busy && !shown;
  const sheet = useRef<HTMLElement>(null);
  function close() {
    edit(false);
    requestAnimationFrame(() => document.getElementById("editTrip")?.focus());
  }
  useEffect(() => {
    if (editing && !inline) sheet.current?.querySelector<HTMLElement>("select, input")?.focus();
  }, [editing]);
  const here: Here = home || linked ? "plan" : page.name === "notices" || page.name === "data" || page.name === "about" ? page.name : null;
  return (
    <div className={notices ? "app onCover" : "app"}>
      <SiteHeader here={here} />
      <main tabIndex={-1} aria-busy={busy} className={shown ? "workspace" : notices ? "noticesPage" : !home ? "reading" : "standalone"}>
        {notices && <NoticesHero />}
        {planning && (
          <section
            ref={sheet}
            id="change"
            className={inline ? "editSheet inline" : editing ? "editSheet open" : "editSheet"}
            aria-labelledby="change-title"
            role={inline ? undefined : "dialog"}
            onKeyDown={(e) => {
              if (e.key === "Escape" && !inline) close();
            }}
          >
            <div className="pHead">
              <h2 id="change-title">{inline ? "Plan your trip" : "Edit trip"}</h2>
              {!inline && (
                <button type="button" className="close" aria-label="Close" onClick={close}>
                  <svg viewBox="0 0 20 20" aria-hidden="true">
                    <path d="M4 4l12 12M16 4 4 16" />
                  </svg>
                </button>
              )}
            </div>
            <PlanFields context={context!} plan={plan!} update={setPlan} />
            {!inline && (
              <button type="button" className="primary cta" onClick={close}>
                Show my trip
              </button>
            )}
          </section>
        )}
        {planning && editing && !inline && <div className="scrim" aria-hidden="true" onClick={close} />}
        {invalidLink || page.name === "invalid" ? (
          <section role="alert" className="problem">
            <h2>This trip link is unavailable</h2>
            <p>Choose towns and a day from the current forecast.</p>
            <a href="#/plan">Choose your trip</a>
          </section>
        ) : pause && page.name === "stretch" ? (
          <section className="problem">
            <h2>Choose a trip first</h2>
            <p>This view depends on the towns, day and time you choose.</p>
            <a href="#/plan">Choose your trip</a>
          </section>
        ) : page.name === "about" &&
          (!result || busy || failure || !result.exposure_notice?.trim()) ? (
          <About />
        ) : page.name === "data" && !busy && (!result || failure) ? (
          <Sources context={context} />
        ) : page.name === "missing" ? (
          <section className="problem">
            <h2>Page not found</h2>
            <a href="#/plan">Return to your trip</a>
          </section>
        ) : busy ? (
          <p className="loading" role="status">
            {result ? "Updating…" : "Loading…"}
          </p>
        ) : failure ? (
          <Problem error={failure} retry={load} />
        ) : over ? (
          <section className="problem">
            <h2>No day left to plan</h2>
            <p>The stored forecast has no day left to plan. Try again later.</p>
            <button className="primary" onClick={load}>
              Try again
            </button>
          </section>
        ) : plan && !plan.time ? (
          <p className="loading">Enter a departure time to see your trip.</p>
        ) : (
          context &&
          plan &&
          result && (
            <Guard
              resetOn={result}
              instead={
                <section role="alert" className="problem">
                  <h2>This trip isn't shown</h2>
                  <p>We couldn't display the required information.</p>
                  <p>
                    The trip needs a complete result and its winter exposure notice. Try reloading
                    before planning your drive.
                  </p>
                  <button onClick={load}>Try again</button>
                </section>
              }
            >
              <Journey
                inputs={plan}
                page={page}
                key={result.plan_id}
                context={context}
                trip={result}
                rechecked={rechecked}
                tab={tab}
                setTab={setTab}
                onEdit={() => edit(true)}
              />
            </Guard>
          )
        )}
      </main>
    </div>
  );
}
