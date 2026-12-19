import { useState, useEffect } from "react";
import { usePage } from "./navigation.ts";
import { About, Sources } from "./Reading.tsx";
import { Guard } from "./Guard.tsx";
import { offeredDays, useTrip } from "./useTrip.ts";
import { PlanFields } from "./PlanFields.tsx";
import { Journey } from "./Journey.tsx";
import { Problem } from "./Problem.tsx";

export function App() {
  const page = usePage();
  const home = page.name === "home"; // The trip planner. The home page is /home.html, outside this app.
  const linked = page.name === "stretch" ? page.plan : undefined;
  const [started, start] = useState(false);
  const active = home || !!linked;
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
  return (
    <div className={editing ? "app editing" : "app"}>
      <header className="bar">
        <h1>
          <a className="brandLink" href="/home.html">
            <svg className="mark" viewBox="0 0 44 32" aria-hidden="true">
              <path fill="currentColor" d="M0 3h7l9 17 5-9 3.7 6.8L16 32zm15 0h7l9 17L40 3h4L31 32z" />
              <path fill="currentColor" d="m27 3 3 6.3L33.5 3Z" />
            </svg>
            WinterWay
          </a>
        </h1>
        <span className="corridor">Shimla–Narkanda road</span>
        {/* The fog camera is its own page (fog-camera/index.html): the headers it needs could block this page's map. */}
        <nav className="pages" aria-label="Pages">
          <a href="/home.html">
            Home
          </a>
          <a href="#/plan" aria-current={home ? "page" : undefined}>
            Trip planner
          </a>
          <a href="/fog-camera/">Fog camera</a>
        </nav>
        {home && plan && result && !failure && !over && (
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
        className={!home ? "reading" : context && plan && !over ? "workspace" : "standalone"}
      >
        {home && context && plan && !over && (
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
            <a href="#/plan">Choose your trip</a>
          </section>
        ) : pause && (page.name === "notices" || page.name === "stretch") ? (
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
