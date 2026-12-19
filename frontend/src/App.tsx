import type { Failure } from "./api.ts";
import { Guard } from "./Guard.tsx";
import { Planner } from "./Planner.tsx";
import { Result } from "./Result.tsx";
import { offeredDays, useTrip } from "./useTrip.ts";

const TITLES: Partial<Record<NonNullable<Failure["code"]>, string>> = {
  VALIDATION_ERROR: "This trip can't be planned",
  RULES_NOT_PUBLISHABLE: "WinterWay isn't open to the public yet",
  WEATHER_UNAVAILABLE: "No weather forecast is available",
  ROUTE_UNAVAILABLE: "Road data is unavailable",
  TERRAIN_UNAVAILABLE: "Road data is unavailable",
  CONTEXT_CHANGED: "The data has just been updated",
};

function Problem({ failure, retry }: { failure: Failure; retry: () => void }) {
  const refused = failure.code === "VALIDATION_ERROR";
  return (
    <section role="alert" className="failure">
      <h2>{failure.title ?? (failure.code && TITLES[failure.code]) ?? "Something went wrong"}</h2>
      <p>{failure.message}</p>
      {refused ? <p>Change the day or departure time to check again.</p> : <button type="button" onClick={retry}>Try again</button>}
      {!refused && failure.reference && <p className="fine">Reference: {failure.reference}</p>}
    </section>
  );
}

export function App() {
  const { context, plan, setPlan, result, failure, busy, load, rechecked } = useTrip();
  const over = context !== null && offeredDays(context).length === 0;
  return (
    <div className="page">
      <header>
        <div className="top">
          <h1>WinterWay</h1>
          {/* The fog camera is its own page (fog-camera/index.html): the headers it needs could block this page's map. */}
          <nav aria-label="WinterWay">
            <a href="/" aria-current="page">Trip planner</a>
            <a href="/fog-camera/">Fog camera</a>
          </nav>
        </div>
        <p>Plan a round trip on the Shimla–Narkanda road, with estimated times and official road access.</p>
        {context && plan && !over && <Planner context={context} plan={plan} onChange={setPlan} />}
      </header>
      <main aria-busy={busy}>
        <p role="status" className="status">{busy && (result ? "Updating…" : "Loading…")}</p>
        {failure && <Problem failure={failure} retry={load} />}
        {over && (
          <div className="failure">
            <p>The stored forecast has no day left to plan. Try again later.</p>
            <button type="button" onClick={load}>Try again</button>
          </div>
        )}
        {!over && plan && !plan.time && <p className="failure">Enter a departure time to see your trip.</p>}
        {context && result && (
          <Guard resetOn={result} instead={<p role="alert" className="failure">This trip can't be shown correctly, so it isn't shown. Reload the page.</p>}>
            <Result context={context} result={result} rechecked={rechecked} />
          </Guard>
        )}
      </main>
    </div>
  );
}
