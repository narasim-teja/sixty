/** The grid trace's shared geometry: readings in mHz from 60 Hz, broken where a reading is missing. */

export interface TracePoint {
  t: number;
  /** mHz from 60 Hz, or null for no reading. */
  mhz: number | null;
}

/** Runs of consecutive readings; a null ends a run. Nothing is interpolated across a gap. */
export function runs(points: TracePoint[]): TracePoint[][] {
  const out: TracePoint[][] = [];
  let cur: TracePoint[] = [];
  for (const p of points) {
    if (p.mhz === null) {
      if (cur.length) out.push(cur);
      cur = [];
    } else cur.push(p);
  }
  if (cur.length) out.push(cur);
  return out;
}

/** A round half-height for the axis that leaves the largest swing some headroom. */
export function niceSpan(maxAbs: number): number {
  for (const s of [10, 20, 30, 50, 80, 100, 150, 200, 300, 500]) if (maxAbs <= s * 0.9) return s;
  return Math.ceil(maxAbs / 100) * 100;
}

/** The span that fits every reading, never less than ±5 mHz so a calm grid isn't magnified into noise. */
export function spanOf(points: TracePoint[]): number {
  let max = 5;
  for (const p of points) if (p.mhz !== null) max = Math.max(max, Math.abs(p.mhz));
  return niceSpan(max);
}
