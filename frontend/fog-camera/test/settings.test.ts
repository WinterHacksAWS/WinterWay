import { expect, test } from "vitest";
import { load, NAMES, PRESETS, save, SETTINGS } from "../src/settings.ts";

const keep = (text: string | null) => () => ({ getItem: () => text });

test("every look stays within its sliders, and Off changes nothing", () => {
  for (const { settings } of Object.values(PRESETS)) for (const name of NAMES) {
    expect(settings[name]).toBeGreaterThanOrEqual(SETTINGS[name].min);
    expect(settings[name]).toBeLessThanOrEqual(SETTINGS[name].max);
  }
  expect(PRESETS.off!.settings).toMatchObject({ fog: 0, contrast: 1, even: 0, exposure: 1, gamma: 1, steady: 0, smooth: 0, lines: 0, grey: 0 });
  expect(Object.keys(PRESETS)).not.toContain("cartoon"); // Not relevant to seeing the road in fog.
  expect(NAMES.some((name) => /cartoon/i.test(SETTINGS[name].label))).toBe(false);
});

test("a choice is remembered", () => {
  let text = "";
  const mine = { ...load(keep(null)), preset: "own", settings: { ...PRESETS.night!.settings, fog: 0.42 }, split: 20, marking: false, model: "tiny" as const };
  save(() => ({ setItem: (_, value) => { text = value; } }), mine);
  expect(load(keep(text))).toEqual(mine);
});

test("damaged, old or refused storage never breaks the page", () => {
  const start = load(keep(null));
  for (const bad of ["", "{", "5", "[]"]) expect(load(keep(bad)).settings).toEqual(start.settings);
  expect(load(() => { throw new Error("refused"); })).toEqual(start);
  expect(() => save(() => { throw new Error("refused"); }, start)).not.toThrow();
  const odd = load(keep(JSON.stringify({ preset: "toString", settings: { fog: 99, gamma: "x" }, split: -5, model: "constructor" })));
  expect(odd).toMatchObject({ preset: "own", split: 0, model: "auto", marking: true });
  expect(odd.settings).toEqual({ ...start.settings, fog: 1 });
});
