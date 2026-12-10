/**
 * The first viewport, and the whole check: the claim, and the trunk it is about. Pick or drop a file and it
 * becomes the trunk's missing wedge, ridged with its own sound. It is sent at once, tried against the log, and
 * drops into place if it is found. It is held back only if the API would refuse it, or if it seems older
 * than the log. The API stays the authority.
 */
import type { ComponentChildren } from "preact";
import { useEffect, useMemo, useRef, useState } from "preact/hooks";
import { Cancelled, uploadClip, type Clip, type Log, type Window } from "../../api.ts";
import { describe, type Problem } from "../../app/problems.ts";
import { day, duration } from "../../format/time.ts";
import { Button, FileButton, LinkButton } from "../../ui/Button.tsx";
import { Icon } from "../../ui/Icon.tsx";
import { Note } from "../../ui/Note.tsx";
import { ProblemNote } from "../../ui/ProblemNote.tsx";
import { probeDuration, readLoudness } from "../check/media.ts";
import { Found, Outcome } from "../check/Outcome.tsx";
import { Stage } from "../check/Stage.tsx";
import { blank, foundHum, stepOf, type Example } from "../check/tracks.ts";
import type { Track } from "../check/trunk/track.ts";
import { useClip } from "../check/useClip.ts";
import { savedBeforeLog, windowFor } from "../check/window.ts";

const ACCEPT = "audio/*,video/*,.m4a,.mp3,.wav,.aac,.ogg,.opus,.flac,.mp4,.mov,.webm";
const megabytes = (bytes: number) => bytes / 2 ** 20;

interface Picked {
  file: File;
  /** Seconds, null if the browser can't read it, undefined while reading. */
  seconds: number | null | undefined;
  /** Its loudness, once read. */
  sound: Track | null;
}

/** How long the example tries the notch before it fits: about as long as a real check. */
const EXAMPLE_SEARCH_MS = 2600;

export function Check({ log, example, runExample }: {
  log: Log | null;
  example: Example | null;
  /** Play the example each time this goes up. */
  runExample: number;
}) {
  const [picked, setPicked] = useState<Picked | null>(null);
  const [over, setOver] = useState(false);
  const [progress, setProgress] = useState<number | null>(null);
  const [problem, setProblem] = useState<Problem | null>(null);
  const [sent, setSent] = useState<Clip | null>(null);
  const [showing, setShowing] = useState<"searching" | "seated" | null>(null);
  const abort = useRef<AbortController | null>(null);
  const latest = useRef<File | null>(null);
  useEffect(() => () => abort.current?.abort(), []);

  const { clip, error } = useClip(sent?.id ?? null, sent);
  useEffect(() => {
    if (showing !== "searching") return;
    const timer = setTimeout(() => setShowing("seated"), EXAMPLE_SEARCH_MS);
    return () => clearTimeout(timer);
  }, [showing]);

  const hum = useMemo(() => clip && foundHum(clip), [clip]);
  const busy = progress !== null || (clip !== null && stepOf(clip) === "searching");

  const pick = (file: File | undefined) => {
    if (!file || busy) return;
    latest.current = file;
    setShowing(null);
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
    setShowing(null);
    setPicked(null);
    setSent(null);
    setProblem(null);
  };

  // Asked for while a recording is on its way: that one comes first.
  useEffect(() => {
    if (runExample === 0 || busy || !example) return;
    again();
    setShowing("searching");
  }, [runExample]);

  const send = async () => {
    if (!picked) return;
    setProblem(null);
    setProgress(0);
    abort.current = new AbortController();
    try {
      setSent(await uploadClip(picked.file, windowFor(picked.file, log), setProgress, abort.current.signal));
    } catch (error) {
      if (error instanceof Cancelled) again();
      else setProblem(describe(error));
    }
    setProgress(null);
  };
  // As soon as its length is known, or known to be unreadable here.
  useEffect(() => {
    if (picked && picked.seconds !== undefined && fixesFor(picked, log).length === 0 && !savedBeforeLog(picked.file, log)) void send();
  }, [picked?.file, picked?.seconds]);

  return (
    <Stage
      id="try"
      title={"Shazam, but\u00a0for\u00a0time."}
      grid={(showing === "seated" ? example?.grid : hum) ?? example?.log ?? null}
      piece={showing ? example!.hum : hum ?? picked?.sound ?? (picked && blank)}
      step={showing ?? (clip ? stepOf(clip) : picked ? "held" : "empty")}
      fill={progress ?? 1}
      inviting={over}
      recordingSince={log && !log.stale ? log.start_unix : null}
      onFile={{ over: setOver, drop: pick }}
      notch={
        <label for="recording" class="block w-20 cursor-pointer py-3 text-center text-xs leading-tight font-semibold text-ink lg:w-40 lg:text-sm">
          <Icon name="upload" size={20} class="mx-auto mb-1" />{over ? "Let go" : "Yours goes here"}
        </label>
      }
    >
      {showing ? (
        <ExampleWords example={example!} found={showing === "seated"}>
          <FileButton onPick={pick} accept={ACCEPT} variant="primary">Check your own</FileButton>
          <Button variant="quiet" onClick={again}>Close</Button>
        </ExampleWords>
      ) : clip ? (
        <div class="space-y-5">
          {error !== null && <ProblemNote problem={describe(error)} />}
          <Outcome clip={clip} arriving page={`/c/${clip.id}`}>
            <div class="flex flex-wrap items-center gap-2">
              <FileButton onPick={pick} accept={ACCEPT}>Check another</FileButton>
              {clip.answer && clip.answer.verdict !== "rejected" && <LinkButton href={`/c/${clip.id}`} variant="quiet">{hum ? "See the evidence" : "Where we looked"}</LinkButton>}
            </div>
          </Outcome>
        </div>
      ) : progress !== null ? (
        <Sending file={picked!.file} progress={progress} onCancel={() => abort.current?.abort()} />
      ) : picked ? (
        <Held picked={picked} log={log} problem={problem} onSend={send} onPick={pick} />
      ) : (
        <div class="space-y-5">
          <p class="text-ink-2 sm:text-lg">Upload a recording and find out when it was made, from the power grid's hum hidden in the sound.</p>
          <div class="flex flex-wrap items-center gap-2">
            <FileButton id="recording" onPick={pick} accept={ACCEPT} variant="primary" size="lg">Check a recording</FileButton>
            {example && <Button variant="quiet" size="lg" onClick={() => setShowing("searching")}>Try an example</Button>}
          </div>
          <p class="text-sm text-muted">Free, no account. Works on three minutes or more of audio or video, recorded near something plugged in, in the eastern US or Canada.</p>
          <p class="text-sm text-muted">We delete your recording after the check. Anyone with the result's link can open it.</p>
          <Behind log={log} />
        </div>
      )}
    </Stage>
  );
}

/** The site's own example: a real recording, and how much better it fits its place than any other. */
function ExampleWords({ example, found, children }: { example: Example; found: boolean; children: ComponentChildren }) {
  if (!found) {
    return (
      <div class="space-y-2">
        <h2 class="type-heading">Looking for where it fits</h2>
        <p class="text-ink-2">This is our desk fan: three minutes, recorded on an iPhone.</p>
      </div>
    );
  }
  return (
    <div class="animate-enter space-y-6 motion-safe:[animation-delay:1500ms]">
      <Found at={example.startUnix}>It fits here {Math.floor(example.runnerUpMhz / example.fitMhz)} times as closely as at the next best time.</Found>
      <div class="flex flex-wrap items-center gap-2">{children}</div>
    </div>
  );
}

const Behind = ({ log }: { log: Log | null }) => log?.stale
  ? <Note tone="warn" title="The log is running behind">Anything recorded in the last few minutes has to wait until it catches up. Older recordings are fine.</Note>
  : null;

/** A recording that has not been sent: its length is still being read, or something stands in the way. */
function Held({ picked, log, problem, onSend, onPick }: {
  picked: Picked;
  log: Log | null;
  problem: Problem | null;
  onSend: () => void;
  onPick: (file: File | undefined) => void;
}) {
  const { file, seconds } = picked;
  const fixes = fixesFor(picked, log);
  const old = fixes.length === 0 && savedBeforeLog(file, log);
  return (
    <div class="space-y-5">
      <div>
        <h2 class="type-subheading truncate">{file.name}</h2>
        <p class="num text-sm text-ink-2">
          {megabytes(file.size).toFixed(1)} MB{seconds === undefined ? " · reading its length…" : seconds === null ? "" : ` · ${duration(seconds)}`}
        </p>
      </div>
      {fixes.map((f) => <Note key={f} tone="warn" title="We can't check this file" role="status"><p>{f}</p></Note>)}
      {old && !problem && (
        <Note tone="warn" title="This file may be too old" role="status">
          <p>It was last saved on {day(file.lastModified / 1000)}. Sixty started logging on {day(log!.start_unix!)} and can't date anything older.</p>
        </Note>
      )}
      {problem && <ProblemNote problem={problem} onRetry={onSend} />}
      <div class="flex flex-wrap items-center gap-2">
        <FileButton onPick={onPick} accept={ACCEPT} variant={fixes.length || old ? "primary" : "secondary"}>Choose another</FileButton>
        {old && !problem && <Button variant="quiet" disabled={seconds === undefined} onClick={onSend}>Check it anyway</Button>}
      </div>
    </div>
  );
}

function Sending({ file, progress, onCancel }: { file: File; progress: number; onCancel: () => void }) {
  return (
    <div class="space-y-4">
      <div role="status">
        <h2 class="type-subheading">{progress < 1 ? "Sending your recording" : "Sent"}</h2>
        <p class="truncate text-sm text-ink-2">{file.name}</p>
      </div>
      <p aria-hidden="true" class="type-figure">{Math.round(progress * 100)}%</p>
      {progress < 1 && <Button variant="quiet" size="sm" class="-ml-3" onClick={onCancel}>Cancel</Button>}
    </div>
  );
}

function fixesFor({ file, seconds }: Picked, log: Log | null): string[] {
  if (!log) return [];
  const { min_seconds, max_seconds, max_bytes } = log.clip;
  const fixes: string[] = [];
  if (file.size > max_bytes) fixes.push(`This file is ${megabytes(file.size).toFixed(0)} MB and the limit is ${megabytes(max_bytes)} MB. If it's a video, export just the audio.`);
  if (typeof seconds === "number" && seconds < min_seconds) fixes.push(`It's ${duration(seconds)} long. Sixty needs at least ${duration(min_seconds)}, and three minutes works better.`);
  if (typeof seconds === "number" && seconds > max_seconds + 1) fixes.push(`It's ${duration(seconds)} long and the limit is ${duration(max_seconds)}. Trim it to the part you want checked.`);
  return fixes;
}
