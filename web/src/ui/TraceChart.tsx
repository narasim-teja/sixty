/**
 * The grid's frequency as a blue line around 60 Hz, with a recording's own hum over it in ink. A
 * missing reading breaks the line; nothing is interpolated. Sized to its container (ResizeObserver),
 * so text is never stretched. Screen readers get the summary sentence.
 */
import { clock } from "../format/time.ts";
import { hz, offsetWords } from "../format/grid.ts";
import { runs, spanOf, type TracePoint } from "./trace.ts";
import { useWidth } from "./useWidth.ts";

export function TraceChart({ points, clip, height: fixedHeight, label }: {
  points: TracePoint[];
  /** The recording's hum, over the same seconds. */
  clip: TracePoint[];
  /** Default: shorter on narrow screens, so what follows the chart stays in view. */
  height?: number;
  /** What the chart shows, for screen readers and the caption, e.g. "Grid frequency, 30 minutes". */
  label: string;
}) {
  const [box, width] = useWidth<HTMLDivElement>();

  const height = fixedHeight ?? (width < 480 ? 150 : 200);
  const valid = points.filter((p): p is { t: number; mhz: number } => p.mhz !== null);
  const last = valid.at(-1) ?? null;
  const span = spanOf([...points, ...clip]);
  const t0 = points[0]?.t ?? 0;
  const t1 = points.at(-1)?.t ?? t0 + 1;

  const pad = { top: 12, right: 14, bottom: 26, left: 64 };
  const w = Math.max(0, width - pad.left - pad.right);
  const h = height - pad.top - pad.bottom;
  const x = (t: number) => pad.left + ((t - t0) / Math.max(1, t1 - t0)) * w;
  const y = (m: number) => pad.top + h / 2 - (m / span) * (h / 2);

  const path = (line: TracePoint[]) => runs(line).map((run) =>
    run.length === 1
      ? `M${x(run[0]!.t) - 1.5},${y(run[0]!.mhz!)}h3`
      : run.map((p, i) => `${i ? "L" : "M"}${x(p.t).toFixed(1)},${y(p.mhz!).toFixed(1)}`).join(""),
  );
  const ticks = [span, span / 2, 0, -span / 2, -span];

  const summary = last
    ? `${label}. It ends at ${clock(last.t)} with the grid at ${hz(last.mhz)}, ${offsetWords(last.mhz)}.`
    : `${label}. No readings in this window.`;

  return (
    <figure class="relative m-0">
      <div ref={box} class="relative w-full" style={{ height: `${height}px` }}>
        {width > 0 && (
          <svg width={width} height={height} role="img" aria-label={summary} class="block overflow-visible">
            {ticks.map((m) => (
              <g key={m}>
                <line
                  x1={pad.left} x2={pad.left + w} y1={y(m)} y2={y(m)}
                  class={m === 0 ? "stroke-line-strong" : "stroke-line"}
                  stroke-dasharray={m === 0 ? "4 4" : undefined}
                  vector-effect="non-scaling-stroke"
                />
                <text x={pad.left - 8} y={y(m)} dy="0.32em" text-anchor="end" class="fill-muted text-[12px] num">
                  {m === 0 ? "60 Hz" : `${m > 0 ? "+" : "−"}${Math.abs(m)}${m === span ? " mHz" : ""}`}
                </text>
              </g>
            ))}
            {path(points).map((d) => <path key={d} d={d} fill="none" class="stroke-hum" stroke-width="5" stroke-opacity="0.4" stroke-linejoin="round" stroke-linecap="round" />)}
            {path(clip).map((d) => <path key={d} d={d} fill="none" class="stroke-ink" stroke-width="1.75" stroke-linejoin="round" stroke-linecap="round" />)}
            <text x={pad.left} y={height - 6} class="fill-muted text-[12px] num">{clock(t0)}</text>
            <text x={pad.left + w} y={height - 6} text-anchor="end" class="fill-muted text-[12px] num">{clock(t1)}</text>
          </svg>
        )}
      </div>
    </figure>
  );
}
