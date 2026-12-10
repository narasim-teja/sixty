/** What the stage shows for each state of a check: the step, and what the trunk and the wedge carry. */
import type { Clip } from "../../api.ts";
import type { Demo } from "./demo.ts";
import type { Step } from "./trunk/motion.ts";
import type { Track } from "./trunk/track.ts";

export function stepOf(clip: Clip): Step {
  if (clip.answer?.verdict === "found") return "seated";
  return clip.status === "done" || clip.status === "failed" ? "lost" : "searching";
}

/** The example's stretch of the log: what the trunk shows until a recording is found in the rest of it. */
export const demoTrack = (d: Demo): Track => ({ kind: "grid", values: d.log_mhz, startUnix: d.log_start_unix, seconds: d.log_mhz.length - 1 });

/** The seconds of the log a recording was found in, and its own hum over them. Null while it isn't found. */
export function matchOf(clip: Clip): { grid: Track; hum: Track } | null {
  const trace = clip.answer?.trace;
  if (!trace) return null;
  const track = (kind: "grid" | "hum", values: (number | null)[]): Track => ({ kind, values, startUnix: trace.start_unix, seconds: values.length - 1 });
  return { grid: track("grid", trace.grid_mhz), hum: track("hum", trace.clip_mhz) };
}

/** A recording whose sound isn't known here: a wedge with no relief. */
export const blank: Track = { kind: "sound", values: [0, 0], startUnix: null, seconds: 0 };
