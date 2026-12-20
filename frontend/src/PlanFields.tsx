import { lazy, Suspense, useEffect, useMemo, useState } from "react";
import type { ContextResponse, RoutesResponse } from "./contract/ww.v1.ts";
import { dateLabel, duration, time } from "./format.ts";
import { PlaceField, type Choice } from "./PlaceField.tsx";
import { asTown, loadPlaces, metres, storedTowns, type Place, type Spot } from "./places.ts";
import { RoutesFound } from "./RouteSummary.tsx";
import { dayWindow, type Plan } from "./useTrip.ts";

const PickMap = lazy(() => import("./PickMap.tsx")); // MapLibre loads only when someone asks for the map.

export function PlanFields({
  context,
  plan,
  update,
  base,
  routes = null,
}: {
  context: ContextResponse;
  plan: Plan;
  update: (p: Plan) => void;
  /** The stored road's context. Its any-route capability, when present, offers any two places (E6). */
  base?: ContextResponse;
  routes?: RoutesResponse | null;
}) {
  const towns = context.waypoints;
  const capability = base?.capabilities?.any_route;
  const now = Date.now(); // Read once, so every part of the form agrees about which departures are left.
  const windows = new Map(context.local_dates.map((d) => [d, dayWindow(context, d, now)]));
  const hours = windows.get(plan.date) ?? null;
  const chosen = plan.time ? Date.parse(`${plan.date}T${plan.time}:00+05:30`) : null;
  const outside = chosen !== null && (hours === null || chosen < hours.from || chosen > hours.to);
  const at = (instant: number) => time(new Date(instant).toISOString());
  // The day of the trip on screen stays listed even once it is over, so the box never shows another one.
  const offered = context.local_dates.filter((d) => windows.get(d));
  const days = offered.includes(plan.date) ? offered : [...offered, plan.date].sort();
  function swap() {
    // A trip on another road is asked for again the other way round: the way back may be another road.
    if (plan.route) update({ ...plan, route: { origin: plan.route.destination, destination: plan.route.origin, choice: null, key: null } });
    else update({ ...plan, from: plan.to, to: plan.from });
  }
  function endpoint(key: "from" | "to", label: string) {
    return (
      <label htmlFor={key}>
        {label}
        <select
          id={key}
          value={plan[key]}
          onChange={(e) => {
            const id = e.target.value;
            if (id === plan[key === "from" ? "to" : "from"]) swap(); // Picking the other end's town turns the trip round.
            else update({ ...plan, [key]: id });
          }}
        >
          {towns.map((w) => (
            <option value={w.waypoint_id} key={w.waypoint_id}>
              {w.name}
            </option>
          ))}
        </select>
      </label>
    );
  }
  return (
    <form className="planner" onSubmit={(e) => e.preventDefault()}>
      {capability && base ? (
        <Places base={base} plan={plan} update={update} routes={routes} swap={swap} />
      ) : (
        <div className="towns">
          {endpoint("from", "Leave from")}
          <button type="button" aria-label="Swap towns" onClick={swap}>
            <svg viewBox="0 0 20 20" aria-hidden="true">
              <path d="M2 6h15l-4-4M18 14H3l4 4" />
            </svg>
          </button>
          {endpoint("to", "Go to")}
        </div>
      )}
      <label htmlFor="date">
        Day
        <select id="date" value={plan.date} onChange={(e) => update({ ...plan, date: e.target.value })}>
          {days.map((d) => {
            const left = windows.get(d);
            return (
              <option key={d} value={d}>
                {dateLabel(d)}
                {left ? left.partial && " (part day)" : " (no departures left)"}
              </option>
            );
          })}
        </select>
      </label>
      <label htmlFor="time">
        Departure
        <input
          id="time"
          type="time"
          aria-describedby="hours"
          aria-invalid={outside}
          value={plan.time}
          onChange={(e) => update({ ...plan, time: e.target.value })}
        />
      </label>
      <p id="hours" className={outside ? "hours outside" : "hours"} aria-live="polite">
        {hours && `Departures ${at(hours.from)} to ${at(hours.to)}${hours.gaps ? ", some hours missing" : ""}.`}
        {outside && <strong> Your time is outside this.</strong>}
      </p>
      <label htmlFor="stay" className="stay">
        Stay in {plan.route ? plan.route.destination.name : towns.find((w) => w.waypoint_id === plan.to)?.name}
        <output htmlFor="stay">{duration(plan.stay)}</output>
        <input
          id="stay"
          type="range"
          value={plan.stay}
          min={0}
          max={240}
          step={15}
          aria-valuetext={duration(plan.stay)}
          onChange={(e) => update({ ...plan, stay: Number(e.target.value) })}
        />
      </label>
    </form>
  );
}

type End = "origin" | "destination";

/**
 * E6. From and To as any two places of the area, by typing or on the map. Two stored towns use the stored road and
 * today's requests, so Shimla–Narkanda keeps working if the new part fails (AR-01).
 */
function Places({
  base,
  plan,
  update,
  routes,
  swap,
}: {
  base: ContextResponse;
  plan: Plan;
  update: (p: Plan) => void;
  routes: RoutesResponse | null;
  swap: () => void;
}) {
  const capability = base.capabilities!.any_route!;
  const towns = useMemo(() => storedTowns(base), [base]);
  const [places, setPlaces] = useState<Place[] | null>(null);
  const [picking, setPicking] = useState<End | null>(null);
  useEffect(() => {
    let live = true;
    loadPlaces(capability.places_path).then((p) => live && setPlaces(p), () => live && setPlaces([]));
    return () => { live = false; };
  }, [capability.places_path]);
  const townChoice = (id: string): Choice => ({ ...towns.find((t) => t.id === id)!, town: id });
  // A kept place that is a stored town is that town again, so going back to two of them uses the stored road (AR-01).
  const kept = (spot: Spot): Choice => ({ ...spot, town: asTown(towns, spot, 1)?.id });
  const current: Record<End, Choice> = plan.route
    ? { origin: kept(plan.route.origin), destination: kept(plan.route.destination) }
    : { origin: townChoice(plan.from), destination: townChoice(plan.to) };
  function set(origin: Choice, destination: Choice) {
    if (origin.town && destination.town) {
      if (origin.town === destination.town) return swap(); // As today: choosing the other end's town turns the trip round.
      const { route: _, ...stored } = plan;
      return update({ ...stored, from: origin.town, to: destination.town });
    }
    if (metres(origin, destination) < 1) return swap(); // The same place at both ends: as for two towns.
    const spot = ({ lon, lat, name }: Choice) => ({ lon, lat, name });
    update({ ...plan, route: { origin: spot(origin), destination: spot(destination), choice: null, key: null } });
  }
  function close(end: End) {
    setPicking(null);
    requestAnimationFrame(() => document.getElementById(end === "origin" ? "from-pick" : "to-pick")?.focus());
  }
  const choose = (end: End) => (choice: Choice) =>
    end === "origin" ? set(choice, current.destination) : set(current.origin, choice);
  return (
    <>
      <div className="towns places">
        <PlaceField id="from" label="Leave from" value={current.origin.name} places={places} towns={towns} radius={capability.limits.stored_town_radius_m} choose={choose("origin")} pick={() => setPicking("origin")} />
        <button type="button" aria-label="Swap places" onClick={swap}>
          <svg viewBox="0 0 20 20" aria-hidden="true">
            <path d="M2 6h15l-4-4M18 14H3l4 4" />
          </svg>
        </button>
        <PlaceField id="to" label="Go to" value={current.destination.name} places={places} towns={towns} radius={capability.limits.stored_town_radius_m} choose={choose("destination")} pick={() => setPicking("destination")} />
      </div>
      {plan.route && routes && (
        <RoutesFound
          routes={routes}
          origin={plan.route.origin}
          destination={plan.route.destination}
          chosen={plan.route.key}
          limits={capability.limits}
          choose={(o) => update({ ...plan, route: { ...plan.route!, key: o.route_key, choice: o.choice } })}
        />
      )}
      {picking && (
        <Suspense fallback={<p className="loading" role="status">Loading the map…</p>}>
          <PickMap
            capability={capability}
            places={places}
            towns={towns}
            start={picking}
            origin={current.origin}
            destination={current.destination}
            cancel={() => close(picking)}
            done={(origin, destination) => {
              close(picking);
              set(origin ?? current.origin, destination ?? current.destination);
            }}
          />
        </Suspense>
      )}
    </>
  );
}
