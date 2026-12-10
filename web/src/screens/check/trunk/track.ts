/**
 * What the trunk and the wedge carry: second-by-second readings of the grid, a recording's hum, or (until
 * it has been checked) how loud the recording is. Each becomes a relief: levels from about -1 to 1.
 */
export interface Track {
  kind: "grid" | "hum" | "sound";
  /** mHz from 60 Hz, one a second, null where there is none; for sound, loudness from -1 to 1, evenly spread. */
  values: ArrayLike<number | null>;
  /** When the first value was, or null if that isn't known. */
  startUnix: number | null;
  seconds: number;
}

export interface Relief { levels: Float32Array; seconds: number }

/** The middle and half-range of some readings: the trunk and the wedge share one, or they could not meet. */
export interface Span { mid: number; half: number }

export function spanOf(values: ArrayLike<number | null>): Span {
  let low = Infinity, high = -Infinity;
  for (let i = 0; i < values.length; i++) {
    const v = values[i];
    if (v == null) continue;
    low = Math.min(low, v);
    high = Math.max(high, v);
  }
  if (low > high) return { mid: 0, half: 1 };
  // Never magnify a calm grid into mountains: ten millihertz is the least a full relief spans.
  return { mid: (low + high) / 2, half: Math.max(5, (high - low) / 2) };
}

/** A missing reading keeps the one before it: the relief has no way to show a hole. */
export function reliefOf(track: Track, span: Span): Relief {
  const levels = new Float32Array(track.values.length);
  let last = 0;
  for (let i = 0; i < levels.length; i++) {
    const v = track.values[i];
    if (v != null) last = track.kind === "sound" ? v : (v - span.mid) / span.half;
    levels[i] = Math.min(1.3, Math.max(-1.3, last));
  }
  return { levels, seconds: track.seconds };
}

/** Each ring line is this many seconds: the finest step that leaves at most about fifty lines. */
export function secondsPerRing(seconds: number): number {
  return [5, 10, 15, 30].find((s) => seconds / s <= 50) ?? 60;
}

/** The value at a share of the track, and the second it belongs to. */
export function valueAt(track: Track, along: number): { second: number; value: number | null } {
  const i = Math.round(along * (track.values.length - 1));
  return { second: Math.round(along * track.seconds), value: track.values[i] ?? null };
}

/** The relief at a share of its length, on a Catmull-Rom curve, so the light runs smoothly over it. */
export function sample(levels: ArrayLike<number>, at: number): number {
  const n = levels.length;
  if (n === 0) return 0;
  const x = at * (n - 1), i = Math.floor(x), f = x - i;
  const p = (k: number) => levels[Math.min(n - 1, Math.max(0, k))]!;
  const a = p(i - 1), b = p(i), c = p(i + 1), d = p(i + 2);
  return b + 0.5 * f * (c - a + f * (2 * a - 5 * b + 4 * c - d + f * (3 * (b - c) + d - a)));
}
