import { expect, test } from "bun:test";
import { odds, sentence, startPhrase } from "./screens/clip/answers.ts";
import { duration, toLocalInput } from "./format/time.ts";
import type { Answer } from "./api.ts";

process.env.TZ = "America/New_York";
const AT = 1796520338;
const answer = (a: Partial<Answer>): Answer => ({
  verdict: "found", reason: "found", detail: null, start_unix: AT, uncertainty_s: 1, chance_of_coincidence: 1e-6,
  searched: null, trace: null, hum: null, ...a,
});

test("an answer is one plain sentence", () => {
  expect(sentence(answer({}))).toMatch(/^This recording was made at 8:25:38\sPM EST on Sat, Dec 5, give or take a second\.$/);
  expect(startPhrase(AT, 30)).toMatch(/^between 8:25:08\sPM and 8:26:08\sPM EST on Sat, Dec 5$/);
  expect(sentence(answer({ verdict: "not_found", reason: "ambiguous", start_unix: null }))).toBe("Sixty can't tell when this was made: its hum fits more than one time equally well.");
  expect(sentence(answer({ verdict: "not_found", reason: "new_reason", start_unix: null }))).toContain("can't tell");
});

test("odds and durations read well", () => {
  expect(odds(8.6e-6)).toBe("about 1 in 120,000");
  expect(odds(0)).toBe("less than 1 in a trillion");
  expect([duration(45), duration(110), duration(180), duration(5.2 * 86400)]).toEqual(["45 seconds", "1 min 50 s", "3 min", "5 days"]);
});

test("a date goes into the form's field in the visitor's zone, and back", () => {
  const field = toLocalInput(AT);
  expect(field).toBe("2026-12-05T20:25");
  expect(new Date(field).getTime() / 1000).toBe(AT - 38);
});
