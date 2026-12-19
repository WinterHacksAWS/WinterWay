// What the person can change, the ready-made looks, and remembering the choice.

export const SETTINGS = {
  fog: { label: "Fog removal", min: 0, max: 1, step: 0.01 },
  contrast: { label: "Most contrast added", min: 1, max: 10, step: 0.1 },
  even: { label: "Even out brightness", min: 0, max: 1, step: 0.01 },
  exposure: { label: "Exposure", min: 0.5, max: 3, step: 0.01 },
  gamma: { label: "Gamma (lower is brighter)", min: 0.4, max: 1.6, step: 0.01 },
  steady: { label: "Steady the video", min: 0, max: 0.95, step: 0.01 },
  smooth: { label: "Remove grain", min: 0, max: 1, step: 0.01 },
  lines: { label: "Highlight bright lines", min: 0, max: 1, step: 0.01 },
  grey: { label: "Black and white", min: 0, max: 1, step: 0.01 },
  cartoon: { label: "Cartoon (0 off, 1 on)", min: 0, max: 1, step: 1 },
  tones: { label: "Cartoon shades", min: 2, max: 10, step: 1 },
  outline: { label: "Cartoon outlines", min: 0, max: 1, step: 0.01 },
  flat: { label: "Cartoon smoothing", min: 0, max: 1, step: 0.01 },
} as const;

export type Name = keyof typeof SETTINGS;
export type Settings = Record<Name, number>;
export const NAMES = Object.keys(SETTINGS) as Name[];

const PLAIN: Settings = { fog: 0, contrast: 1, even: 0, exposure: 1, gamma: 1, steady: 0, smooth: 0, lines: 0, grey: 0, cartoon: 0, tones: 5, outline: 0.9, flat: 0.5 };

// Chosen by eye.
export const PRESETS: Record<string, { label: string; settings: Settings }> = {
  light: { label: "Light fog", settings: { ...PLAIN, fog: 0.65, contrast: 1.8, even: 0.15, exposure: 1.05, gamma: 0.95, steady: 0.3, smooth: 0.3 } },
  dense: { label: "Dense fog", settings: { ...PLAIN, fog: 0.95, contrast: 3.5, even: 0.35, exposure: 1.1, gamma: 0.9, steady: 0.4, smooth: 0.6 } },
  lines: { label: "Bright lines", settings: { ...PLAIN, fog: 0.95, contrast: 3.5, even: 0.45, gamma: 0.95, steady: 0.45, smooth: 0.7, lines: 0.9, grey: 1 } },
  night: { label: "Night boost", settings: { ...PLAIN, fog: 0.3, contrast: 2.5, even: 0.45, exposure: 1.6, gamma: 0.7, steady: 0.5, smooth: 0.8 } },
  cartoon: { label: "Cartoon", settings: { ...PLAIN, fog: 0.9, contrast: 3, even: 0.4, exposure: 1.1, gamma: 0.9, steady: 0.6, smooth: 0.6, lines: 0.7, cartoon: 1 } },
  off: { label: "Off", settings: PLAIN },
};

export const MODELS = { auto: "Automatic", nano: "Fast", tiny: "Careful" } as const;
export interface Saved { preset: string; settings: Settings; split: number; marking: boolean; model: keyof typeof MODELS }
const first = (): Saved => ({ preset: "dense", settings: PRESETS.dense!.settings, split: 50, marking: true, model: "auto" });

const STORE = "winterway.fog-camera.v1";
const within = (value: unknown, min: number, max: number, otherwise: number) =>
  typeof value === "number" && Number.isFinite(value) ? Math.min(max, Math.max(min, value)) : otherwise;

/** Anything missing or damaged falls back to the starting choice. */
export function load(storage: () => Pick<Storage, "getItem">): Saved {
  const start = first();
  try {
    const old = JSON.parse(storage().getItem(STORE) ?? "null") as Partial<Saved> | null;
    if (!old) return start;
    const preset = String(old.preset), ready = Object.hasOwn(PRESETS, preset);
    const settings = { ...(ready ? PRESETS[preset]!.settings : start.settings) };
    if (!ready) for (const name of NAMES) settings[name] = within(old.settings?.[name], SETTINGS[name].min, SETTINGS[name].max, settings[name]);
    return {
      preset: ready ? preset : "own", settings, split: within(old.split, 0, 100, 50),
      marking: old.marking !== false, model: old.model && Object.hasOwn(MODELS, old.model) ? old.model : "auto",
    };
  } catch {
    return start;
  }
}

export function save(storage: () => Pick<Storage, "setItem">, saved: Saved): void {
  try { storage().setItem(STORE, JSON.stringify(saved)); } catch { /* The browser may refuse. The page still works. */ }
}
