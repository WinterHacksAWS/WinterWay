import { useState, useEffect, useRef } from "react";
import { usePage } from "./navigation.ts";
import { About, Sources } from "./Reading.tsx";
import { Guard } from "./Guard.tsx";
import { keptRoute, offeredDays, useTrip, type Plan } from "./useTrip.ts";
import { useGrid } from "./useGrid.ts";
import type { Failure } from "./api.ts";
import type { ContextResponse } from "./contract/ww.v1.ts";
import { PlanFields } from "./PlanFields.tsx";
import { Storm } from "./Storm.tsx";
import { Journey, type Tab } from "./Journey.tsx";
import { Problem } from "./Problem.tsx";
import { SiteHeader, type Here } from "./SiteHeader.tsx";
import { NoticesHero } from "./Notices.tsx";
import { DraftDownload } from "./TripSheet.tsx";

/** What a refusal offers instead (ANY_ROUTE_PRD section 10), or null. */
function offerFor(failure: Failure, plan: Plan | null, base: ContextResponse | null, update: (p: Plan) => void) {
  const route = plan?.route;
  if (!plan || !route) return null;
  const nearest = (failure.allowed?.[0] ?? null) as { road_lon_lat?: [number, number] } | null;
  if (failure.code === "NO_ROAD_NEARBY" && nearest?.road_lon_lat && (failure.field === "origin" || failure.field === "destination")) {
    const end = failure.field;
    const [lon, lat] = nearest.road_lon_lat;
    return {
      label: end === "origin" ? "Start from there instead" : "End there instead",
      act: () => update({ ...plan, route: { ...route, [end]: { lon, lat, name: `Main road near ${route[end].name.replace(/^Near /, "")}` }, key: null, choice: null } }),
    };
  }
  if (failure.code === "AREA_UNAVAILABLE" && base) {
    const { route: _, ...stored } = plan; // from and to still hold the stored towns
    return { label: `Plan ${base.waypoints[0]!.name}–${base.waypoints.at(-1)!.name}`, act: () => update(stored) };
  }
  return null;
}

export function App() {
  const page = usePage();
  const home = page.name === "home"; // The trip planner. The home page is /home.html, outside this app.
  const linked = page.name === "stretch" ? page.plan : undefined;
  const [started, start] = useState(false);
  const notices = page.name === "notices";
  // A stretch of a road found between two places has only its ID in the address; the trip is in this tab (E6).
  const kept = page.name === "stretch" && !page.plan && keptRoute();
  const active = home || !!linked || notices || kept;
  useEffect(() => {
    if (active) start(true);
  }, [active]);
  const pause = (!started && !active) || page.name === "invalid";
  // The map's code is large, so it is fetched while the trip is worked out, not after it.
  useEffect(() => {
    if (home) import("./RoadMap.tsx").catch(() => {}); // Where it is drawn, a failure shows the road's outline instead.
  }, [home]);
  const { context, base, routes, plan, result, setPlan, load, busy, failure, invalidLink, rechecked } = useTrip(
    linked,
    pause,
  );
  // The fields need a forecast's days: the found road's once it has arrived, else the stored road's.
  const fields = context ?? base;
  // Every day in the stored forecast has passed: there is nothing to plan, so nothing is asked.
  const over = fields !== null && offeredDays(fields).length === 0;
  const [editing, edit] = useState(false);
  // The stay before "Use this plan" (R16), so the traveller can go back to it (PRD 2.1).
  const [original, keepOriginal] = useState<number | null>(null);
  const chooseStay = (minutes: number) => {
    if (!plan) return;
    keepOriginal((kept) => kept ?? plan.stay);
    setPlan({ ...plan, stay: minutes });
  };
  const restore =
    original !== null && plan && plan.stay !== original
      ? { stay: original, act: () => { setPlan({ ...plan, stay: original }); keepOriginal(null); } }
      : null;
  // The other days and hours, once the trip itself is on screen, so they never hold it up.
  const grid = useGrid(context, plan, home && !!result && !busy);
  const [before, keepBefore] = useState<Plan | null>(null); // The plan before one was tried from the grid
  const tryPlan = (change: Pick<Plan, "date" | "time" | "stay">) => {
    if (!plan) return;
    keepBefore((kept) => kept ?? plan);
    setPlan({ ...plan, date: change.date, time: change.time, stay: change.stay });
  };
  const planBack = before && plan && before.route?.key === plan.route?.key && before.from === plan.from && before.to === plan.to &&
    [before.date, before.time, before.stay].join() !== [plan.date, plan.time, plan.stay].join()
    ? () => { setPlan(before); keepBefore(null); } : null;
  const [tab, setTab] = useState<Tab>("risk"); // The planner opens on its risk analysis (E9).
  const planning = home && !!fields && !!plan && !over;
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
  const storm = page.name === "storm"; // A past day, loaded on its own: no live trip is asked for or shown beside it.
  const here: Here = home || linked ? "plan" : page.name === "notices" || page.name === "data" || page.name === "about" ? page.name : null;
  return (
    <div className={notices ? "app onCover" : "app"}>
      <SiteHeader here={here} />
      <main tabIndex={-1} aria-busy={busy} className={shown || storm ? "workspace" : notices ? "noticesPage" : !home ? "reading" : "standalone"}>
        {notices && <NoticesHero context={context} chosen={plan?.route ?? null} />}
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
            <PlanFields context={fields!} base={base ?? undefined} routes={routes} plan={plan!} update={setPlan} />
            {!inline && (
              <button type="button" className="primary cta" onClick={close}>
                Show my trip
              </button>
            )}
          </section>
        )}
        {planning && editing && !inline && <div className="scrim" aria-hidden="true" onClick={close} />}
        {storm ? (
          <Storm tab={tab} setTab={setTab} />
        ) : invalidLink || page.name === "invalid" ? (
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
            {result ? "Updating…" : plan?.route && !context ? "Finding the road…" : "Loading…"}
          </p>
        ) : failure ? (
          <>
            <Problem error={failure} retry={load} offer={offerFor(failure, plan, base, setPlan)} />
            {/* Two places chosen, no trip worked out: the plan can still be kept as a draft (E6). */}
            {home && plan?.route && (
              <DraftDownload
                plan={{ ...plan, route: plan.route }}
                option={routes?.options.find((o) => o.route_key === plan.route!.key) ?? routes?.options.find((o) => o.selected) ?? null}
                area={base?.capabilities?.any_route}
                failure={failure}
              />
            )}
          </>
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
                    The trip needs a complete result, with its winter exposure notice where exposure was not
                    assessed. Try reloading before planning your drive.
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
                onStay={chooseStay}
                restore={restore}
                grid={grid}
                onPlan={tryPlan}
                planBack={planBack}
              />
            </Guard>
          )
        )}
      </main>
    </div>
  );
}
