import { useEffect, useState } from "react";

import type { Plan } from "./useTrip.ts";

function readPlan(query: string): Plan | undefined {
  const params = new URLSearchParams(query);
  if (params.size !== 5) return;
  const from = params.get("from"),
    to = params.get("to"),
    date = params.get("date"),
    time = params.get("time"),
    stay = params.get("stay");
  if (!from || !to || from === to || !date || !time || !stay) return;
  if (!/^\d{4}-\d\d-\d\d$/.test(date) || !/^([01]\d|2[0-3]):[0-5]\d$/.test(time)) return;
  if (!/^\d{1,3}$/.test(stay) || Number(stay) > 240 || Number(stay) % 15 !== 0) return;
  return { from, to, date, time, stay: Number(stay) };
}
function readPage() {
  const hash = location.hash || "#/";
  if (hash === "#/" || hash === "#/plan") return { name: "home" } as const; // The trip planner. The home page is /home.html.
  if (hash === "#/data") return { name: "data" } as const;
  if (hash === "#/about") return { name: "about" } as const;
  if (hash === "#/storm") return { name: "storm" } as const;
  if (hash === "#/notices") return { name: "notices" } as const;
  const match = /^#\/stretch\/([^/?#]+)(?:\?([^#]*))?$/.exec(hash);
  const id = match?.[1];
  if (id && match) {
    try {
      const plan = match[2] === undefined ? undefined : readPlan(match[2]);
      if (!plan && match[2] !== undefined) return { name: "invalid" } as const;
      return { name: "stretch", id: decodeURIComponent(id), plan } as const;
    } catch {
      /* an incomplete escape is an invalid link */
    }
  }
  return { name: "missing" } as const;
}

export type Page = ReturnType<typeof readPage>;
export function stretchLink(id: string, plan: Plan) {
  // E6: a trip on another road is not put in the address, only the stretch. The trip stays in the tab's storage.
  if (plan.route) return "#/stretch/" + encodeURIComponent(id);
  const { from, to, date, time, stay } = plan;
  const params = new URLSearchParams({ from, to, date, time, stay: String(stay) });
  return "#/stretch/" + encodeURIComponent(id) + "?" + params;
}

export function usePage() {
  const [page, show] = useState(readPage);
  useEffect(() => {
    function navigate() {
      show(readPage());
      document.querySelector("main")?.focus({ preventScroll: true });
      document.documentElement.scrollTop = 0;
    }
    window.addEventListener("hashchange", navigate);
    return () => window.removeEventListener("hashchange", navigate);
  }, []);
  return page;
}
