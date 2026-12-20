import { useMemo } from "react";
import type { ContextResponse } from "./contract/ww.v1.ts";
import type { Frame } from "./drive.ts";
import type { PickProps } from "./Stretch.tsx";

type Point = [number, number];
const rad = Math.PI / 180;
export function project([lon, lat]: Point): Point {
  return [lon * rad, -Math.asinh(Math.tan(lat * rad))];
}

// Preserve every original vertex and the same Mercator aspect in both axes.
// No terrain, road interpolation or request to another map provider.
function outline(context: ContextResponse, ids: string[]) {
  const lines = context.segments
    .filter((s) => ids.includes(s.segment_id))
    .map((s) => ({
      id: s.segment_id,
      points: s.geometry_coordinates_lon_lat.map(project),
    }));
  const points = lines.flatMap((s) => s.points);
  const x = points.map((p) => p[0]),
    y = points.map((p) => p[1]);
  const left = Math.min(...x),
    top = Math.min(...y),
    width = Math.max(...x) - left,
    height = Math.max(...y) - top;
  const scale = Math.min(540 / width, 230 / height);
  if (!Number.isFinite(scale) || scale <= 0) return;
  const place = ([x, y]: Point): Point => [
    300 + (x - left - width / 2) * scale,
    145 + (y - top - height / 2) * scale,
  ];
  return { place, paths: lines.map((s) => ({ id: s.id, d: "M" + s.points.map(place).join("L") })) };
}

export function RouteOutline({
  context,
  ids,
  selected,
  onSelect,
  frame,
}: PickProps & { context: ContextResponse; frame?: Frame }) {
  const shape = useMemo(() => outline(context, ids), [context, ids]);
  if (!shape) return <p className="loading">The map is unavailable. Your times are still shown.</p>;
  const marker = frame && shape.place(project(frame.position));
  return (
    <section className="map outline">
      <p>
        Road outline <span className="fine">Terrain unavailable</span>
      </p>
      <svg
        viewBox="0 0 600 290"
        role="img"
        aria-label="Road from the trip plan. Use the previous and next stretch buttons below to select a stretch."
        fill="none"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        {shape.paths.map((s) => (
          <path
            key={s.id}
            d={s.d}
            stroke={s.id === selected ? "var(--ink)" : "var(--accent)"}
            strokeWidth={s.id === selected ? 10 : 4}
            vectorEffect="non-scaling-stroke"
          />
        ))}
        {marker && (
          <circle
            cx={marker[0]}
            cy={marker[1]}
            r="8"
            fill="var(--accent)"
            stroke="var(--paper)"
            strokeWidth="3"
          />
        )}
        {shape.paths.map((s) => (
          <path
            key={s.id}
            d={s.d}
            stroke="transparent"
            strokeWidth="24"
            vectorEffect="non-scaling-stroke"
            onClick={() => onSelect(s.id)}
          />
        ))}
      </svg>
      <a href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a>
    </section>
  );
}
