import { expect, test } from "bun:test";
import { giveOrTake, notFound, odds, rejected } from "./screens/check/answers.ts";
import { duration } from "./format/time.ts";
import { loudness } from "./screens/check/media.ts";
import { poseOf, Spring } from "./screens/check/trunk/motion.ts";
import { ringAt } from "./screens/check/trunk/shape.ts";
import { reliefOf, spanOf, valueAt, type Track } from "./screens/check/trunk/track.ts";
import { savedBeforeLog, windowFor } from "./screens/check/window.ts";
import { restAt } from "./screens/home/slab/contact.ts";
import type { Answer, Log } from "./api.ts";

process.env.TZ = "America/New_York";
const AT = 1796520338;
const answer = (a: Partial<Answer>): Answer => ({
  verdict: "found", reason: "found", detail: null, start_unix: AT, uncertainty_s: 1, chance_of_coincidence: 1e-6,
  searched: null, trace: null, hum: null, ...a,
});

test("an answer says what it knows, and how well", () => {
  expect([0, 1, 30].map(giveOrTake)).toEqual([undefined, "give or take a second", "give or take 30 seconds"]);
  expect(notFound(answer({ verdict: "not_found", reason: "ambiguous" })).body).toStartWith("It fits more than one time equally well.");
  expect(notFound(answer({ verdict: "not_found", reason: "new_reason" })).body).toContain("doesn't point to one time");
  expect(rejected(answer({ verdict: "rejected", reason: "new_reason" })).title).toContain("couldn't check");
});

test("odds and durations read well", () => {
  expect([8.6e-6, 2.5e-9, 4e-10, 0].map(odds)).toEqual(["1 in 120,000", "1 in 400 million", "1 in 2.5 billion", "less than 1 in a trillion"]);
  expect([duration(45), duration(110), duration(180), duration(5.2 * 86400)]).toEqual(["45 seconds", "1 min 50 s", "3 min", "5 days"]);
});

test("an older file is searched for in the days before it was saved", () => {
  const DAY = 86400, now = AT + 30 * DAY;
  const log = { start_unix: AT, max_search_seconds: 4 * DAY } as Log;
  const saved = (unix: number) => ({ lastModified: unix * 1000 });
  expect(windowFor(saved(now - DAY), log, now)).toBeNull();
  expect(windowFor(saved(now - 10 * DAY), log, now)).toEqual({ from_unix: now - 14 * DAY, to_unix: now - 10 * DAY });
  // A date from before the log is said, not searched: it may only be wrong.
  expect(savedBeforeLog(saved(AT - DAY), log)).toBe(true);
  expect(windowFor(saved(AT - DAY), log, now)).toBeNull();
  expect(windowFor(saved(now - 10 * DAY), null, now)).toBeNull();
});

test("the rings are the readings, on a scale the recording shares", () => {
  const grid: Track = { kind: "grid", values: [-30, null, 10, 0], startUnix: AT, seconds: 3 };
  const span = spanOf(grid.values);
  expect(span).toEqual({ mid: -10, half: 20 });
  expect([...reliefOf(grid, span).levels]).toEqual([-1, -1, 1, 0.5]);
  expect([...reliefOf({ ...grid, kind: "hum", values: [-30, -10, 10, 10] }, span).levels]).toEqual([-1, 0, 1, 1]);
  expect(spanOf([1, 2]).half).toBe(5);
  expect(valueAt(grid, 1 / 3)).toEqual({ second: 1, value: null });
});

test("a point on the cut is turned back into its ring", () => {
  // The pith is off centre, so the middle of the pith is not the origin.
  expect(ringAt(0.3, -0.55).r).toBeCloseTo(0, 2);
  const out = [1, 2, 3, 4].map((x) => ringAt(x, 0.5).r);
  expect(out).toEqual([...out].sort((a, b) => a - b));
  expect(ringAt(0, 4).theta).toBeCloseTo(0, 1);
});

test("a found recording ends in the notch, in gold, with or without motion", () => {
  for (const still of [true, false]) expect(poseOf("seated", 10, still)).toMatchObject({ pull: 0, lift: 0, tip: 0, gold: 1 });
  expect(poseOf("seated", 0, false).gold).toBe(0);
  const spring = new Spring(0);
  let high = 0;
  for (let i = 0; i < 300; i++) { spring.step(1, 1 / 60); high = Math.max(high, spring.value); }
  expect(spring.value).toBeCloseTo(1, 3);
  expect(high).toBeLessThan(1.0001);
});

test("loudness follows the sound, quiet to loud", () => {
  const samples = Float32Array.from({ length: 60 * 800 }, (_, i) => Math.sin(i) * (i / (60 * 800)));
  const levels = loudness(samples, 60);
  expect(levels.length).toBe(60);
  expect(levels[2]!).toBeLessThan(levels[20]!);
  expect(Math.max(...levels)).toBeLessThanOrEqual(0.9);
});

test("the recording lies flush only where it belongs", () => {
  const grid = Array.from({ length: 60 }, (_, i) => Math.sin(i / 4) + Math.sin(i / 9));
  const recording = grid.slice(21, 51);
  expect(restAt(grid, recording, 21)).toBeCloseTo(0);
  const elsewhere = Array.from({ length: 31 }, (_, i) => i).filter((i) => i !== 21).map((i) => restAt(grid, recording, i));
  expect(Math.min(...elsewhere)).toBeGreaterThan(0.05);
  expect(restAt(grid, recording, 21.5)).toBeGreaterThan(0);
});
