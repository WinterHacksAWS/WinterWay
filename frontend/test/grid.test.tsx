// The grid of days and departures (A01), and the better plan taken from it. The API works out every cell.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { BestTime } from "../src/BestTime.tsx";
import type { ExposureTier, MatrixCell } from "../src/contract/ww.v1.ts";
import { better, nearest, type DayGrid } from "../src/useGrid.ts";

const cell = (time: string, stay: number, level: ExposureTier | null, extra: Partial<MatrixCell> = {}) => ({
  departure_time_local: time, stay_minutes: stay, unavailable: level ? null : "PAST", level, outbound_level: level, return_level: level,
  status: level ? "MODEL_CHECKS_PASS_ACCESS_UNVERIFIED" : null, complete: true, departure_utc: "2026-01-24T07:30:00Z",
  return_departure_utc: "2026-01-24T10:00:00Z", home_arrival_utc: "2026-01-24T12:49:00Z", distance_by_tier_m: null, main_range: null, ...extra,
}) as MatrixCell;
const day = (date: string, levels: Record<string, ExposureTier | null>): DayGrid => ({
  date, cells: Object.entries(levels).map(([k, level]) => cell(k.slice(0, 5), Number(k.slice(6)), level)),
});
const plan = { from: "A", to: "B", date: "2026-01-24", time: "13:00", stay: 120 };
afterEach(cleanup);

test("a shorter stay comes first, then another hour, then a low day", () => {
  const days = [
    day("2026-01-22", { "13:00/120": "LOW" }),
    day("2026-01-24", { "12:00/120": "LOW", "13:00/60": "LOW", "13:00/120": "MODERATE" }),
  ];
  expect(better(days, plan, "MODERATE")).toMatchObject({ time: "13:00", stay: 60 });
  expect(better([days[0]!, day("2026-01-24", { "12:00/120": "LOW", "13:00/60": "MODERATE" })], plan, "MODERATE")).toMatchObject({ time: "12:00", stay: 120 });
  expect(better([days[0]!, day("2026-01-24", { "12:00/120": "HIGH" })], plan, "HIGH")).toMatchObject({ date: "2026-01-22" });
});

test("missing data and officially blocked trips are never offered, and a low trip needs nothing better", () => {
  const blocked = { ...day("2026-01-24", {}), cells: [cell("12:00", 120, "LOW", { status: "NOT_ADVISABLE_OFFICIAL" }), cell("11:00", 120, "UNKNOWN")] };
  expect(better([blocked], plan, "HIGH")).toBeNull();
  expect(better([day("2026-01-24", { "12:00/120": "LOW" })], plan, "LOW")).toBeNull();
  expect(better([day("2026-01-24", { "12:00/120": "LOW" })], plan, "UNKNOWN")).toBeNull();
  expect([nearest(0), nearest(95), nearest(240)]).toEqual([60, 120, 240]);
});

test("the grid names every cell, marks the plan, and changes it only on a click", () => {
  const onPlan = vi.fn();
  const days = [day("2026-01-24", { "12:00/120": null, "13:00/60": "LOW", "13:00/120": "HIGH" })];
  render(<BestTime grid={{ days, failed: false }} plan={plan} level="HIGH" onPlan={onPlan} back={null} />);
  expect(screen.getByRole("button", { name: /leave 1 pm: High/ }).getAttribute("aria-pressed")).toBe("true");
  expect(screen.getByText("Past")).toBeTruthy();
  expect(onPlan).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Try it" }));
  expect(onPlan).toHaveBeenCalledWith(expect.objectContaining({ time: "13:00", stay: 60 }));
});

test("a grid that can't be had says so and hides nothing else", () => {
  render(<BestTime grid={{ days: null, failed: true }} plan={plan} level="HIGH" onPlan={() => {}} back={null} />);
  expect(screen.getByText(/can't be shown right now. Your trip is not affected/)).toBeTruthy();
});
