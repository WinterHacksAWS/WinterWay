import { useState, useEffect } from "react";
import { usePage } from "./navigation.ts";
import { About, Sources } from "./Reading.tsx";
import { Guard } from "./Guard.tsx";
import { useTrip } from "./useTrip.ts";
import { PlanFields } from "./PlanFields.tsx";
import { Journey } from "./Journey.tsx";
import { Problem } from "./Problem.tsx";

export function App() {
  const page = usePage();
  const home = page.name === "home";
  const linked = page.name === "stretch" ? page.plan : undefined;
  const [started, start] = useState(false);
  const active = home || !!linked;
  useEffect(() => {
    if (active) start(true);
  }, [active]);
  const pause = (!started && !active) || page.name === "invalid";
  const { context, plan, result, setPlan, load, busy, failure, invalidLink } = useTrip(
    linked,
    pause,
  );
  const [editing, edit] = useState(false);
  return (
    <div className={editing ? "app editing" : "app"}>
      <header className="bar">
        <h1>WinterWay</h1>
        <span className="corridor">Shimla–Narkanda road</span>
        {!home && <a href="#/">Trip planner</a>}
        {home && plan && result && !failure && (
          <button className="mobile text" onClick={() => edit(!editing)}>
            {editing ? "View trip" : "Change trip"}
          </button>
        )}
        <nav aria-label="WinterWay">
          <details
            key={location.hash}
            onKeyDown={(e) => {
              if (e.key === "Escape") {
                e.currentTarget.open = false;
                e.currentTarget.querySelector("summary")?.focus();
              }
            }}
            onBlur={(e) => {
              if (!e.currentTarget.contains(e.relatedTarget)) e.currentTarget.open = false;
            }}
          >
            <summary>Menu</summary>
            <div
              onClick={(e) => {
                e.currentTarget.parentElement?.removeAttribute("open");
              }}
            >
              <a href="#/notices">Official notices</a>
              <a href="#/data">Data &amp; sources</a>
              <a href="#/about">About WinterWay</a>
            </div>
          </details>
        </nav>
      </header>
      <main
        tabIndex={-1}
        aria-busy={busy}
        className={!home ? "reading" : context && plan ? "workspace" : "standalone"}
      >
        {home && context && plan && (
          <PlanFields
            context={context}
            plan={plan}
            update={(p) => {
              if (matchMediaMobile()) edit(true);
              setPlan(p);
            }}
          />
        )}
        {invalidLink || page.name === "invalid" ? (
          <section role="alert" className="problem">
            <h2>This trip link is unavailable</h2>
            <p>Choose towns and a day from the current forecast.</p>
            <a href="#/">Choose your trip</a>
          </section>
        ) : pause && (page.name === "notices" || page.name === "stretch") ? (
          <section className="problem">
            <h2>Choose a trip first</h2>
            <p>This view depends on the towns, day and time you choose.</p>
            <a href="#/">Choose your trip</a>
          </section>
        ) : page.name === "about" &&
          (!result || busy || failure || !result.exposure_notice?.trim()) ? (
          <About />
        ) : page.name === "data" && !busy && (!result || failure) ? (
          <Sources context={context} />
        ) : page.name === "missing" ? (
          <section className="problem">
            <h2>Page not found</h2>
            <a href="#/">Return to your trip</a>
          </section>
        ) : busy ? (
          <p className="loading" role="status">
            {result ? "Updating…" : "Loading…"}
          </p>
        ) : failure ? (
          <Problem error={failure} retry={load} />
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
              />
            </Guard>
          )
        )}
      </main>
    </div>
  );
}

function matchMediaMobile() {
  return window.matchMedia?.("(max-width:760px)").matches;
}
