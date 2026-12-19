import type { AssessResponse, ContextResponse, Traversal } from "./contract/ww.v1.ts";
import { sun, solarEvents } from "./sunlight.ts";
type Point = [number, number];
// Distances below are weights for the animated dot within one polyline.
// All journey distances and timestamps displayed by the app come from ww.v1.
const rad = Math.PI / 180;
function metres([x, y]: Point, [u, v]: Point) {
  const a =
    Math.sin(((v - y) * rad) / 2) ** 2 +
    Math.cos(y * rad) * Math.cos(v * rad) * Math.sin(((u - x) * rad) / 2) ** 2;
  return 12742000 * Math.asin(Math.min(1, Math.sqrt(a)));
}
export function along(line: Point[]) {
  const axis = [0];
  for (let i = 1; i < line.length; i++) axis.push(axis[i - 1]! + metres(line[i - 1]!, line[i]!));
  return (fraction: number): Point => {
    if (fraction <= 0) return line[0]!;
    if (fraction >= 1) return line.at(-1)!;
    const d = fraction * axis.at(-1)!;
    let a = 0,
      b = line.length - 1;
    while (b - a > 1) {
      const m = (a + b) >>> 1;
      if (axis[m]! <= d) a = m;
      else b = m;
    }
    const u = (d - axis[a]!) / (axis[b]! - axis[a]! || 1);
    const p = line[a]!,
      q = line[b]!;
    return [p[0] + u * (q[0] - p[0]), p[1] + u * (q[1] - p[1])];
  };
}
export function drive(c: Pick<ContextResponse, "segments">, trip: AssessResponse) {
  const start = Date.parse(trip.outbound.departure_utc);
  const offset = (stamp: string) => Date.parse(stamp) - start;
  const arrive = offset(trip.destination_arrival_utc),
    leave = offset(trip.return_departure_utc),
    length = offset(trip.home_arrival_utc);
  if (!(0 < arrive && arrive <= leave && leave < length)) return;
  const paths = new Map(c.segments.map((s) => [s.segment_id, along(s.geometry_coordinates_lon_lat)]));
  function build(list: Traversal[], first: number, end: number) {
    const spans = list.map((t) => ({
      t,
      from: offset(t.entry_utc),
      mid: offset(t.passage_utc),
      to: offset(t.exit_utc),
      path: paths.get(t.segment_id),
    }));
    if (
      spans.at(-1)?.to !== end ||
      spans.some(
        (s, i) =>
          !s.path || !(s.from < s.mid && s.mid < s.to) || s.from !== (i ? spans[i - 1]!.to : first),
      )
    )
      return;
    return (ms: number) => {
      const { t, from, mid, to, path } = spans.find((s) => s.to > ms) ?? spans.at(-1)!;
      const progress =
        ms < mid ? (0.5 * (ms - from)) / (mid - from) : 0.5 + (0.5 * (ms - mid)) / (to - mid);
      const f = t.direction === "DECREASING_CHAINAGE" ? 1 - progress : progress;
      return { position: path!(f), id: t.segment_id, km: (t.start_chainage_m + f * t.length_m) / 1000 };
    };
  }
  const outward = build(trip.outbound.traversals, 0, arrive),
    back = build(trip.return.traversals, leave, length);
  if (!outward || !back) return;
  const at = (ms: number) =>
    ms >= leave
      ? { ...back(ms), stage: "Return" }
      : { ...outward(Math.min(ms, arrive)), stage: ms >= arrive ? "Stop" : "Outward" };
  const events = solarEvents(start, length, (t) => at(t).position);
  const frame = (ms: number) => {
    const position = at(ms);
    return { ...position, instant: start + ms, solar: sun(start + ms, position.position) };
  };
  return { start, arrive, leave, length, at, events, frame };
}
export type Drive = NonNullable<ReturnType<typeof drive>>;
export type Frame = ReturnType<Drive["frame"]>;
