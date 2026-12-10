/** What the stage shows for each state of a check: the step, and what the trunk and the wedge carry. */
import type { Clip } from "../../api.ts";
import type { Demo } from "./demo.ts";
import type { Step } from "./trunk/motion.ts";
import type { Track } from "./trunk/track.ts";

export function stepOf(clip: Clip): Step {
  if (clip.answer?.verdict === "found") return "seated";
  return clip.status === "done" || clip.status === "failed" ? "lost" : "searching";
}

/** A recording's hum, and the grid's over the same seconds. */
export interface Match { grid: Track; hum: Track }

const track = (kind: "grid" | "hum", startUnix: number, values: (number | null)[]): Track => ({ kind, values, startUnix, seconds: values.length - 1 });

/** Where a recording was found. Null while it isn't. */
export function matchOf(clip: Clip): Match | null {
  const t = clip.answer?.trace;
  return t ? { grid: track("grid", t.start_unix, t.grid_mhz), hum: track("hum", t.start_unix, t.clip_mhz) } : null;
}

/** The real recording the site shows, and the stretch of the log around it. */
export interface Example extends Match {
  /** The four minutes it was found in: what the trunk is until something else is found. */
  log: Track;
  startUnix: number;
  fitMhz: number;
  runnerUpMhz: number;
}

export function exampleOf(d: Demo): Example {
  const first = d.start_unix + d.first_reading_s, at = first - d.log_start_unix;
  return {
    log: track("grid", d.log_start_unix, d.log_mhz),
    grid: track("grid", first, d.log_mhz.slice(at, at + d.clip_mhz.length)),
    hum: track("hum", first, d.clip_mhz),
    startUnix: d.start_unix, fitMhz: d.fit_mhz, runnerUpMhz: d.runner_up_mhz,
  };
}

/** A recording whose sound isn't known here: a wedge with no relief. */
export const blank: Track = { kind: "sound", values: [0, 0], startUnix: null, seconds: 0 };
