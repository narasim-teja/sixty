/** One check, live: what it is doing, then its answer. The same page is the link people share. */
import type { Answer, Clip } from "../../api.ts";
import { describe } from "../../app/problems.ts";
import { clock, day, duration, moment, zoneName } from "../../format/time.ts";
import { Facts, Skeleton } from "../../ui/Bits.tsx";
import { LinkButton } from "../../ui/Button.tsx";
import { CopyField } from "../../ui/CopyField.tsx";
import { Disclosure } from "../../ui/Disclosure.tsx";
import { Icon } from "../../ui/Icon.tsx";
import { Note } from "../../ui/Note.tsx";
import { panelClass } from "../../ui/Panel.tsx";
import { ProblemNote } from "../../ui/ProblemNote.tsx";
import { TraceChart } from "../../ui/TraceChart.tsx";
import { odds, rejected, sentence } from "./answers.ts";
import { Steps } from "./Steps.tsx";
import { useClip } from "./useClip.ts";

export function ClipScreen({ id }: { id: string }) {
  const { clip, error } = useClip(id);
  return (
    <div class="mx-auto max-w-column px-4 pt-8 pb-24 sm:px-6 sm:pt-12">
      {clip ? (
        <article class="space-y-10">
          <header class="space-y-5">
            <div class="space-y-2">
              <h1 class="type-title">When was it made?</h1>
              <p class="text-ink-2">Uploaded {moment(clip.created_unix)}.</p>
            </div>
            <Steps clip={clip} />
          </header>
          {error !== null && <ProblemNote problem={describe(error)} />}
          <div aria-live="polite"><Body clip={clip} /></div>
        </article>
      ) : error !== null ? (
        <div class="space-y-6"><ProblemNote problem={describe(error)} /><Another /></div>
      ) : (
        <div class="space-y-6" aria-busy="true" aria-label="Loading the check">
          <Skeleton class="h-9 w-2/3" /><Skeleton class="h-2 w-full" /><Skeleton class="h-40 w-full" />
        </div>
      )}
    </div>
  );
}

function Body({ clip }: { clip: Clip }) {
  if (clip.status === "failed") {
    return (
      <div class="space-y-6">
        <Note tone="error" title="This check broke on our side" role="alert">It isn't anything about your recording. Please try it again.</Note>
        <Another />
      </div>
    );
  }
  if (clip.status === "waiting") {
    return (
      <Stage title="Waiting for the grid log">
        Your recording isn't in the log so far. If you made it just now, its minutes are still on their way, so Sixty looks again in a few minutes. You can close this page and come back to its link. If you made it more than four days ago, check it again with a rough date instead.
      </Stage>
    );
  }
  const a = clip.answer;
  if (!a) return <Stage title="Listening for the grid's hum">Pulling the hum out of your recording and sliding it along the log. This takes a few seconds.</Stage>;
  if (a.verdict === "rejected") {
    const r = rejected(a);
    return (
      <div class="space-y-6">
        <Note tone="neutral" title={r.title}><p>{r.body}</p>{a.detail && <p class="text-sm text-muted">Details: {a.detail}</p>}</Note>
        <Another />
      </div>
    );
  }
  return a.verdict === "found" ? <Found clip={clip} a={a} /> : <NotFound clip={clip} a={a} />;
}

function Stage({ title, children }: { title: string; children: string }) {
  return (
    <section class={panelClass("framed", "md", "flex gap-4")} aria-busy="true">
      <span aria-hidden="true" class="mt-1 size-5 shrink-0 animate-spin rounded-full border-2 border-hum border-r-transparent motion-reduce:animate-none" />
      <div class="space-y-1">
        <h2 class="type-subheading">{title}</h2>
        <p class="text-ink-2">{children}</p>
      </div>
    </section>
  );
}

function Found({ clip, a }: { clip: Clip; a: Answer }) {
  return (
    <div class="space-y-10">
      <Verdict found>{sentence(a)}</Verdict>
      {a.chance_of_coincidence !== null && (
        <p class="text-ink-2">The chance that this match is a coincidence is <strong class="num text-ink">{odds(a.chance_of_coincidence)}</strong>.</p>
      )}
      {a.trace && <Match trace={a.trace} />}
      <CopyField label="Link to this result" value={`${location.origin}/c/${clip.id}`} />
      <Details clip={clip} a={a} />
      <Another />
    </div>
  );
}

function NotFound({ clip, a }: { clip: Clip; a: Answer }) {
  return (
    <div class="space-y-8">
      <Verdict found={false}>{sentence(a)}</Verdict>
      <div class="space-y-3 text-ink-2">
        {a.searched && <p>Sixty searched from {moment(a.searched.from_unix)} to {moment(a.searched.to_unix)}.</p>}
        <ul class="list-disc space-y-1 pl-5">
          <li>If it was made outside that time, check it again with a rough date.</li>
          <li>Recordings of three minutes or more, close to something plugged in, are found far more often.</li>
          <li>It only works for recordings made in the eastern US and Canada.</li>
        </ul>
        <p>This doesn't mean anything is wrong with the recording.</p>
      </div>
      <Another />
      <Details clip={clip} a={a} />
    </div>
  );
}

function Verdict({ found, children }: { found: boolean; children: string }) {
  return (
    <div class="animate-enter space-y-3">
      <p class={`ml-2 inline-flex lean items-center border px-3 py-1 ${found ? "border-match-line bg-match-soft text-match" : "border-neutral-line bg-neutral-soft text-neutral"}`}>
        <span class="lean-back spec inline-flex items-center gap-1.5 font-semibold"><Icon name={found ? "check" : "question"} size={18} />{found ? "Found" : "Can't tell"}</span>
      </p>
      <p class="text-xl leading-snug font-semibold tracking-[-0.005em] text-ink sm:text-2xl sm:leading-tight">{children}</p>
    </div>
  );
}

/** The evidence: the recording's hum drawn over the grid's, second by second. */
function Match({ trace }: { trace: NonNullable<Answer["trace"]> }) {
  const line = (mhz: (number | null)[]) => mhz.map((m, i) => ({ t: trace.start_unix + i, mhz: m }));
  return (
    <figure class="space-y-3">
      <figcaption class="space-y-1">
        <h2 class="type-subheading">How it matches</h2>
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
    <Disclosure title="Details">
      <Facts rows={rows} />
      <p class="mt-4 text-sm text-muted">The fingerprint (SHA-256) identifies the exact file that was checked. The file itself was deleted.</p>
    </Disclosure>
  );
}

const Another = () => <p class="pl-3"><LinkButton href="/#try">Check another recording</LinkButton></p>;
