import type { Failure } from "./api.ts";

const headings = {
  VALIDATION_ERROR: "This trip can't be planned",
  CONTEXT_CHANGED: "The data has just been updated",
  RULES_NOT_PUBLISHABLE: "WinterWay isn't open to the public yet",
  WEATHER_UNAVAILABLE: "No weather forecast is available",
  ROUTE_UNAVAILABLE: "Road data is unavailable",
  TERRAIN_UNAVAILABLE: "Terrain data is unavailable",
  REPLAY_UNAVAILABLE: "A historical trip isn't available",
  SIMULATION_NOT_ALLOWED: "This trip can't use simulated data",
  OUTSIDE_AREA: "This place is outside the area WinterWay covers",
  NO_ROAD_NEARBY: "No main road near this place",
  NO_ROUTE_FOUND: "No road found",
  TRIP_LENGTH_UNSUPPORTED: "This trip's length isn't supported",
  AREA_UNAVAILABLE: "Other roads aren't available right now",
};
/** A refusal about a chosen place: trying again would give the same answer, so another place is asked for (E6). */
const PLACE_REFUSED = new Set(["OUTSIDE_AREA", "NO_ROAD_NEARBY", "NO_ROUTE_FOUND", "TRIP_LENGTH_UNSUPPORTED"]);

export function Problem({
  error,
  retry,
  offer = null,
}: {
  error: Failure;
  retry: () => void;
  /** What the message offers instead, such as "Start from there instead" (ANY_ROUTE_PRD section 10). */
  offer?: { label: string; act: () => void } | null;
}) {
  const refused = error.code === "VALIDATION_ERROR";
  const place = !!error.code && PLACE_REFUSED.has(error.code);
  const help = {
    RULES_NOT_PUBLISHABLE: "Trip planning will be available here when public access opens.",
    WEATHER_UNAVAILABLE: "Try again when a forecast is available for this road.",
    ROUTE_UNAVAILABLE:
      "The road or its official notices couldn't be loaded. Check with local authorities before leaving.",
    TERRAIN_UNAVAILABLE: "The planner needs terrain data to check this journey. Try again later.",
    REPLAY_UNAVAILABLE: "Return to the current forecast and choose a new trip.",
    SIMULATION_NOT_ALLOWED: "Use the current forecast to plan a trip on this road.",
    CONTEXT_CHANGED:
      "The road or forecast changed again. Reload to check your trip against the latest data.",
    VALIDATION_ERROR: error.message,
    // The server's words name the area, the distance or the length (ANY_ROUTE_PRD section 10).
    OUTSIDE_AREA: error.message,
    NO_ROAD_NEARBY: error.message,
    NO_ROUTE_FOUND: error.message,
    TRIP_LENGTH_UNSUPPORTED: error.message,
    AREA_UNAVAILABLE: error.message,
  };
  return (
    <section role="alert" className="problem">
      {/* A title of its own (too many requests) comes first: the gateway's refusal has no code. */}
      <h2>{error.title ?? ((error.code && headings[error.code]) || "Something went wrong")}</h2>
      <p>{(error.code && help[error.code]) || error.message}</p>
      {offer && (
        <button className="primary" onClick={offer.act}>
          {offer.label}
        </button>
      )}
      {refused ? (
        <p>Change the day or departure time to check again.</p>
      ) : place ? (
        <p>Choose another place above.</p>
      ) : (
        <button className={offer ? undefined : "primary"} onClick={retry}>
          Try again
        </button>
      )}
      {error.code === "RULES_NOT_PUBLISHABLE" && <a href="#/about">About WinterWay</a>}
      {!refused && !place && error.reference && <p className="fine">Reference {error.reference}</p>}
    </section>
  );
}
