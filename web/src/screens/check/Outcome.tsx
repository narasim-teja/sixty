/** What a check has come to, in words, at the foot of the stage: still looking, found, or why not. */
import type { ComponentChildren } from "preact";
import type { Answer, Clip } from "../../api.ts";
import { clock, day, zoneName } from "../../format/time.ts";
import { CopyField } from "../../ui/CopyField.tsx";
import { Icon } from "../../ui/Icon.tsx";
import { Note } from "../../ui/Note.tsx";
import { odds, rejected, sentence } from "./answers.ts";

export function Outcome({ clip, arriving = false, children }: {
  clip: Clip;
  /** The answer has just come: hold the words until the wedge is in. */
  arriving?: boolean;
  /** Where to go next, once it is over. */
  children: ComponentChildren;
}) {
  if (clip.status === "failed") {
    return (
      <div class="space-y-6">
        <Note tone="error" title="This check broke on our side" role="alert">It isn't anything about your recording. Please try it again.</Note>
        {children}
      </div>
    );
  }
  const a = clip.answer;
  if (!a) {
    const waiting = clip.status === "waiting";
    return (
      <div class="space-y-5" aria-busy="true">
        <div class="space-y-2">
          <h2 class="type-heading">{waiting ? "Waiting for the grid log" : "Listening for the grid's hum"}</h2>
          <p class="text-ink-2">
            {waiting
              ? "Your recording isn't in the log so far. If you made it just now, its minutes are still on their way, and Sixty looks again in a few minutes. You can close this page and come back to its link."
              : "Pulling the hum out of your recording and trying it against the log, second by second."}
          </p>
        </div>
        {waiting && <Link clip={clip} />}
      </div>
    );
  }
  return (
    <div class={`space-y-5 ${arriving ? "animate-enter motion-safe:[animation-delay:1500ms]" : ""}`}>
      <Words a={a} />
      {a.verdict === "found" && <Link clip={clip} />}
      {children}
    </div>
  );
}

function Words({ a }: { a: Answer }) {
  if (a.verdict === "rejected") {
    const r = rejected(a);
    return (
      <div class="space-y-2">
        <h2 class="type-heading">{r.title}</h2>
        <p class="text-ink-2">{r.body}</p>
        {a.detail && <p class="text-sm text-muted">Details: {a.detail}</p>}
      </div>
    );
  }
  if (a.verdict === "not_found" || a.start_unix === null) {
    return (
      <div class="space-y-3">
        <Tag found={false} />
        <h2 class="type-subheading">{sentence(a)}</h2>
        <p class="text-ink-2">This doesn't mean anything is wrong with the recording. Three minutes or more, close to something plugged in, is found far more often.</p>
      </div>
    );
  }
  const start = a.start_unix, give = a.uncertainty_s ?? 0;
  // To the second, the time only lacks its day; looser than that, the sentence says the range.
  return (
    <Found time={clock(start)} rest={give <= 1 ? `${zoneName(start)} on ${day(start)}${give ? ", give or take a second" : ""}` : sentence(a)}>
      {a.chance_of_coincidence !== null && (
        <p class="text-ink-2">The chance that it's a coincidence is <strong class="num whitespace-nowrap text-ink">{odds(a.chance_of_coincidence)}</strong>.</p>
      )}
    </Found>
  );
}

/** The time, large, and the rest of the sentence. */
export function Found({ time, rest, children }: { time: string; rest: string; children: ComponentChildren }) {
  return (
    <div class="space-y-3">
      <Tag found />
      <h2 class="space-y-1.5">
        <span class="type-figure block">{time}</span>
        <span class="type-subheading block">{rest}</span>
      </h2>
      {children}
    </div>
  );
}

function Tag({ found }: { found: boolean }) {
  return (
    <p class={`inline-flex items-center gap-1.5 rounded-sm px-2.5 py-1 text-sm font-semibold ${found ? "bg-gold text-on-gold" : "bg-surface-2 text-ink-2"}`}>
      <Icon name={found ? "check" : "question"} size={18} />{found ? "Found" : "Can't tell"}
    </p>
  );
}

const Link = ({ clip }: { clip: Clip }) => <CopyField label="Link to this result" value={`${location.origin}/c/${clip.id}`} />;
