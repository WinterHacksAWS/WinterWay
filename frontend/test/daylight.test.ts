import assert from "node:assert/strict";
import test from "node:test";
import { readFileSync } from "node:fs";
import { instant, IST, istDate, sun, solarEvents, minute, day } from "../src/sunlight.ts";
import { drive, along } from "../src/drive.ts";
import type { AssessResponse, Segment } from "../src/contract/ww.v1.ts";
import { time as display } from "../src/format.ts";
import { palette } from "../src/lighting.ts";

const read = (name: string) => JSON.parse(readFileSync(new URL(name, import.meta.url), "utf8"));
// Preserve Daylight’s original rounding oracle in the test only. Actual UI uses format.ts.
const clock = (t: number) =>
  new Date(Math.round(t / minute) * minute + IST).toISOString().slice(11, 16);
test("IST across leap day and midnight, regardless of browser time zone", () => {
  assert.equal(instant("2028-02-29", "00:00"), Date.parse("2028-02-28T18:30:00Z"));
  const t = instant("2028-02-29", "23:55") + 10 * minute;
  assert.equal(clock(t), "00:05");
  assert.equal(istDate(t), "2028-03-01");
});
test("120 level-horizon events and 420 positions against Astronomy Engine 2.1.19", () => {
  const reference = read("solar-reference.json") as [
    string,
    string,
    [number, number],
    [number, number],
    [number, number, number][],
  ][];
  let seconds = 0,
    elevation = 0,
    azimuth = 0;
  assert.equal(reference.length, 60);
  for (const [date, place, point, times, angles] of reference) {
    const t = instant(date);
    const events = solarEvents(t, day, () => point);
    assert.deepEqual(
      events.map((e) => e.label),
      ["Sunrise", "Sunset"],
      place,
    );
    for (const [i, e] of events.entries())
      seconds = Math.max(seconds, Math.abs(e.at / 1000 - times[i]!));
    for (const [hour, h, a] of angles) {
      const s = sun(t + hour * 60 * minute, point);
      elevation = Math.max(elevation, Math.abs(s.altitude - h));
      azimuth = Math.max(azimuth, Math.abs(((s.azimuth - a + 540) % 360) - 180));
    }
  }
  console.log("Largest absolute differences", { seconds, elevation, azimuth });
  assert.ok(seconds < 5 && elevation < 0.02 && azimuth < 0.06);
});
test("marker follows both saved legs with an unchanged position throughout the stop", () => {
  const trip: AssessResponse = read("../../docs/evidence/m3-genuine-live-trip.response.json");
  const r = read("../../data/route/shimla-narkanda-r1-3c42339fa46f/route.json");
  const segments: Segment[] = r.segments.map(
    (s: Segment & { first_vertex: number; last_vertex: number }) => ({
      ...s,
      geometry_coordinates_lon_lat: r.vertices
        .slice(s.first_vertex, s.last_vertex + 1)
        .map(([lng, lat]: [number, number]) => [lng / 1e7, lat / 1e7]),
    }),
  );
  const j = drive({ segments }, trip)!;
  const start = j.start;
  assert.equal(display(trip.destination_arrival_utc).replace(/\s/g, " "), "5:39 pm");
  assert.equal(display(trip.home_arrival_utc).replace(/\s/g, " "), "9:49 pm");
  assert.equal(clock(start + j.arrive), "17:40");
  assert.equal(clock(start + j.leave), "19:40");
  assert.equal(clock(start + j.length), "21:50");
  for (const leg of [trip.outbound, trip.return]) {
    for (const t of leg.traversals) {
      const line = segments.find(
        (s) => s.segment_id === t.segment_id,
      )!.geometry_coordinates_lon_lat;
      const from = leg === trip.outbound ? 0 : 1;
      for (const [stamp, f] of [
        [t.entry_utc, from],
        [t.passage_utc, 0.5],
        [t.exit_utc, 1 - from],
      ] as const) {
        const xy = j.at(Date.parse(stamp) - start).position;
        const expected = along(line)(f);
        assert.ok(Math.hypot(xy[0] - expected[0], xy[1] - expected[1]) < 1e-7);
      }
    }
  }
  assert.equal(j.at(j.arrive + 60000).stage, "Stop");
  assert.deepEqual(j.at(j.arrive).position, j.at(j.leave - 1).position);
  const [event] = solarEvents(start, j.length, (t) => j.at(t).position);
  assert.ok(event);
  assert.equal(event.label, "Sunset");
  assert.equal(clock(start + event.at), "17:20");
  assert.equal(j.at(event.at).km.toFixed(1), "51.5");
  const shifted = structuredClone(trip);
  const earlier = (s: string) => new Date(Date.parse(s) - 60 * minute).toISOString();
  shifted.return_departure_utc = earlier(trip.return_departure_utc);
  shifted.home_arrival_utc = earlier(trip.home_arrival_utc);
  shifted.stay_minutes = 60;
  for (const t of shifted.return.traversals)
    for (const key of ["entry_utc", "passage_utc", "exit_utc"] as const) t[key] = earlier(t[key]);
  assert.equal(j.length - drive({ segments }, shifted)!.length, 60 * minute);
  assert.equal(drive({ segments: [] }, trip), undefined);
});
// Regression only. No directions client or one-way schedule is shipped.
type LegacyPath = {
  geometry: { coordinates: number[][] };
  duration: number;
  legs: {
    annotation: { duration: number[] };
    steps: {
      duration: number;
      geometry: { coordinates: number[][] };
      maneuver?: { type: string };
    }[];
  }[];
};
function travelTimes(path: LegacyPath) {
  const points = path.geometry.coordinates,
    leg = path.legs?.[0];
  if (!(path.duration > 0)) return null;
  const weights = leg?.annotation?.duration;
  const time = [0];
  let i = 0,
    total = 0;
  for (const step of leg?.steps || []) {
    // OSRM encodes arrival as a zero-duration duplicate of the last vertex.
    if (step.maneuver?.type === "arrive") continue;
    const n = step.geometry.coordinates.length - 1;
    if (!n) continue;
    const w = weights?.slice(i, i + n);
    const sum = w?.reduce((a, b) => a + b, 0);
    for (let k = 0; k < n; k++) {
      total += step.duration * (sum ? w![k]! / sum : 1 / n);
      time.push(total);
    }
    i += n;
  }
  if (time.length !== points.length || !total) {
    // Some providers merge duplicate points between steps. Use the point
    // annotations directly in that case, scaled to the supplied route time.
    if (!weights || weights.length !== points.length - 1) return null;
    time.length = 1;
    total = 0;
    for (const duration of weights) time.push((total += duration));
    if (!total) return null;
  }
  return time.map((t) => (t / total) * path.duration * 1000);
}

test("one-way route includes turn times and ignores the duplicate OSRM arrival", () => {
  const coordinates: [number, number][] = [
    [77, 31],
    [77.1, 31],
    [77.2, 31],
    [77.3, 31],
  ];
  const leg = {
    annotation: { duration: [10, 20, 15] },
    steps: [
      { geometry: { coordinates: coordinates.slice(0, 3) }, duration: 36 },
      { geometry: { coordinates: coordinates.slice(2) }, duration: 15 },
      {
        geometry: { coordinates: [coordinates[3]!, coordinates[3]!] },
        duration: 0,
        maneuver: { type: "arrive" },
      },
    ],
  };
  const path = { geometry: { coordinates }, duration: 51, legs: [leg] };
  const time = travelTimes(path);
  assert.ok(time);
  assert.deepEqual(time.map(Math.round), [0, 12000, 36000, 51000]);
  const trip = {
    at(ms: number) {
      const end = time.findIndex((t) => t > ms);
      if (end < 0) return { position: coordinates.at(-1)!, stage: "Arrival" };
      const start = end - 1;
      const fraction = (ms - time[start]!) / (time[end]! - time[start]!);
      return {
        position: along([coordinates[start]!, coordinates[end]!])(fraction),
        stage: "Driving",
      };
    },
  };
  assert.ok(Math.abs(trip.at(24000).position[0] - 77.15) < 1e-8);
  assert.deepEqual(trip.at(12000).position, coordinates[1]);
  assert.equal(trip.at(51000).stage, "Arrival");
  assert.equal(travelTimes({ ...path, legs: [] }), null);
});
test("lighting and colour schedules are bounded from nadir to zenith", () => {
  for (let i = -900; i <= 900; i++)
    for (const morning of [true, false]) {
      const c = palette({ altitude: i / 10, morning });
      assert.ok(c.alpha >= 0 && c.alpha <= 1 && c.strength >= 0 && c.strength <= 1);
      assert.ok(!JSON.stringify(c).includes("NaN"));
    }
});
