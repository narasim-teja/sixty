/** Every answer in plain words. The reasons are the API's: api/verdict.py and api/check.py. */
import type { Answer } from "../../api.ts";
import { duration } from "../../format/time.ts";

interface Words { title: string; body: string }

/** "give or take a second"; nothing when it is exact. */
export function giveOrTake(seconds: number): string | undefined {
  return seconds === 0 ? undefined : `give or take ${seconds === 1 ? "a second" : duration(seconds)}`;
}

const LONGER = "Three minutes or more, right next to something plugged in, works far more often.";

/** Why a recording with usable hum could not be placed. */
const NOT_FOUND: Record<string, string> = {
  no_reference: "The log has a gap where it might have been made.",
  level_out_of_tolerance: "Its hum is too far from the grid's at every time we tried. It may be from another grid, or from before the time we searched.",
  too_few_readings: `It doesn't have enough clean seconds of hum. ${LONGER}`,
  too_little_valid: `Other sounds cover too much of its hum. ${LONGER}`,
  too_few_locations: "The log is still too short to rule out a coincidence.",
  ambiguous: `It fits more than one time equally well. ${LONGER}`,
  not_distinct: `The best fit could still be a coincidence. ${LONGER}`,
  poor_fit: "It doesn't fit anywhere we looked. It may be from another grid, or from before the time we searched.",
  log_behind: "The log hasn't reached the time it was made.",
};

export const notFound = (a: Answer): Words => ({
  title: "We can't tell when",
  body: NOT_FOUND[a.reason] ?? `Its hum doesn't point to one time clearly enough. ${LONGER}`,
});

/** Why a recording could not be checked at all, and what to do about it. */
const REJECTED: Record<string, Words> = {
  no_hum: { title: "There's no hum in this one", body: "That's common outdoors, or away from anything plugged in. Try again right next to a running fridge or fan." },
  too_little_hum: { title: "There isn't enough hum", body: "We found some, but too few clean seconds. Record for longer, closer to something plugged in." },
  too_short: { title: "This recording is too short", body: "Sixty needs about two minutes. Three or more works best." },
  too_long: { title: "This recording is too long", body: "The limit is 10 minutes. Trim it to the part you want checked." },
  undecodable: { title: "We couldn't read this file", body: "It may be damaged, or not audio or video. Try exporting it again as M4A, MP3, WAV or MP4." },
  no_audio: { title: "This file has no sound", body: "Sixty works from the audio." },
  outside_log: { title: "The log doesn't go back that far", body: "Sixty can only date recordings made since it started logging." },
};

export const rejected = (a: Answer): Words => REJECTED[a.reason] ?? { title: "We couldn't check this recording", body: "Try another one." };

/** A chance as odds a person reads: "1 in 120,000", "1 in 400 million". */
export function odds(p: number): string {
  if (p <= 1e-12) return "less than 1 in a trillion";
  const n = Number((1 / p).toPrecision(2));
  if (n >= 1e9) return `1 in ${n / 1e9} billion`;
  return n >= 1e6 ? `1 in ${n / 1e6} million` : `1 in ${n.toLocaleString("en-US")}`;
}
