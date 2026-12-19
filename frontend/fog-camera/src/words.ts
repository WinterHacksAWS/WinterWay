import type { Box } from "./boxes.ts";
import type { Level } from "./fog.ts";

export const FOG: Record<Level, string> = {
  little: "Not much seen", some: "Some", thick: "Thick", unknown: "Too dark to tell",
};
const MANY: Record<string, string> = { person: "people", bus: "buses" };

/** Never says that nothing is there, only that nothing was recognised. */
export function found(boxes: Box[]): string {
  if (boxes.length === 0) return "Nothing. Something may still be there.";
  const counts = new Map<string, number>();
  for (const { name } of boxes) counts.set(name, (counts.get(name) ?? 0) + 1);
  return [...counts].map(([name, n]) => `${n} ${n === 1 ? name : MANY[name] ?? `${name}s`}`).join(", ");
}
