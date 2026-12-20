"""Official alerts for Himachal Pradesh, from India's disaster authority (NDMA SACHET), read live (E9).

The state feed lists alerts by the state's disaster authority, IMD Shimla and DGRE (avalanches). Each links to its
own CAP 1.2 record, and that to the outline of the area it covers. A record is used only if its status is Actual
and it was not cancelled or replaced.

An alert is information beside a trip. It never changes a weather level or road access, and no alert never means
that a road is open. When the feed can't be read, that is said: it is never shown as "no alerts".

The answer is kept in memory for ten minutes, so the source is asked gently however many people look.
"""

import re
import threading
import urllib.request
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from xml.etree import ElementTree

HOST = "https://sachet.ndma.gov.in/cap_public_website/"
FEED = HOST + "rss/rss_himachal.xml"
SOURCE = "NDMA SACHET, the Government of India's alert feed for Himachal Pradesh"
KEEP = timedelta(minutes=10)  # How long an answer is used before the source is asked again
USABLE = timedelta(hours=2)  # A last good answer this old may still be shown, with its own time, if the source fails
RECENT = timedelta(days=7)  # Alerts last hours to a few days; older entries of the feed are not opened
MOST = 12  # records opened for one answer
TIMEOUT_S = 5
MAX_BYTES = 4_000_000  # An area outline of several districts is under 1 MB

_ENTRY = re.compile(r"FetchXMLFile\?identifier=(\d{6,24})\".{0,2000}?<span class=\"comments\">([^<]{10,40})</span>", re.DOTALL)
_CAP = "{urn:oasis:names:tc:emergency:cap:1.2}"

Fetch = Callable[[str], bytes]


class AlertsError(Exception):
    """The source could not be read or its answer not understood."""


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "WinterWay/1.0"})  # noqa: S310 (https, fixed host)
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:  # noqa: S310
            body = response.read(MAX_BYTES + 1)
    except OSError as error:  # URLError, HTTPError and timeouts
        raise AlertsError("the alert feed can't be reached") from error
    if len(body) > MAX_BYTES:
        raise AlertsError("the answer is too large")
    return body


def _xml(body: bytes) -> ElementTree.Element:
    if b"<!DOCTYPE" in body[:4096] or b"<!ENTITY" in body:
        raise AlertsError("a document type is not accepted")
    try:
        return ElementTree.fromstring(body)  # noqa: S314 (no document type or entities, size limited)
    except ElementTree.ParseError as error:
        raise AlertsError("an alert record can't be read") from error


def _when(text: str | None) -> datetime:
    try:
        instant = datetime.fromisoformat(text or "")
    except ValueError as error:
        raise AlertsError("an alert has no usable time") from error
    if instant.tzinfo is None:
        raise AlertsError("an alert time has no time zone")
    return instant.astimezone(UTC)


def entries(body: bytes) -> list[tuple[str, datetime]]:
    """(identifier, when it was listed) for every alert of the state feed, newest first as given."""
    text = body.decode("utf-8", "replace")
    if "CAP" not in text:
        raise AlertsError("the feed's answer is not the alert list")
    found = []
    for identifier, listed in _ENTRY.findall(text):
        try:
            found.append((identifier, parsedate_to_datetime(listed).astimezone(UTC)))
        except (TypeError, ValueError) as error:
            raise AlertsError("a feed entry has no usable date") from error
    if not found and "FetchXMLFile" in text:
        raise AlertsError("the feed's layout has changed")
    return found


def record(body: bytes, identifier: str) -> dict | None:
    """One alert from its CAP record, or None when it is a test, cancelled or only a system message."""
    root = _xml(body)
    if root.findtext(f"{_CAP}status") != "Actual" or root.findtext(f"{_CAP}msgType") not in ("Alert", "Update"):
        return None
    infos = root.findall(f"{_CAP}info")
    if not infos:
        raise AlertsError("an alert has no content")
    info = next((i for i in infos if (i.findtext(f"{_CAP}language") or "").lower().startswith("en")), infos[0])
    text = lambda name: (info.findtext(f"{_CAP}{name}") or "").strip()  # noqa: E731
    starts = [_when(t) for t in (text("onset"), text("effective")) if t] or [_when(root.findtext(f"{_CAP}sent"))]
    altitudes = []
    for area in info.findall(f"{_CAP}area"):
        try:
            altitudes.append(float(area.findtext(f"{_CAP}altitude") or 0))
        except ValueError:
            altitudes.append(0.0)
    return {
        "alert_id": identifier,
        "event": text("event") or "Alert",
        "severity": text("severity") if text("severity") in ("Extreme", "Severe", "Moderate", "Minor") else "Unknown",
        "headline": (text("headline") or text("description") or text("event"))[:600],
        "instruction": text("instruction")[:600] or None,
        "area": "; ".join(filter(None, ((a.findtext(f"{_CAP}areaDesc") or "").strip() for a in info.findall(f"{_CAP}area"))))[:400],
        "issuer": ((info.findtext(f"{_CAP}senderName") or root.findtext(f"{_CAP}sender") or "").strip() or "Not named")[:120],
        "above_m": min(altitudes) or None if altitudes else None,
        "starts": min(starts),
        "expires": _when(text("expires")),
        "replaces": tuple(re.findall(r"\d{12,24}", root.findtext(f"{_CAP}references") or "")),
        "url": f"{HOST}FetchXMLFile?identifier={identifier}",
    }


def outlines(body: bytes) -> list[list[tuple[float, float]]]:
    """The alert's areas as (lon, lat) rings. The source writes latitude first."""
    rings = []
    for node in _xml(body).iter():
        if node.tag.rsplit("}", 1)[-1] != "polygon" or not node.text:
            continue
        try:
            ring = [(float(lon), float(lat)) for lat, lon in (p.split(",")[:2] for p in node.text.split())]
        except ValueError as error:
            raise AlertsError("an alert outline can't be read") from error
        if len(ring) >= 3:
            rings.append(ring)
    return rings


def inside(lon: float, lat: float, ring: list[tuple[float, float]]) -> bool:
    within, (x0, y0) = False, ring[-1]
    for x, y in ring:
        if (y > lat) != (y0 > lat) and lon < (x0 - x) * (lat - y) / (y0 - y) + x:
            within = not within
        x0, y0 = x, y
    return within


def read(now: datetime, get: Fetch = fetch) -> list[dict]:
    """Every alert in force now or still to come, with its outlines (None if the source gave none)."""
    listed = [i for i, when in entries(get(FEED)) if now - when < RECENT][:MOST]
    with ThreadPoolExecutor(6) as pool:
        records = [r for r in pool.map(lambda i: record(get(f"{HOST}FetchXMLFile?identifier={i}"), i), listed) if r]
        replaced = {i for r in records for i in r["replaces"]}
        live = [r for r in records if r["expires"] > now and r["alert_id"] not in replaced]

        def outline(r: dict) -> list | None:
            try:
                return outlines(get(f"{HOST}FetchPolygonXMLFile?identifier={r['alert_id']}")) or None
            except AlertsError:
                return None  # Where it applies is then not known, and it is shown for every road.

        for r, rings in zip(live, pool.map(outline, live)):
            r["rings"] = rings
    return live


class Alerts:
    """The last good answer, kept for every request of this process."""

    def __init__(self, get: Fetch = fetch):
        self._get, self._lock = get, threading.Lock()
        self._kept: tuple[datetime, list[dict]] | None = None
        self._failed: datetime | None = None

    def current(self, now: datetime) -> tuple[datetime, list[dict]] | None:
        """(when it was checked, the alerts), or None when the source can't be read and nothing recent is kept."""
        with self._lock:
            if self._kept and now - self._kept[0] < KEEP:
                return self._kept
            if self._failed is None or now - self._failed > timedelta(minutes=1):  # Not asked again at once after a failure
                try:
                    self._kept, self._failed = (now, read(now, self._get)), None
                    return self._kept
                except AlertsError:
                    self._failed = now
            return self._kept if self._kept and now - self._kept[0] < USABLE else None


def on_road(alert: dict, places: list[tuple[float, float, float | None]]) -> bool:
    """Whether an alert covers any (lon, lat, height) of a road.

    "Above 3000 m" leaves out places known to be lower. A place of unknown height, or an alert without an outline,
    counts as covered, so that nothing is hidden by what isn't known.
    """
    for lon, lat, height in places:
        if alert["above_m"] and height is not None and height < alert["above_m"]:
            continue
        if alert["rings"] is None or any(inside(lon, lat, ring) for ring in alert["rings"]):
            return True
    return False
