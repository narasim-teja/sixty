/** One check at its own address, the link people share: the stage with its answer, then the evidence. */
import type { Answer, Clip } from "../../api.ts";
import { describe } from "../../app/problems.ts";
import { useResource } from "../../app/useResource.ts";
import { clock, day, duration, moment, zoneName } from "../../format/time.ts";
import { useMemo } from "preact/hooks";
import { Facts } from "../../ui/Bits.tsx";
import { LinkButton } from "../../ui/Button.tsx";
import { panelClass } from "../../ui/Panel.tsx";
import { ProblemNote } from "../../ui/ProblemNote.tsx";
import { TraceChart } from "../../ui/TraceChart.tsx";
import { loadDemo } from "../check/demo.ts";
import { Outcome } from "../check/Outcome.tsx";
import { Stage } from "../check/Stage.tsx";
import { blank, demoTrack, matchOf, stepOf } from "../check/tracks.ts";
import { useClip } from "../check/useClip.ts";

const Another = () => <p class="pl-3"><LinkButton href="/#try">Check another recording</LinkButton></p>;

export function ClipScreen({ id }: { id: string }) {
  const { clip, error } = useClip(id);
  const [example] = useResource(loadDemo);
  const match = useMemo(() => clip && matchOf(clip), [clip]);
  const demo = useMemo(() => (example.status === "ready" ? demoTrack(example.value) : null), [example.status]);
  if (!clip && error !== null) {
    return <div class="mx-auto max-w-column space-y-6 px-4 py-16 sm:px-6"><ProblemNote problem={describe(error)} /><Another /></div>;
  }
  return (
    <>
      <Stage
        level={1}
        title="When was it made?"
        lead={<p>{clip ? `Uploaded ${moment(clip.created_unix)}.` : "Loading the check…"}</p>}
        // Nothing until the check has loaded, so an answer's rings are the first ones seen.
        grid={match?.grid ?? (clip && demo)}
        piece={match?.hum ?? (clip && blank)}
        step={clip ? stepOf(clip) : "empty"}
      >
        {clip && (
          <div class="space-y-5">
            {error !== null && <ProblemNote problem={describe(error)} />}
            <Outcome clip={clip} level={2}><Another /></Outcome>
          </div>
        )}
      </Stage>
      {clip?.answer && <Evidence clip={clip} a={clip.answer} />}
    </>
  );
}

function Evidence({ clip, a }: { clip: Clip; a: Answer }) {
  return (
    <div class="mx-auto max-w-column space-y-14 px-4 py-16 sm:px-6 sm:py-20">
      {a.trace && <Match trace={a.trace} />}
      {a.verdict === "not_found" && a.searched && (
        <section class="space-y-3 text-ink-2">
          <h2 class="type-heading text-ink">Where Sixty looked</h2>
          <p>From {moment(a.searched.from_unix)} to {moment(a.searched.to_unix)}: the four days before the upload, or before the file was last saved if that was earlier.</p>
          <p>A copied or re-exported file can lose its date. If yours is older than this, send the original. It also only works for recordings made in the eastern US and Canada.</p>
        </section>
      )}
      <Details clip={clip} a={a} />
    </div>
  );
}

/** The recording's hum drawn over the grid's, second by second. */
function Match({ trace }: { trace: NonNullable<Answer["trace"]> }) {
  const line = (mhz: (number | null)[]) => mhz.map((m, i) => ({ t: trace.start_unix + i, mhz: m }));
  return (
    <figure class="space-y-4">
      <figcaption class="space-y-1">
        <h2 class="type-heading">The same rings, as a graph</h2>
        <p class="text-ink-2">The closer the two lines run together, the better the match.</p>
      </figcaption>
      <div class={panelClass("framed", "chart")}>
        <TraceChart label="The recording's hum over the grid's" points={line(trace.grid_mhz)} clip={line(trace.clip_mhz)} />
      </div>
      <ul class="spec flex flex-wrap gap-x-6 gap-y-1 text-micro text-ink-2">
        <li class="flex items-center gap-2"><span aria-hidden="true" class="h-1.5 w-6 bg-blue/40" />The grid</li>
        <li class="flex items-center gap-2"><span aria-hidden="true" class="h-0.5 w-6 bg-ink" />Your recording</li>
      </ul>
    </figure>
  );
}

function Details({ clip, a }: { clip: Clip; a: Answer }) {
  const rows: [string, preact.ComponentChildren][] = [];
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
      <p class="text-sm text-muted">The fingerprint (SHA-256) identifies the exact file that was checked. The file itself was deleted.</p>
    </section>
  );
}
