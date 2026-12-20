// Official government alerts in words (E9): those for this trip first, then the rest of the state's.
import type { OfficialAlert } from "./contract/ww.v1.ts";
import { day, time } from "./format.ts";
import { applying, type AlertsView } from "./useAlerts.ts";

const at = (utc: string) => `${day(utc)}, ${time(utc)}`;

function Alert({ a }: { a: OfficialAlert }) {
  return (
    <li className={`alert s-${a.severity}`}>
      <p className="alertHead">
        <strong>{a.event}</strong> {a.severity !== "Unknown" && <span>{a.severity}</span>}
      </p>
      <p>{a.headline}</p>
      {a.instruction && <p>{a.instruction}</p>}
      <p className="fine">
        Until {at(a.expires_utc)} · {a.issuer} · <a href={a.url} rel="noreferrer" target="_blank">Open the alert</a>
      </p>
    </li>
  );
}

export function AlertList({ view }: { view: AlertsView }) {
  if (!view) return <p className="fine" role="status">Checking official alerts…</p>;
  if (view.state === "UNAVAILABLE")
    return <p>Official alerts couldn't be checked just now. Reload the page to try again.</p>;
  const mine = applying(view), others = view.alerts.filter((a) => !mine.includes(a));
  return (
    <div className="alertList">
      {mine.length ? <ul>{mine.map((a) => <Alert key={a.alert_id} a={a} />)}</ul> : (
        <p className="allClear"><strong>No official alerts for this trip.</strong></p>
      )}
      {others.length > 0 && (
        <details>
          <summary>{others.length} other {others.length === 1 ? "alert" : "alerts"} in Himachal Pradesh</summary>
          <ul>{others.map((a) => <Alert key={a.alert_id} a={a} />)}</ul>
        </details>
      )}
      {view.checked_utc && <p className="fine">Government of India alert feed (NDMA SACHET), checked {at(view.checked_utc)}.</p>}
    </div>
  );
}
