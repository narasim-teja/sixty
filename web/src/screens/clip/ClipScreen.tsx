/** One check at its own address, the link people share: the stage with its answer, then the evidence. */
import type { Answer, Clip } from "../../api.ts";
import { describe } from "../../app/problems.ts";
import { useResource } from "../../app/useResource.ts";
import { clock, day, duration, moment, zoneName } from "../../format/time.ts";
import { useMemo } from "preact/hooks";
import { Facts } from "../../ui/Bits.tsx";
import { ProblemNote } from "../../ui/ProblemNote.tsx";
import { TraceChart } from "../../ui/TraceChart.tsx";
import { loadDemo } from "../check/demo.ts";
import { Outcome } from "../check/Outcome.tsx";
import { Stage } from "../check/Stage.tsx";
import { blank, exampleOf, foundHum, stepOf } from "../check/tracks.ts";
import { useClip } from "../check/useClip.ts";

export function ClipScreen({ id }: { id: string }) {
  const { clip, error } = useClip(id);
  const [example] = useResource(loadDemo);
  const hum = useMemo(() => clip && foundHum(clip), [clip]);
  const log = useMemo(() => (example.status === "ready" ? exampleOf(example.value).log : null), [example.status]);
  if (!clip && error !== null) {
    return <div class="mx-auto max-w-column space-y-6 px-4 py-16 sm:px-6"><ProblemNote problem={describe(error)} /></div>;
  }
  return (
    <>
      <Stage
        title="When was it recorded?"
        lead={clip ? `Uploaded ${moment(clip.created_unix)}.` : "Loading the check…"}
        // Nothing until the check has loaded, so an answer's rings are the first ones seen.
        grid={hum ?? (clip && log)}
        piece={hum ?? (clip && blank)}
        step={clip ? stepOf(clip) : "empty"}
      >
        {clip && (
          <div class="space-y-5">
            {error !== null && <ProblemNote problem={describe(error)} />}
            <Outcome clip={clip} />
          </div>
        )}
      </Stage>
      {clip?.answer && <Evidence clip={clip} a={clip.answer} />}
    </>
  );
}

function Evidence({ clip, a }: { clip: Clip; a: Answer }) {
  return (
    <div class="mx-auto max-w-column space-y-16 px-4 py-16 sm:px-6 sm:py-20">
      {a.trace && <Hum trace={a.trace} />}
      {a.verdict === "not_found" && a.searched && (
        <section class="space-y-3 text-ink-2">
          <h2 class="type-heading text-ink">Where we looked</h2>
          <p>From {moment(a.searched.from_unix)} to {moment(a.searched.to_unix)}. That's the four days before you uploaded it, or before the file was last saved if that was earlier.</p>
          <p>Copying or exporting a file can change its date. If yours is older, try the original. Sixty only covers the eastern US and Canada.</p>
          <p>Not finding a time says nothing about whether a recording is genuine.</p>
        </section>
      )}
      <Details clip={clip} a={a} />
    </div>
  );
}

/** The recording's hum, second by second: what was matched. */
function Hum({ trace }: { trace: NonNullable<Answer["trace"]> }) {
  return (
    <figure class="space-y-4">
      <figcaption class="space-y-1">
        <h2 class="type-heading">The hum we matched</h2>
        <p class="text-ink-2">This is the recording's own hum. It fits our log of the grid at this time, and at no other time we searched.</p>
      </figcaption>
      <div class="rounded-md border border-line px-2 pt-3 pb-1 sm:px-4">
        <TraceChart label="The recording's hum" points={trace.clip_mhz.map((mhz, i) => ({ t: trace.start_unix + i, mhz }))} />
      </div>
      <p class="text-sm text-muted">We don't show the log itself, because it could be used to fake a recording.</p>
    </figure>
  );
}

function Details({ clip, a }: { clip: Clip; a: Answer }) {
  const rows: [string, preact.ComponentChildren][] = [];
  if (a.detail) rows.push(["Reason", a.detail]);
  if (a.hum) {
    rows.push(["Length", duration(a.hum.clip_seconds)]);
    rows.push(["Hum", `${a.hum.harmonic} Hz, ${Math.round(a.hum.snr_db)} dB above the background, ${duration(a.hum.usable_seconds)} of it clear`]);
  }
  if (a.searched) rows.push(["Searched", `${clock(a.searched.from_unix)} ${day(a.searched.from_unix)} to ${clock(a.searched.to_unix)} ${day(a.searched.to_unix)}, ${zoneName(a.searched.to_unix)}`]);
  rows.push(["File fingerprint", <span class="mono">{clip.sha256}</span>]);
  return (
    <section class="space-y-4">
      <h2 class="type-heading">Details</h2>
      <Facts rows={rows} />
      <p class="text-sm text-muted">The fingerprint (SHA-256) identifies the exact file we checked. We deleted the file.</p>
    </section>
  );
}
