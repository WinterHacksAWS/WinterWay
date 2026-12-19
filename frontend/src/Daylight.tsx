import { useEffect, useMemo, useState } from "react";
import { day, time } from "./format.ts";
import { minute } from "./sunlight.ts";
import { palette } from "./lighting.ts";
import type { Drive } from "./drive.ts";

export function Daylight({
  plan,
  offset,
  seek,
}: {
  plan: Drive;
  offset: number;
  seek: (n: number) => void;
}) {
  const [playing, play] = useState(false);
  const [reduce, reduced] = useState(
    () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false,
  );
  useEffect(() => {
    const m = window.matchMedia?.("(prefers-reduced-motion: reduce)");
    const change = () => {
      reduced(!!m?.matches);
      play(false);
    };
    const pause = () => {
      if (document.hidden) play(false);
    };
    m?.addEventListener("change", change);
    document.addEventListener("visibilitychange", pause);
    return () => {
      m?.removeEventListener("change", change);
      document.removeEventListener("visibilitychange", pause);
    };
  }, []);
  useEffect(() => {
    if (!playing || reduce) return;
    const from = performance.now();
    let last = 0,
      frame = 0;
    const tick = (now: number) => {
      if (now - last > 65) {
        last = now;
        const next = Math.min(plan.length, offset + ((now - from) * plan.length) / 32000);
        seek(next);
        if (next >= plan.length) {
          play(false);
          return;
        }
      }
      frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
    // Anchor to the offset at Play. Seeking cancels playback.
  }, [playing, reduce, plan]);
  const bands = useMemo(
    () =>
      Array.from({ length: 88 }, (_, i) => (
        <rect
          x={i * 6}
          width={4.8}
          height={10}
          key={i}
          fill={palette(plan.frame(((i + 0.5) * plan.length) / 88).solar).band}
        />
      )),
    [plan],
  );
  const show = (ms: number) => new Date(plan.start + ms).toISOString();
  const { stage, solar } = plan.frame(offset);
  const stamp = time(show(offset)),
    date = day(show(offset));
  function jump(n: number) {
    play(false);
    seek(Math.max(0, Math.min(n, plan.length)));
  }
  return (
    <section className="sunDock" aria-label="Light along your drive">
      {!reduce && (
          <button
            className="primary play"
            aria-label={playing ? "Pause the drive" : "Play the drive"}
            onClick={() => {
              if (offset >= plan.length) seek(0);
              play(!playing);
            }}
          >
            <svg aria-hidden="true" viewBox="0 0 20 20">
              <path fill="currentColor" d={playing ? "M5 4h3v12H5ZM12 4h3v12h-3Z" : "M5 3l11 7-11 7Z"} />
            </svg>
          </button>
        )}
      <div className="stamp">
        <strong>{stamp}</strong>
        <span>{solar.phase}</span>
      </div>
      <div className="seek">
        <div className="seekTop">
          <span>
            {stage} · {date}
          </span>
          <span className="events">
            {plan.events.map((e) => (
              <button key={e.at} type="button" className="text" onClick={() => jump(e.at)}>
                {e.label} {time(show(e.at))}
              </button>
            ))}
          </span>
        </div>
        <div className="sunTrack">
          <svg viewBox="0 0 527 10" preserveAspectRatio="none" aria-hidden="true">
            {bands}
          </svg>
          {plan.events.map((e) => (
            <i key={e.at} style={{ left: (e.at / plan.length) * 100 + "%" }} />
          ))}
          <input
            type="range"
            min={0}
            step="any"
            max={plan.length}
            value={offset}
            aria-label="Light along your drive"
            aria-valuetext={[date, stamp, stage, solar.phase].join(", ")}
            onPointerDown={() => play(false)}
            onChange={(e) => jump(e.target.valueAsNumber)}
            onKeyDown={(e) => {
              const by = minute * (e.shiftKey ? 10 : 1);
              const keys: Record<string, number> = {
                Home: 0,
                End: plan.length,
                ArrowLeft: offset - by,
                ArrowRight: offset + by,
                ArrowUp: offset + by,
                ArrowDown: offset - by,
                PageUp: offset + 60 * minute,
                PageDown: offset - 60 * minute,
              };
              const value = keys[e.key];
              if (value !== undefined) {
                e.preventDefault();
                jump(value);
              }
            }}
          />
        </div>
      </div>
      <details className="aboutLight">
        <summary aria-label="About the light along your drive">i</summary>
        <p>Light along your drive. Illustration only. Hills and weather can change the light you see.</p>
      </details>
    </section>
  );
}
