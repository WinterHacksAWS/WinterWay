// Official government alerts beside the trip on screen (E9). The API reads the feed and decides what is on this road.
import { useEffect, useState } from "react";
import { alerts } from "./api.ts";
import type { AlertsResponse, AssessResponse, OfficialAlert } from "./contract/ww.v1.ts";

/** null while they are being checked. A feed that can't be read is said so, never shown as "no alerts". */
export type AlertsView = Pick<AlertsResponse, "state" | "checked_utc" | "alerts"> | null;

export function useAlerts(trip: AssessResponse | null, routeKey: string | null): AlertsView {
  const [kept, keep] = useState<{ plan: string; view: AlertsView }>({ plan: "", view: null });
  const plan = trip?.mode === "LIVE" ? trip.plan_id : "";
  useEffect(() => {
    if (!trip || !plan) return;
    const cancel = new AbortController();
    alerts({
      schema_version: "ww.v1", mode: "LIVE", trip_start_utc: trip.outbound.departure_utc, trip_end_utc: trip.home_arrival_utc,
      ...(routeKey && { route_key: routeKey }),
    }, cancel.signal).then(
      (answer) => { if (!cancel.signal.aborted) keep({ plan, view: answer }); },
      () => { if (!cancel.signal.aborted) keep({ plan, view: { state: "UNAVAILABLE", checked_utc: null, alerts: [] } }); },
    );
    return () => cancel.abort();
  }, [plan]);
  return kept.plan === plan ? kept.view : null;
}

/** The alerts in force on this road during this trip. */
export const applying = (view: AlertsView): OfficialAlert[] => view?.alerts.filter((a) => a.on_road && a.during_trip) ?? [];
