// E6. A place by typing (AR-02): suggestions from the second letter, from the area's own list, searched in the browser.
// Works with the keyboard alone (AR-16): arrows move, Enter chooses, Escape puts back what was there.
import { useId, useMemo, useState } from "react";
import { fold, placeLabel, search, metres, type Place, type Spot, type Town } from "./places.ts";

/** A choice from the field: a stored town keeps its id, so a trip between two of them uses the stored road. */
export type Choice = Spot & { town?: string };

type Suggestion = { key: string; label: string; kind: string; choice: Choice };

/** A listed place with a stored town's name within `radius` (stored_town_radius_m, AD-5) is that town. */
function suggestions(typed: string, places: Place[], towns: Town[], radius: number): Suggestion[] {
  const query = fold(typed);
  if (query.length < 2) return [];
  const stored = towns.filter((t) => fold(t.name).startsWith(query));
  const found = search(places, typed, 8).filter(
    (p) => !stored.some((t) => fold(t.name) === fold(p.name) && metres(p, t) <= radius),
  );
  return [
    ...stored.map((t) => ({ key: "town:" + t.id, label: t.name, kind: "town", choice: { ...t, town: t.id } })),
    ...found.map((p) => {
      const town = towns.find((t) => [p.name, ...p.others].some((n) => fold(n) === fold(t.name)) && metres(p, t) <= radius);
      const choice: Choice = town ? { ...town, town: town.id } : { lon: p.lon, lat: p.lat, name: p.name };
      return { key: p.id, label: placeLabel(p), kind: p.kind, choice };
    }),
  ].slice(0, 8);
}

export function PlaceField({
  id,
  label,
  value,
  places,
  towns,
  radius,
  choose,
  pick,
}: {
  id: string;
  label: string;
  value: string;
  /** Null while the list loads; the stored towns can be chosen meanwhile. */
  places: Place[] | null;
  towns: Town[];
  /** stored_town_radius_m from the area's built limits (AD-5). */
  radius: number;
  choose: (choice: Choice) => void;
  pick: () => void;
}) {
  const [typed, type] = useState<string | null>(null); // null: not editing, the chosen place is shown
  const [active, setActive] = useState(0);
  const list = useId();
  const options = useMemo(() => (typed === null ? [] : suggestions(typed, places ?? [], towns, radius)), [typed, places, towns, radius]);
  const open = options.length > 0;
  function take(s: Suggestion) {
    type(null);
    choose(s.choice);
  }
  const hint =
    typed !== null && fold(typed).length >= 2 && !open
      ? places
        ? "No place of that name in the list. Try another spelling, or pick on the map."
        : "Loading the place list…"
      : null;
  return (
    <div className="placeField">
      <label htmlFor={id}>{label}</label>
      <div className="placeInput">
        <input
          id={id}
          type="text"
          role="combobox"
          autoComplete="off"
          spellCheck={false}
          aria-autocomplete="list"
          aria-expanded={open}
          aria-controls={list}
          aria-activedescendant={open ? `${list}-${active}` : undefined}
          aria-describedby={hint ? `${id}-hint` : undefined}
          value={typed ?? value}
          onFocus={(e) => e.target.select()}
          onChange={(e) => {
            type(e.target.value);
            setActive(0);
          }}
          onBlur={() => type(null)}
          onKeyDown={(e) => {
            if (e.key === "ArrowDown" && open) {
              e.preventDefault();
              setActive((a) => (a + 1) % options.length);
            } else if (e.key === "ArrowUp" && open) {
              e.preventDefault();
              setActive((a) => (a - 1 + options.length) % options.length);
            } else if (e.key === "Enter" && open) {
              e.preventDefault();
              take(options[active]!);
            } else if (e.key === "Escape" && typed !== null) {
              e.preventDefault();
              e.stopPropagation(); // Puts the place back; a second Escape closes the sheet.
              type(null);
            }
          }}
        />
        <button type="button" id={`${id}-pick`} className="pickOnMap" onClick={pick} aria-label={`Pick on map, ${label.toLowerCase()}`}>
          Pick on map
        </button>
      </div>
      {open && (
        <ul id={list} role="listbox" aria-label={`Places for ${label.toLowerCase()}`} className="suggestions">
          {options.map((s, i) => (
            <li
              key={s.key}
              id={`${list}-${i}`}
              role="option"
              aria-selected={i === active}
              onMouseDown={(e) => e.preventDefault()} // Keeps the focus in the box, so the choice is not lost on blur.
              onClick={() => take(s)}
            >
              {s.label} <span className="kind">{s.kind}</span>
            </li>
          ))}
        </ul>
      )}
      {hint && (
        <p id={`${id}-hint`} className="fine" role="status">
          {hint}
        </p>
      )}
    </div>
  );
}
