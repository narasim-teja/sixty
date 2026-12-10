/** Times: integer unix seconds on the wire, shown in the visitor's own time zone. */

const zone = () => Intl.DateTimeFormat().resolvedOptions().timeZone;

/** "9:29:14 pm" */
export function clock(unix: number, seconds = true): string {
  return new Date(unix * 1000).toLocaleTimeString(undefined, {
    hour: "numeric", minute: "2-digit", ...(seconds ? { second: "2-digit" } : {}),
  });
}

/** "Saturday, December 5", with the year once it is not this one. */
export function longDay(unix: number): string {
  const at = new Date(unix * 1000);
  return at.toLocaleDateString(undefined, {
    weekday: "long", month: "long", day: "numeric", ...(at.getFullYear() === new Date().getFullYear() ? {} : { year: "numeric" }),
  });
}

/** "Sat, Dec 5" */
export function day(unix: number): string {
  return new Date(unix * 1000).toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" });
}

/** "Dec 5" */
export function monthDay(unix: number): string {
  return new Date(unix * 1000).toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

/** "Sat, Dec 5, 9:29:14 pm EST" */
export function moment(unix: number): string {
  return new Date(unix * 1000).toLocaleString(undefined, {
    weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit", second: "2-digit",
    timeZoneName: "short",
  });
}

/** The visitor's zone, e.g. "EST" (falls back to the IANA name). */
export function zoneName(at = Date.now() / 1000): string {
  const part = new Intl.DateTimeFormat(undefined, { timeZoneName: "short" })
    .formatToParts(new Date(at * 1000))
    .find((p) => p.type === "timeZoneName");
  return part?.value ?? zone();
}

/** A duration in words: 45 -> "45 seconds", 134 -> "2 min 14 s", 3600 -> "1 h". */
export function duration(s: number): string {
  const total = Math.max(0, Math.round(s));
  if (total < 60) return `${total} second${total === 1 ? "" : "s"}`;
  const d = Math.floor(total / 86400), h = Math.floor(total / 3600), m = Math.floor((total % 3600) / 60), sec = total % 60;
  if (d >= 2) return `${d} days`;
  if (h) return m ? `${h} h ${m} min` : `${h} h`;
  return sec ? `${m} min ${sec} s` : `${m} min`;
}

/** A countdown, "mm:ss" (or "h:mm:ss"); never negative. */
export function countdown(s: number): string {
  const total = Math.max(0, Math.floor(s));
  const h = Math.floor(total / 3600), m = Math.floor((total % 3600) / 60), sec = total % 60;
  const mm = String(m).padStart(h ? 2 : 1, "0"), ss = String(sec).padStart(2, "0");
  return h ? `${h}:${mm}:${ss}` : `${mm}:${ss}`;
}

/** "2 minutes ago", "in 5 minutes", from `now`. */
export function relative(unix: number, now: number): string {
  const d = unix - now;
  const abs = Math.abs(d);
  const rtf = new Intl.RelativeTimeFormat(undefined, { numeric: "auto" });
  if (abs < 60) return rtf.format(Math.round(d), "second");
  if (abs < 3600) return rtf.format(Math.round(d / 60), "minute");
  if (abs < 86400) return rtf.format(Math.round(d / 3600), "hour");
  return rtf.format(Math.round(d / 86400), "day");
}
