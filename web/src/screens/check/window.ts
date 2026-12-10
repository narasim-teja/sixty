/**
 * When to look for an older recording, without asking. The API searches the four days before the upload
 * by itself. A file last saved before that can't have been recorded since, so the search moves back with
 * it: the same four days, counted from when it was saved.
 */
import type { Log, Window } from "../../api.ts";

type Saved = Pick<File, "lastModified">;

export function savedBeforeLog(file: Saved, log: Log | null): boolean {
  return log?.start_unix != null && file.lastModified / 1000 < log.start_unix;
}

/** Null leaves the search to the API: the file is recent, or its date can't be right for this log. */
export function windowFor(file: Saved, log: Log | null, now = Date.now() / 1000): Window | null {
  if (!log || savedBeforeLog(file, log)) return null;
  const saved = file.lastModified / 1000, reach = log.max_search_seconds;
  if (saved >= now - reach) return null;
  return { from_unix: Math.max(0, Math.floor(saved - reach)), to_unix: Math.ceil(saved) };
}
