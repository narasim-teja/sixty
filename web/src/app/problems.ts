/** What went wrong, in words a visitor can act on. The server's own message is kept as the detail. */
import { ApiError, Cancelled, NetworkError } from "../api.ts";
import type { Tone } from "../ui/Note.tsx";

export interface Problem {
  tone: Tone;
  title: string;
  body: string;
  /** Wait this long before trying again. */
  retryAfterS: number | null;
  detail: string | null;
}

const BY_STATUS: Record<number, { tone: Tone; title: string; body: string }> = {
  404: { tone: "neutral", title: "There's no check at this address", body: "Check that the link is complete." },
  408: { tone: "warn", title: "The upload took too long", body: "Try a faster connection, or trim the recording." },
  413: { tone: "warn", title: "That file is too large", body: "Trim the recording, or export only its audio." },
  429: { tone: "warn", title: "That's a lot of checks", body: "There's a limit on how many one connection can make. Try again in a while." },
  503: { tone: "warn", title: "Sixty is busy", body: "It can't take another recording right now. Try again in a minute." },
};

export function describe(error: unknown): Problem {
  if (error instanceof ApiError) {
    const copy = BY_STATUS[error.status]
      ?? (error.status < 500
        ? { tone: "warn" as const, title: "That didn't work", body: "Check the file and the date, then try again." }
        : { tone: "error" as const, title: "Something broke on our side", body: "It isn't your recording. Try again in a minute." });
    return { ...copy, retryAfterS: error.retryAfterS, detail: error.message };
  }
  if (error instanceof NetworkError) {
    return { tone: "warn", title: "Can't reach Sixty", body: "Check your connection, then try again.", retryAfterS: null, detail: null };
  }
  if (error instanceof Cancelled) {
    return { tone: "neutral", title: "Upload cancelled", body: "Nothing was kept.", retryAfterS: null, detail: null };
  }
  return { tone: "error", title: "Something went wrong in this page", body: "Reload it and try again.", retryAfterS: null, detail: String(error) };
}
