// Geometric solar centre, NOAA/Meeus equations. See NOAA GML solar calculator
// spreadsheets. All internal timestamps are absolute UTC milliseconds.
export const minute = 60000,
  day = 1440 * minute,
  IST = 330 * minute;
export const horizon = -50 / 60;
const rad = Math.PI / 180;
const sin = (d: number) => Math.sin(d * rad),
  cos = (d: number) => Math.cos(d * rad);
const mod = (value: number, n: number) => ((value % n) + n) % n;
export const istDate = (ms: number) => new Date(ms + IST).toISOString().slice(0, 10);
export const instant = (date: string, time = "00:00") => Date.parse(date + "T" + time + ":00+05:30");
export function sun(ms: number, [lng, lat]: [number, number]) {
  const t = (ms / day - 10957.5) / 36525;
  const mean = mod(280.46646 + t * (36000.76983 + 0.0003032 * t), 360);
  const anomaly = 357.52911 + t * (35999.05029 - 0.0001537 * t);
  const ecc = 0.016708634 - t * (0.000042037 + 0.0000001267 * t);
  const center =
    sin(anomaly) * (1.914602 - t * (0.004817 + 0.000014 * t)) +
    sin(2 * anomaly) * (0.019993 - 0.000101 * t) +
    sin(3 * anomaly) * 0.000289;
  const node = 125.04 - 1934.136 * t;
  const apparent = mean + center - 0.00569 - 0.00478 * sin(node);
  const tilt =
    23 + (26 + (21.448 - t * (46.815 + t * (0.00059 - 0.001813 * t))) / 60) / 60 + 0.00256 * cos(node);
  const dec = Math.asin(sin(tilt) * sin(apparent)) / rad;
  const y = Math.tan((tilt * rad) / 2) ** 2;
  const correction =
    (4 / rad) *
    (y * sin(2 * mean) -
      2 * ecc * sin(anomaly) +
      4 * ecc * y * sin(anomaly) * cos(2 * mean) -
      0.5 * y * y * sin(4 * mean) -
      1.25 * ecc * ecc * sin(2 * anomaly));
  const hour = mod((ms % day) / minute + correction + 4 * lng, 1440) / 4 - 180;
  const altitude =
    Math.asin(Math.min(1, Math.max(-1, sin(lat) * sin(dec) + cos(lat) * cos(dec) * cos(hour)))) / rad;
  const azimuth = mod(
    Math.atan2(sin(hour), cos(hour) * sin(lat) - Math.tan(dec * rad) * cos(lat)) / rad + 180,
    360,
  );
  const morning = hour < 0;
  const phase =
    altitude >= 10
      ? "Daylight"
      : altitude >= horizon
        ? morning
          ? "Morning sun"
          : "Evening sun"
        : altitude >= -6
          ? morning
            ? "Dawn"
            : "Dusk"
          : altitude >= -18
            ? "Twilight"
            : "Night";
  return { altitude, azimuth, morning, phase };
}
// Find crossings along the actual journey, including stops and date changes.
export function solarEvents(start: number, length: number, position: (t: number) => [number, number]) {
  const height = (t: number) => sun(start + t, position(t)).altitude - horizon;
  const events = [];
  let prev = 0,
    up = height(0) >= 0;
  while (prev < length) {
    const next = Math.min(prev + 10 * minute, length);
    if (height(next) >= 0 !== up) {
      let a = prev,
        b = next;
      while (b - a > 50) {
        const mid = (a + b) / 2;
        if (height(mid) >= 0 === up) a = mid;
        else b = mid;
      }
      events.push({ label: up ? "Sunset" : "Sunrise", at: b });
      up = !up;
    }
    prev = next;
  }
  return events;
}
