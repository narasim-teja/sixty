/**
 * Check a recording, start to finish, on one stage: pick or drop a file and it becomes the trunk's
 * missing wedge, ridged with its own sound; it is sent, tried against the log, and drops into place if
 * it is found. What the API would refuse is said here first; the API stays the authority.
 */
import { useEffect, useMemo, useRef, useState } from "preact/hooks";
import { uploadClip, type Clip, type Log, type Window } from "../../api.ts";
import { describe, type Problem } from "../../app/problems.ts";
import { useResource } from "../../app/useResource.ts";
import { day, duration } from "../../format/time.ts";
import { Button, FileButton, LinkButton } from "../../ui/Button.tsx";
import { Icon } from "../../ui/Icon.tsx";
import { Note } from "../../ui/Note.tsx";
import { ProblemNote } from "../../ui/ProblemNote.tsx";
import { loadDemo } from "../check/demo.ts";
import { probeDuration, readLoudness } from "../check/media.ts";
import { Outcome } from "../check/Outcome.tsx";
import { Stage } from "../check/Stage.tsx";
import { blank, demoTrack, matchOf, stepOf } from "../check/tracks.ts";
import type { Track } from "../check/trunk/track.ts";
import { useClip } from "../check/useClip.ts";
import { savedBeforeLog, windowFor } from "../check/window.ts";

/** Below this, a recording is often not distinctive enough to be found. */
const FOUND_BEST_S = 180;
const ACCEPT = "audio/*,video/*,.m4a,.mp3,.wav,.aac,.ogg,.opus,.flac,.mp4,.mov,.webm";
const megabytes = (bytes: number) => bytes / 2 ** 20;

interface Picked {
  file: File;
  /** Seconds, null if the browser can't read it, undefined while reading. */
  seconds: number | null | undefined;
  /** Its loudness, once read. */
  sound: Track | null;
}

export function TryIt({ log }: { log: Log | null }) {
  const [example] = useResource(loadDemo);
  const demo = useMemo(() => (example.status === "ready" ? demoTrack(example.value) : null), [example.status]);
  const [picked, setPicked] = useState<Picked | null>(null);
  const [over, setOver] = useState(false);
  const [progress, setProgress] = useState<number | null>(null);
  const [problem, setProblem] = useState<Problem | null>(null);
  const [sent, setSent] = useState<Clip | null>(null);
  const abort = useRef<AbortController | null>(null);
  const latest = useRef<File | null>(null);
  useEffect(() => () => abort.current?.abort(), []);

  const { clip, error } = useClip(sent?.id ?? null, sent);
  const match = useMemo(() => clip && matchOf(clip), [clip]);
  const busy = progress !== null || (clip !== null && stepOf(clip) === "searching");

  const pick = (file: File | undefined) => {
    if (!file || busy) return;
    latest.current = file;
    setProblem(null);
    setSent(null);
    setPicked({ file, seconds: undefined, sound: null });
    // Two readings of the same file; whichever file was picked last is the one they may change.
    const change = (part: Partial<Picked>) => { if (latest.current === file) setPicked((p) => p && { ...p, ...part }); };
    void probeDuration(file).then((seconds) => {
      change({ seconds });
      return readLoudness(file).then((values) => {
        if (values) change({ sound: { kind: "sound", values, startUnix: null, seconds: seconds ?? values.length } });
      });
    });
  };
  const again = () => {
    latest.current = null;
    setPicked(null);
    setSent(null);
    setProblem(null);
  };

  const send = async () => {
    if (!picked) return;
    setProblem(null);
    setProgress(0);
    abort.current = new AbortController();
    try {
      setSent(await uploadClip(picked.file, windowFor(picked.file, log), setProgress, abort.current.signal));
    } catch (error) {
      setProblem(describe(error));
    }
    setProgress(null);
  };

  return (
    <Stage
      id="try"
      title="Check a recording"
      lead={<p>Free, no account. It works for recordings made in the eastern US and Canada.</p>}
      grid={match?.grid ?? demo}
      piece={match?.hum ?? picked?.sound ?? (picked && blank)}
      step={clip ? stepOf(clip) : picked ? "held" : "empty"}
      fill={progress ?? 1}
      inviting={over}
      onFile={{ over: setOver, drop: pick }}
      notch={
        <label for="recording" class="spec block w-28 cursor-pointer py-3 text-center text-micro text-ink sm:w-44">
          <Icon name="upload" size={20} class="mx-auto mb-1" />{over ? "Let go" : "Yours goes here"}
        </label>
      }
    >
      {clip ? (
        <div class="space-y-5">
          {error !== null && <ProblemNote problem={describe(error)} />}
          <Outcome clip={clip} arriving>
            <div class="flex flex-wrap items-center gap-x-3 gap-y-3 pl-3">
              <Button onClick={again}>Check another</Button>
              {clip.answer && clip.answer.verdict !== "rejected" && <LinkButton href={`/c/${clip.id}`} variant="quiet">{match ? "See the match" : "See what was searched"}</LinkButton>}
            </div>
          </Outcome>
        </div>
      ) : progress !== null ? (
        <Sending file={picked!.file} progress={progress} onCancel={() => abort.current?.abort()} />
      ) : picked ? (
        <Ready picked={picked} log={log} problem={problem} onSend={send} onPick={pick} />
      ) : (
        <div class="space-y-5">
          <FileButton id="recording" onPick={pick} accept={ACCEPT} variant="primary" size="lg" class="ml-4">Choose a recording</FileButton>
          <p class="text-ink-2"><span class="pointer-coarse:hidden">Or drop it anywhere here. </span>Audio or video, three minutes or more, made near something plugged in.</p>
          <Behind log={log} />
        </div>
      )}
    </Stage>
  );
}

const Behind = ({ log }: { log: Log | null }) => log?.stale
  ? <Note tone="warn" title="The grid log is running behind">Recordings from the last few minutes can't be dated until it catches up. Older ones are fine.</Note>
  : null;

/** A recording is picked: what it is, what stops it if anything does, and the button that sends it. */
function Ready({ picked, log, problem, onSend, onPick }: {
  picked: Picked;
  log: Log | null;
  problem: Problem | null;
  onSend: () => void;
  onPick: (file: File | undefined) => void;
}) {
  const { file, seconds } = picked;
  const fixes = fixesFor(picked, log);
  const short = log !== null && typeof seconds === "number" && seconds >= log.clip.min_seconds && seconds < FOUND_BEST_S;
  return (
    <div class="space-y-5">
      <div>
        <h3 class="type-subheading truncate">{file.name}</h3>
        <p class="num text-sm text-ink-2">
          {megabytes(file.size).toFixed(1)} MB{seconds === undefined ? " · reading its length…" : seconds === null ? "" : ` · ${duration(seconds)}`}
        </p>
      </div>
      <Behind log={log} />
      {short && <Note tone="info" title="Short recordings are harder to place">Three minutes or more is found far more often. You can still try this one.</Note>}
      {savedBeforeLog(file, log) && (
        <Note tone="warn" title="This file may be too old">
          <p>It was last saved on {day(file.lastModified / 1000)}, and the grid log starts on {day(log!.start_unix!)}. Nothing made before then can be dated.</p>
        </Note>
      )}
      {fixes.map((f) => <Note key={f} tone="warn" title="One thing to fix first" role="status"><p>{f}</p></Note>)}
      {problem && <ProblemNote problem={problem} />}
      <div class="flex flex-wrap items-center gap-x-3 gap-y-3 pl-4">
        <Button variant="primary" size="lg" disabled={seconds === undefined || fixes.length > 0} onClick={onSend}>Find out when</Button>
        <FileButton onPick={onPick} accept={ACCEPT} variant="quiet">Choose another</FileButton>
      </div>
      <p class="text-sm text-muted">Your recording is deleted after the check. The result's link can be opened by anyone you send it to.</p>
    </div>
  );
}

function Sending({ file, progress, onCancel }: { file: File; progress: number; onCancel: () => void }) {
  return (
    <div class="space-y-4">
      <div role="status">
        <h3 class="type-subheading">{progress < 1 ? "Sending your recording" : "Sent, starting the check…"}</h3>
        <p class="truncate text-sm text-ink-2">{file.name}</p>
      </div>
      <p aria-hidden="true" class="num type-title">{Math.round(progress * 100)}%</p>
      {progress < 1 && <Button variant="quiet" size="sm" class="-ml-1" onClick={onCancel}>Cancel</Button>}
    </div>
  );
}

function fixesFor({ file, seconds }: Picked, log: Log | null): string[] {
  if (!log) return [];
  const { min_seconds, max_seconds, max_bytes } = log.clip;
  const fixes: string[] = [];
  if (file.size > max_bytes) fixes.push(`This file is ${megabytes(file.size).toFixed(0)} MB; the limit is ${megabytes(max_bytes)} MB. For a video, export only its audio.`);
  if (typeof seconds === "number" && seconds < min_seconds) fixes.push(`This recording is ${duration(seconds)} long. Sixty needs at least ${duration(min_seconds)}, and three minutes or more works best.`);
  if (typeof seconds === "number" && seconds > max_seconds + 1) fixes.push(`This recording is ${duration(seconds)} long; the limit is ${duration(max_seconds)}. Trim it to the part you want checked.`);
  return fixes;
}
