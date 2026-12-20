// E6. What the road found is like, and where the trip really starts and ends (AR-04, AR-07, AR-08, AR-09).
// Says nothing about whether the road is open: "road found", never "best" or "recommended".
import type { AnyRouteCapability, RouteFacts, RouteOption, RoutePlacement, RoutesResponse } from "./contract/ww.v1.ts";
import { km } from "./format.ts";
import type { Spot } from "./places.ts";

/** The owner's limits (AD-4 to AD-7), as the area was built with them; never written here again. */
export type Limits = AnyRouteCapability["limits"];

const metres = (m: number) => `${Math.round(m).toLocaleString("en-IN")} m`;

/** "NH-5 (40.1 km), SH-13 (20.0 km)"; the longest names first, at most four. */
export function roadNames(facts: Pick<RouteFacts, "roads">): string {
  const named = facts.roads.filter((r) => r.label).sort((a, b) => b.length_m - a.length_m);
  const shown = named.slice(0, 4).map((r) => `${r.label} (${km(r.length_m)} km)`);
  const unnamed = facts.roads.filter((r) => !r.label).reduce((sum, r) => sum + r.length_m, 0);
  if (unnamed >= 1000) shown.push(`unnamed roads (${km(unnamed)} km)`);
  return shown.join(", ") || "roads without a mapped name";
}

/** The longest road with a name: what a sign for this trip would say. */
export const mainRoad = (facts: Pick<RouteFacts, "roads">): string | null =>
  facts.roads.filter((r) => r.label).sort((a, b) => b.length_m - a.length_m)[0]?.label ?? null;

/** "Kasauli. The nearest main road is 290 m away." Over note_road_distance_m (AD-5) the server says it is far. */
export function Placement({ spot, placement, end, limits }: { spot: Spot; placement: RoutePlacement; end: "start" | "end"; limits: Limits }) {
  return (
    <p className={placement.far_from_road ? "placement far" : "placement"}>
      <strong>{spot.name}.</strong> The nearest main road is {metres(placement.distance_to_road_m)} away.
      {placement.far_from_road && (
        <> That is more than {metres(limits.note_road_distance_m)}, so the trip {end === "start" ? "starts" : "ends"} on the road there, not at the place itself.</>
      )}
    </p>
  );
}

/** Length, road names, highest point, passes, tunnels and how far the way back differs. */
export function RoadFacts({ facts, limits, title = "Road found" }: { facts: RouteFacts | RouteOption; limits: Limits; title?: string }) {
  return (
    <section className="roadFacts" aria-label={title}>
      <h3>{title}</h3>
      <dl>
        <div>
          <dt>Length</dt>
          <dd>{km(facts.length_m)} km each way</dd>
        </div>
        <div>
          <dt>Roads</dt>
          <dd>{roadNames(facts)}</dd>
        </div>
        <div>
          <dt>Highest point</dt>
          <dd>
            {facts.highest_point_m === null
              ? "Not available"
              : `${metres(facts.highest_point_m)}${facts.highest_point_place ? `, ${facts.highest_point_place.startsWith("Near ") ? "near" : "at"} ${facts.highest_point_place.replace(/^Near /, "")}` : ""}`}
            {" "}(outside tunnels)
          </dd>
        </div>
        <div>
          <dt>Passes</dt>
          <dd>
            {facts.passes.length
              ? facts.passes.map((p) => (p.height_m === null ? p.name : `${p.name} (${metres(p.height_m)})`)).join(", ")
              : "None named"}
          </dd>
        </div>
        <div>
          <dt>Tunnels</dt>
          <dd>{facts.tunnel_m ? `${km(facts.tunnel_m)} km` : "None mapped"}</dd>
        </div>
        {facts.return_differs_m > limits.return_differs_m && (
          <div>
            <dt>Way back</dt>
            <dd>The legal way back runs on another road for {km(facts.return_differs_m)} km. WinterWay shows the same road both ways.</dd>
          </div>
        )}
      </dl>
      {facts.high_road && facts.high_road_notice && (
        <p className="highRoad" role="note">
          {facts.high_road_notice}
        </p>
      )}
    </section>
  );
}

/** The road or roads found between two places, as the planner shows them before the result. */
export function RoutesFound({
  routes,
  origin,
  destination,
  chosen,
  limits,
  choose,
}: {
  routes: RoutesResponse;
  limits: Limits;
  origin: Spot;
  destination: Spot;
  chosen: string | null;
  choose: (option: RouteOption) => void;
}) {
  const current = routes.options.find((o) => o.route_key === chosen) ?? routes.options.find((o) => o.selected)!;
  return (
    <div className="routesFound">
      <Placement spot={origin} placement={routes.origin} end="start" limits={limits} />
      <Placement spot={destination} placement={routes.destination} end="end" limits={limits} />
      {routes.options.length > 1 && (
        <fieldset className="roadChoice">
          <legend>Two roads were found</legend>
          {routes.options.map((o) => (
            <label key={o.route_key}>
              <input type="radio" name="roadChoice" checked={o.route_key === current.route_key} onChange={() => choose(o)} />
              {o.high_road ? "Higher road" : "Lower road"}: {km(o.length_m)} km
              {o.highest_point_m !== null && `, up to ${metres(o.highest_point_m)}`}
            </label>
          ))}
        </fieldset>
      )}
      <RoadFacts facts={current} limits={limits} />
      <p className="fine">Found on mapped main roads only. Whether this road is open is not known here.</p>
    </div>
  );
}
