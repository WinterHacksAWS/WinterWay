// The header every page of the website shares: the home page (public/home.html), the fog camera
// (fog-camera/index.html) and these planner pages. Same mark, links, clock and menu, so it never changes between them.
import { useEffect, useState } from "react";

const PAGES = [
  ["/home.html", "Home"],
  ["#/plan", "Trip planner"],
  ["/fog-camera/", "Fog camera"],
  ["#/notices", "Road notices"],
] as const;
const MORE = [
  ["#/storm", "Storm example"],
  ["#/data", "Data & sources"],
  ["#/about", "About WinterWay"],
] as const;
export type Here = "plan" | "notices" | "data" | "about" | null;
const KEY: Record<string, Here> = { "#/plan": "plan", "#/notices": "notices", "#/data": "data", "#/about": "about" };

const clock = () =>
  new Date().toLocaleTimeString("en-IN", { timeZone: "Asia/Kolkata", hour: "numeric", minute: "2-digit", hour12: true }).toUpperCase() +
  " IST";

export function SiteHeader({ here }: { here: Here }) {
  const [now, tick] = useState(clock);
  useEffect(() => {
    const id = setInterval(() => tick(clock()), 10_000);
    return () => clearInterval(id);
  }, []);
  const current = (href: string) => (KEY[href] && KEY[href] === here ? "page" : undefined);
  return (
    <header className="site">
      <a className="brand" href="/home.html">
        <svg viewBox="0 0 44 32" aria-hidden="true">
          <path fill="currentColor" d="M0 3h7l9 17 5-9 3.7 6.8L16 32zm15 0h7l9 17L40 3h4L31 32z" />
          <path fill="currentColor" d="m27 3 3 6.3L33.5 3Z" />
        </svg>
        WinterWay
      </a>
      {/* The fog camera is its own page (fog-camera/index.html): the headers it needs could block this page's map. */}
      <nav className="pages" aria-label="Pages">
        {PAGES.map(([href, name]) => (
          <a key={href} href={href} aria-current={current(href)} className={current(href) ? "here" : undefined}>
            {name}
          </a>
        ))}
      </nav>
      <div className="util">
        <span className="watch">{now}</span>
        <details
          className="menu"
          key={location.hash}
          onKeyDown={(e) => {
            if (e.key === "Escape") {
              e.currentTarget.open = false;
              e.currentTarget.querySelector("summary")?.focus();
            }
          }}
          onBlur={(e) => {
            if (!e.currentTarget.contains(e.relatedTarget)) e.currentTarget.open = false;
          }}
        >
          <summary aria-label="Menu">
            <svg viewBox="0 0 26 26" aria-hidden="true">
              <path d="M1 10h24M1 16h24" />
            </svg>
          </summary>
          <nav aria-label="Menu" onClick={(e) => e.currentTarget.parentElement?.removeAttribute("open")}>
            {[...PAGES, ...MORE].map(([href, name]) => (
              <a key={href} href={href} aria-current={current(href)}>
                {name}
              </a>
            ))}
          </nav>
        </details>
      </div>
    </header>
  );
}
