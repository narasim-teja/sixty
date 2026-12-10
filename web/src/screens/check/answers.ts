/** Every answer in plain words. The reasons are the API's: api/verdict.py and api/check.py. */
import type { Answer } from "../../api.ts";
import { clock, day, zoneName } from "../../format/time.ts";

/** "at 9:29:14 pm EST on Sat, Dec 5, give or take a second" or "between 9:29:10 and 9:29:30 pm ..." */
export function startPhrase(start: number, plusMinus: number): string {
  const when = `${zoneName(start)} on ${day(start)}`;
  if (plusMinus <= 1) return `at ${clock(start)} ${when}${plusMinus === 1 ? ", give or take a second" : ""}`;
  return `between ${clock(start - plusMinus)} and ${clock(start + plusMinus)} ${when}`;
}

/** Why a recording with usable hum could not be placed. */
const NOT_FOUND: Record<string, string> = {
  no_reference: "the grid log has nothing for the time it could have been made",
  level_out_of_tolerance: "its hum is further from the grid's, at every time searched, than a phone's clock error explains",
  too_few_readings: "it has too few clean seconds of hum",
  too_little_valid: "too much of its hum was drowned out",
  too_few_locations: "the grid log is still too short to rule out a coincidence",
  ambiguous: "its hum fits more than one time equally well",
  not_distinct: "the best fit could still be a coincidence",
  poor_fit: "nothing in the time searched fits closely enough",
  log_behind: "the grid log hasn't reached the time it was made",
};

/** Why a recording could not be checked at all, and what to do about it. */
const REJECTED: Record<string, { title: string; body: string }> = {
  no_hum: { title: "No grid hum in this recording", body: "That's common outdoors, or far from anything plugged in. Try recording right next to a running fridge or fan." },
  too_little_hum: { title: "Too little hum to check", body: "There's some hum, but not enough clean seconds of it. A longer recording, closer to something plugged in, usually works." },
  too_short: { title: "This recording is too short", body: "Sixty needs about two minutes, and three or more works best." },
  too_long: { title: "This recording is too long", body: "The limit is 10 minutes. Trim it to the part you want checked." },
  undecodable: { title: "Sixty couldn't read this file", body: "It may be damaged, or not audio or video. Try exporting it again as M4A, MP3, WAV or MP4." },
  no_audio: { title: "This file has no sound", body: "Sixty works from the audio, and this file has none." },
  outside_log: { title: "The grid log doesn't go back that far", body: "Sixty can only date recordings made since its log began." },
};

export const rejected = (a: Answer) => REJECTED[a.reason] ?? { title: "This recording couldn't be checked", body: "Try another one." };

export function sentence(a: Answer): string {
  if (a.verdict === "found" && a.start_unix !== null) return `This recording was made ${startPhrase(a.start_unix, a.uncertainty_s ?? 0)}.`;
  return `Sixty can't tell when this was made: ${NOT_FOUND[a.reason] ?? "its hum doesn't single out one time clearly enough"}.`;
}

/** A chance as odds a person reads: "1 in 2,000,000". */
export function odds(p: number): string {
  if (p <= 1e-12) return "less than 1 in a trillion";
  return `about 1 in ${Number((1 / p).toPrecision(2)).toLocaleString("en-US")}`;
}
