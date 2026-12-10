/**
 * Check a recording: drop the file, and say roughly when it was made only if it is older than the
 * search reaches by itself. What the API would refuse is said here first; the API stays the authority.
 */
import { useRef, useState } from "preact/hooks";
import { uploadClip, type Log, type Window } from "../../api.ts";
import { describe, type Problem } from "../../app/problems.ts";
import { navigate } from "../../app/router.ts";
import { remember } from "../clip/useClip.ts";
import { clock, day, duration, toLocalInput, zoneName } from "../../format/time.ts";
import { Button } from "../../ui/Button.tsx";
import { Disclosure } from "../../ui/Disclosure.tsx";
import { Icon } from "../../ui/Icon.tsx";
import { Note } from "../../ui/Note.tsx";
import { ProblemNote } from "../../ui/ProblemNote.tsx";
import { probeDuration } from "./media.ts";

/** Below this, a recording is often not distinctive enough to be found. */
const FOUND_BEST_S = 180;
const DAY = 86400;
const MARGINS: [number, string][] = [[3600, "an hour"], [6 * 3600, "6 hours"], [DAY, "a day"]];

interface Picked {
  file: File;
  /** Seconds, null if the browser can't read it, undefined while reading. */
  seconds: number | null | undefined;
}

export function UploadForm({ log }: { log: Log | null }) {
  const [picked, setPicked] = useState<Picked | null>(null);
  const [when, setWhen] = useState("");
  const [margin, setMargin] = useState(DAY);
  const [dragging, setDragging] = useState(false);
  const [progress, setProgress] = useState<number | null>(null);
  const [problem, setProblem] = useState<Problem | null>(null);
  const abort = useRef<AbortController | null>(null);

  const reach = log?.max_search_seconds ?? 4 * DAY;
  const days = Math.round(reach / DAY);

  const pick = async (file: File | undefined) => {
    if (!file) return;
    setProblem(null);
    // A file last changed before the search reaches can't be found without a date: offer its own.
    const changed = file.lastModified / 1000;
    setWhen(changed < Date.now() / 1000 - reach ? toLocalInput(changed) : "");
    setMargin(DAY);
    setPicked({ file, seconds: undefined });
    setPicked({ file, seconds: await probeDuration(file) });
  };

  const at = when ? new Date(when).getTime() / 1000 : null;
  const window: Window | null = at === null ? null : { from_unix: Math.max(0, Math.floor(at - margin)), to_unix: Math.ceil(at + margin) };

  const fixes: string[] = [];
  if (picked && log) {
    const { min_seconds, max_seconds, max_bytes } = log.clip;
    const s = picked.seconds;
    if (picked.file.size > max_bytes) fixes.push(`This file is ${(picked.file.size / 2 ** 20).toFixed(0)} MB; the limit is ${max_bytes / 2 ** 20} MB. For a video, export only its audio.`);
    if (typeof s === "number" && s < min_seconds) fixes.push(`This recording is ${duration(s)} long. Sixty needs at least ${duration(min_seconds)}, and three minutes or more works best.`);
    if (typeof s === "number" && s > max_seconds + 1) fixes.push(`This recording is ${duration(s)} long; the limit is ${duration(max_seconds)}. Trim it to the part you want checked.`);
    if (window && log.start_unix !== null && window.to_unix < log.start_unix) fixes.push(`The grid log starts ${day(log.start_unix)}, so a recording made before then can't be dated.`);
    if (window && window.from_unix > Date.now() / 1000) fixes.push("That date is in the future.");
  }

  const busy = progress !== null;
  const ready = picked !== null && picked.seconds !== undefined && fixes.length === 0 && !busy;
  const short = log !== null && typeof picked?.seconds === "number" && picked.seconds >= log.clip.min_seconds && picked.seconds < FOUND_BEST_S;

  const submit = async (e: Event) => {
    e.preventDefault();
    if (!ready || !picked) return;
    setProblem(null);
    setProgress(0);
    abort.current = new AbortController();
    try {
      const clip = await uploadClip(picked.file, window, setProgress, abort.current.signal);
      remember(clip);
      navigate(`/c/${clip.id}`);
    } catch (error) {
      setProblem(describe(error));
      setProgress(null);
    }
  };

  const field = "min-h-11 w-full rounded-md border border-line-strong bg-white px-3 py-2 text-ink hover:border-muted focus-visible:border-ink focus-visible:outline-none focus-visible:ring-3 focus-visible:ring-blue-soft";

  return (
    <form onSubmit={submit} noValidate aria-labelledby="try-title" class="space-y-6">
      <label
        class={
          "relative flex min-h-36 cursor-pointer flex-col items-center justify-center gap-2 rounded-lg border-2 border-dashed px-4 py-6 text-center transition-colors duration-150 " +
          "focus-within:border-action focus-within:bg-action-soft " +
          (dragging ? "border-action bg-action-soft" : picked ? "border-line-strong bg-surface" : "border-line-strong bg-white hover:border-action hover:bg-action-soft")
        }
        onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => { e.preventDefault(); setDragging(false); if (!busy) void pick(e.dataTransfer?.files[0]); }}
      >
        <input
          type="file"
          accept="audio/*,video/*,.m4a,.mp3,.wav,.aac,.ogg,.opus,.flac,.mp4,.mov,.webm"
          class="sr-only"
          disabled={busy}
          onChange={(e) => void pick(e.currentTarget.files?.[0])}
        />
        <Icon name={picked ? "file" : "upload"} size={24} class="text-action" />
        {picked ? (
          <span class="min-w-0 max-w-full space-y-0.5">
            <span class="block truncate font-semibold text-ink">{picked.file.name}</span>
            <span class="block text-sm text-muted">
              {(picked.file.size / 2 ** 20).toFixed(1)} MB
              {picked.seconds === undefined ? " · reading its length…" : picked.seconds === null ? "" : ` · ${duration(picked.seconds)}`}
              {" · "}<span class="text-action underline underline-offset-2">choose another</span>
            </span>
          </span>
        ) : (
          <span class="space-y-0.5">
            <span class="block font-semibold text-ink">Drop a recording here, or choose one</span>
            <span class="block text-sm text-muted">Audio or video, three minutes or more, made near something plugged in</span>
          </span>
        )}
      </label>

      <Disclosure key={picked ? `${picked.file.name}-${picked.file.lastModified}` : ""} title={`Older than ${days} days?`} open={when !== ""}>
        <div class="space-y-3">
          <p class="text-ink-2">Sixty searches the last {days} days. For an older recording, say roughly when it was made.</p>
          <div class="grid gap-3 sm:grid-cols-[minmax(0,1fr)_12rem]">
            <label class="space-y-1.5">
              <span class="block font-semibold text-ink">Around</span>
              <input type="datetime-local" class={field} value={when} disabled={busy} max={toLocalInput(Date.now() / 1000)} onInput={(e) => setWhen(e.currentTarget.value)} />
            </label>
            <label class="space-y-1.5">
              <span class="block font-semibold text-ink">Give or take</span>
              <select class={`${field} pr-10`} value={margin} disabled={busy || !when} onChange={(e) => setMargin(Number(e.currentTarget.value))}>
                {MARGINS.map(([s, label]) => <option key={s} value={s}>{label}</option>)}
              </select>
            </label>
          </div>
          {log?.start_unix != null && (
            <p class="text-sm text-muted">The grid log starts {day(log.start_unix)}, {clock(log.start_unix, false)} {zoneName(log.start_unix)}. Nothing made before then can be dated.</p>
          )}
        </div>
      </Disclosure>

      {log?.stale && <Note tone="warn" title="The grid log is running behind">Recordings from the last few minutes can't be dated until it catches up. Older ones are fine.</Note>}
      {short && <Note tone="info" title="Short recordings are harder to place">Three minutes or more is found far more often. You can still try this one.</Note>}
      {fixes.length > 0 && (
        <Note tone="warn" title={fixes.length === 1 ? "One thing to fix first" : "A few things to fix first"} role="status">
          {fixes.map((f) => <p key={f}>{f}</p>)}
        </Note>
      )}
      {problem && <ProblemNote problem={problem} />}

      {busy ? (
        <div class="space-y-3" role="status" aria-live="polite">
          <div class="flex items-baseline justify-between gap-3">
            <p class="font-semibold">{progress < 1 ? "Uploading" : "Uploaded, starting the check…"}</p>
            <p class="num text-sm text-muted">{Math.round(progress * 100)}%</p>
          </div>
          <div class="h-2 overflow-hidden bg-surface-2" aria-hidden="true">
            <div class="h-full bg-blue transition-[width] duration-200 ease-out" style={{ width: `${progress * 100}%` }} />
          </div>
          {progress < 1 && <Button variant="quiet" size="sm" onClick={() => abort.current?.abort()}>Cancel upload</Button>}
        </div>
      ) : (
        <div class="space-y-3">
          <Button type="submit" variant="primary" disabled={!ready} class="ml-3">Find out when</Button>
          <p class="text-sm text-muted">Your recording is deleted after the check. The result's link can be opened by anyone you send it to.</p>
        </div>
      )}
    </form>
  );
}
