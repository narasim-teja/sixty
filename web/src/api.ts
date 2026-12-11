/** The Sixty API (api/app.py): its answers, and one function per call. */

const BASE = import.meta.env.VITE_API as string;

export interface Window { from_unix: number; to_unix: number }

/** What a check found. Mirrors `public` in api/app.py. */
export interface Answer {
  verdict: "found" | "not_found" | "rejected";
  reason: string;
  detail: string | null;
  start_unix: number | null;
  uncertainty_s: number | null;
  chance_of_coincidence: number | null;
  searched: Window | null;
  /** When found: the clip's own hum, mHz from 60 Hz, one a second. The log's readings are never sent. */
  trace: { start_unix: number; clip_mhz: (number | null)[] } | null;
  hum: { usable: boolean; harmonic: number; snr_db: number; usable_seconds: number; clip_seconds: number } | null;
}

export interface Clip {
  id: string;
  status: "queued" | "checking" | "waiting" | "done" | "failed";
  created_unix: number;
  sha256: string;
  answer: Answer | null;
}

export interface Log {
  start_unix: number | null;
  end_unix: number | null;
  /** The log is behind: new recordings can't be placed yet. */
  stale: boolean;
  clip: { min_seconds: number; max_seconds: number; max_bytes: number };
  max_search_seconds: number;
}

/** The API answered with an error. */
export class ApiError extends Error {
  constructor(readonly status: number, message: string, readonly retryAfterS: number | null) { super(message); }
}
/** No answer at all. */
export class NetworkError extends Error {}
export class Cancelled extends Error {}

function failure(status: number, text: string, retryAfter: string | null): ApiError {
  let detail = `HTTP ${status}`;
  try {
    const d = (JSON.parse(text) as { detail?: unknown }).detail;
    if (typeof d === "string") detail = d;
  } catch { /* not JSON, such as a proxy's error page: the status says it */ }
  const s = Number(retryAfter);
  return new ApiError(status, detail, retryAfter && Number.isFinite(s) ? s : null);
}

async function get<T>(path: string): Promise<T> {
  let res: Response;
  try {
    res = await fetch(BASE + path);
  } catch (cause) {
    throw new NetworkError("could not reach the server", { cause });
  }
  if (!res.ok) throw failure(res.status, await res.text(), res.headers.get("retry-after"));
  return await res.json() as T;
}

export const getLog = () => get<Log>("/log");
export const getClip = (id: string) => get<Clip>(`/clips/${id}`);

/**
 * Upload a recording: its bytes and nothing else. Not its name, and not its date, because only the hum may say
 * when it was made. XMLHttpRequest, because fetch does not report upload progress.
 */
export function uploadClip(file: File, onProgress: (fraction: number) => void, signal: AbortSignal): Promise<Clip> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${BASE}/clips`);
    xhr.setRequestHeader("content-type", "application/octet-stream");
    xhr.upload.onprogress = (e) => onProgress(e.total ? e.loaded / e.total : 0);
    xhr.onerror = () => reject(new NetworkError("the upload did not get through"));
    xhr.onabort = () => reject(new Cancelled("upload cancelled"));
    xhr.onload = () => {
      if (xhr.status === 202) resolve(JSON.parse(xhr.responseText) as Clip);
      else reject(failure(xhr.status, xhr.responseText, xhr.getResponseHeader("retry-after")));
    };
    signal.addEventListener("abort", () => xhr.abort(), { once: true });
    xhr.send(file);
  });
}
