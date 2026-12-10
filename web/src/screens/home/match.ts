/**
 * How the first viewport shows a clip being dated: its hum slides along the grid's log until the shape
 * fits, then locks.
 */
import type { TracePoint } from "../../ui/trace.ts";

export interface Piece {
  /** Trace index where the piece's first reading belongs. */
  start: number;
  /** Trace index where it begins its slide (left of start, possibly off the sheet). */
  from: number;
  /** The piece's readings, mHz from 60 Hz; null where it has none. */
  values: (number | null)[];
  /** RMS distance, mHz, at the best-fitting other place. */
  runnerUpMhz: number;
  /** RMS distance, mHz, where it locks. */
  fitMhz: number;
}

/** The trace's reading at a fractional index, linear between neighbours; null across a gap or off the end. */
export function readingAt(points: TracePoint[], at: number): number | null {
  const i = Math.floor(at);
  const a = points[i]?.mhz ?? null;
  const f = at - i;
  if (f === 0 || a === null) return f === 0 ? a : null;
  const b = points[i + 1]?.mhz ?? null;
  return b === null ? null : a + (b - a) * f;
}

/** RMS distance between the piece and the trace where they overlap, with its first reading at `at`. */
export function misfit(points: TracePoint[], values: (number | null)[], at: number): number | null {
  let sum = 0, n = 0, have = 0;
  values.forEach((v, i) => {
    if (v === null) return;
    have += 1;
    const r = readingAt(points, at + i);
    if (r !== null) {
      sum += (v - r) ** 2;
      n += 1;
    }
  });
  return n >= Math.max(3, have / 4) ? Math.sqrt(sum / n) : null;
}

/**
 * The script, in ms. The sheet deploys once; then the piece loops: it appears, slides, locks, holds,
 * and fades, for as long as the sheet is on screen.
 */
export const SCRIPT = { deploy: 1700, appear: 400, travel: 3200, lock: 700, hold: 4200, fade: 600 } as const;
const CYCLE = SCRIPT.appear + SCRIPT.travel + SCRIPT.lock + SCRIPT.hold + SCRIPT.fade;
/** A moment in the script where the piece sits locked: the still frame for reduced motion. */
export const LOCKED_AT = SCRIPT.deploy + SCRIPT.appear + SCRIPT.travel + SCRIPT.lock + SCRIPT.hold / 2;

export interface Motion {
  /** 0 to 1: how far the sheet has deployed from its packet. */
  deployed: number;
  /** Where the piece's first reading sits, as a fractional trace index. */
  at: number;
  /** 0 to 1: how visible the piece is. */
  shown: number;
  /** 0 to 1: how far it has locked into place. */
  locked: number;
}

const easeInOut = (p: number) => (p < 0.5 ? 4 * p ** 3 : 1 - (-2 * p + 2) ** 3 / 2);
const easeOutExpo = (p: number) => (p >= 1 ? 1 : 1 - 2 ** (-10 * p));
const clamp01 = (v: number) => Math.min(1, Math.max(0, v));

/** Where everything is at `t` ms into the script. */
export function motionOf(piece: Piece | null, t: number): Motion {
  const deployed = easeInOut(clamp01(t / SCRIPT.deploy));
  if (!piece || t < SCRIPT.deploy) return { deployed, at: piece?.from ?? 0, shown: 0, locked: 0 };
  const c = (t - SCRIPT.deploy) % CYCLE;
  const travel = easeInOut(clamp01((c - SCRIPT.appear) / SCRIPT.travel));
  const fadeFrom = CYCLE - SCRIPT.fade;
  return {
    deployed,
    at: piece.from + (piece.start - piece.from) * travel,
    shown: c < fadeFrom ? easeOutExpo(clamp01(c / SCRIPT.appear)) : 1 - clamp01((c - fadeFrom) / SCRIPT.fade),
    locked: easeOutExpo(clamp01((c - SCRIPT.appear - SCRIPT.travel) / SCRIPT.lock)),
  };
}
