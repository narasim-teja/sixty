/**
 * The home page's example (public/demo.json): a real phone recording's hum, second by second, and the
 * four minutes of grid log it was found in. Those minutes were made public with its receipt in the
 * hackathon version, so showing them gives away nothing new.
 */
export interface Demo {
  start_unix: number;
  /** Clip time of the first reading; readings follow one a second. */
  first_reading_s: number;
  clip_mhz: (number | null)[];
  /** How far the clip's hum is from the log's where it fits, and at the next best place. */
  fit_mhz: number;
  runner_up_mhz: number;
  log_start_unix: number;
  log_mhz: (number | null)[];
}

export async function loadDemo(): Promise<Demo> {
  const res = await fetch("/demo.json");
  if (!res.ok) throw new Error(`the example is missing (${res.status})`);
  return await res.json() as Demo;
}
