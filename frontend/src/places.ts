// E6. The area's place list, loaded once and searched in the browser: nothing typed is sent anywhere (AR-02).
import type { ContextResponse } from "./contract/ww.v1.ts";

export interface Place {
  id: string;
  name: string;
  kind: string;
  lon: number;
  lat: number;
  /** Metres to the nearest main road, as prepared. */
  road_m: number | null;
  /** The nearest other town, for a name used more than once. */
  near: string | null;
  others: string[];
}

/** A chosen point: a place from the list, a stored town, or a point picked on the map. */
export interface Spot {
  lon: number;
  lat: number;
  name: string;
}

/** A stored town of the Shimla–Narkanda road, where it sits on that road. */
export interface Town extends Spot {
  id: string;
}

const loaded = new Map<string, Promise<Place[]>>();

/** The place list at `path` on this site, fetched once per page. */
export function loadPlaces(path: string): Promise<Place[]> {
  let list = loaded.get(path);
  if (!list) {
    list = fetch(path)
      .then((r) => {
        if (!r.ok) throw Error(`place list ${r.status}`);
        return r.json() as Promise<{ format: string; columns: string[]; places: unknown[][] }>;
      })
      .then(readPlaces);
    list.catch(() => loaded.delete(path)); // A later try may work.
    loaded.set(path, list);
  }
  return list;
}

export function readPlaces(file: { format: string; columns: string[]; places: unknown[][] }): Place[] {
  if (file.format !== "ww.area-places.v1") throw Error("unknown place list");
  const at = (name: string) => file.columns.indexOf(name);
  const [id, name, kind, lon, lat, road, near, others] = [
    "place_id", "name", "kind", "lon_e7", "lat_e7", "road_m", "near", "other_names",
  ].map(at) as [number, number, number, number, number, number, number, number];
  return file.places.map((row) => ({
    id: row[id] as string,
    name: row[name] as string,
    kind: row[kind] as string,
    lon: (row[lon] as number) / 1e7,
    lat: (row[lat] as number) / 1e7,
    road_m: (row[road] as number | null) ?? null,
    near: (row[near] as string | null) ?? null,
    others: (row[others] as string[]) ?? [],
  }));
}

/** Lower case without accents, so "Kyelang" and "kyelang" match. */
export const fold = (text: string) => text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().trim();

const RANK: Record<string, number> = { city: 0, town: 1, pass: 2, village: 3 };

/** Whether `name` starts with what was typed, give or take one letter (two from eight letters): "Manli" finds Manali. */
export function nearly(name: string, query: string): boolean {
  const allowed = query.length >= 8 ? 2 : 1;
  if (name[0] !== query[0]) return false; // A wrong first letter is rare, and allowing it finds too much.
  let row = Array.from({ length: name.length + 1 }, (_, i) => i);
  let before = row;
  for (let q = 1; q <= query.length; q++) {
    const next = [q];
    for (let n = 1; n <= name.length; n++) {
      const same = query[q - 1] === name[n - 1];
      next[n] = Math.min(row[n]! + 1, next[n - 1]! + 1, row[n - 1]! + (same ? 0 : 1));
      // Two letters the wrong way round count once.
      if (q > 1 && n > 1 && query[q - 1] === name[n - 2] && query[q - 2] === name[n - 1]) next[n] = Math.min(next[n]!, before[n - 2]! + 1);
    }
    before = row;
    row = next;
  }
  return Math.min(...row.slice(Math.max(0, query.length - allowed))) <= allowed;
}

/** Whether every typed letter is in the name, in order. */
function leftOut(name: string, query: string): boolean {
  let at = 0;
  for (const letter of name) if (letter === query[at]) at++;
  return at === query.length;
}

/** Up to `limit` places whose name, or another name, starts with what was typed (from the second letter). */
export function search(places: Place[], typed: string, limit = 8): Place[] {
  const query = fold(typed);
  if (query.length < 2) return [];
  const scored: [number, Place][] = [];
  for (const place of places) {
    const names = [place.name, ...place.others].map(fold);
    let score = -1;
    if (names[0] === query) score = 0;
    else if (names[0]!.startsWith(query)) score = 1;
    else if (names.some((n) => n.startsWith(query))) score = 2;
    else if (names.some((n) => n.split(/[\s-]+/).some((word) => word.startsWith(query)))) score = 3;
    if (score >= 0) scored.push([score * 10 + (RANK[place.kind] ?? 4), place]);
  }
  if (!scored.length && query.length >= 4) // Nothing is spelled that way: offer the near misses.
    for (const place of places)
    {
      const near = [place.name, ...place.others].map(fold).filter((n) => nearly(n, query));
      // A left-out letter is likelier than a wrong one: "Manli" is Manali before Mandi.
      if (near.length) scored.push([(near.some((n) => leftOut(n, query)) ? 0 : 10) + (RANK[place.kind] ?? 4), place]);
    }
  return scored
    .sort((a, b) => a[0] - b[0] || a[1].name.localeCompare(b[1].name) || a[1].id.localeCompare(b[1].id))
    .slice(0, limit)
    .map(([, place]) => place);
}

/** "Kangra, near Nagrota Bagwan" tells two places of one name apart. */
export const placeLabel = (place: Place) => (place.near ? `${place.name}, near ${place.near}` : place.name);

const EARTH_M = 6_371_008.8;
const radians = (degrees: number) => (degrees * Math.PI) / 180;

/** Metres between two points on the ground. */
export function metres(a: { lon: number; lat: number }, b: { lon: number; lat: number }) {
  const dLat = radians(b.lat - a.lat), dLon = radians(b.lon - a.lon);
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(radians(a.lat)) * Math.cos(radians(b.lat)) * Math.sin(dLon / 2) ** 2;
  return 2 * EARTH_M * Math.asin(Math.min(1, Math.sqrt(h)));
}

// As the server names a point (place_name in backend/io/area_route.py).
const NAMED_M = 1000, NAMING_REACH_M = 15_000;

/** A name for a point picked on the map: the place itself within 1 km, else "Near" the nearest town or village. */
export function pointName(places: Place[], lon: number, lat: number): string {
  let best: [number, Place] | null = null;
  for (const place of places) {
    const m = metres({ lon, lat }, place);
    if (place.kind === "pass" && m > NAMED_M) continue; // A pass is never used for "Near".
    if (m <= NAMING_REACH_M && (!best || m < best[0] || (m === best[0] && place.id < best[1].id))) best = [m, place];
  }
  if (!best) return "Point on the map";
  return best[0] <= NAMED_M ? best[1].name : `Near ${best[1].name}`;
}

/** The stored towns where the stored road passes them: a town is where its stretch starts, the last one where the road ends. */
export function storedTowns(context: ContextResponse): Town[] {
  return context.waypoints.map((w) => {
    const start = context.segments.find((s) => s.start_chainage_m === w.chainage_m);
    const [lon, lat] = start?.geometry_coordinates_lon_lat[0] ?? context.segments.at(-1)!.geometry_coordinates_lon_lat.at(-1)!;
    return { id: w.waypoint_id, name: w.name, lon, lat };
  });
}

/** The stored town a point counts as, within `radius` metres (AR-01), or null. */
export function asTown(towns: Town[], spot: { lon: number; lat: number }, radius: number): Town | null {
  let best: [number, Town] | null = null;
  for (const town of towns) {
    const m = metres(spot, town);
    if (m <= radius && (!best || m < best[0])) best = [m, town];
  }
  return best?.[1] ?? null;
}
