/** What a check has come to, in words, at the foot of the stage: still looking, found, or why not. */
import type { ComponentChildren } from "preact";
import type { Answer, Clip } from "../../api.ts";
import { clock, day, zoneName } from "../../format/time.ts";
import { CopyField } from "../../ui/CopyField.tsx";
import { Icon } from "../../ui/Icon.tsx";
import { Note } from "../../ui/Note.tsx";
import { odds, rejected, sentence } from "./answers.ts";

export function Outcome({ clip, level = 3, arriving = false, children }: {
  clip: Clip;
  level?: 2 | 3;
  /** The answer has just come: hold the words until the wedge is in. */
  arriving?: boolean;
  /** Where to go next, once it is over. */
  children: ComponentChildren;
}) {
  const Heading = `h${level}` as const;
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
          <Heading class="type-heading">{waiting ? "Waiting for the grid log" : "Listening for the grid's hum"}</Heading>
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
      <Words a={a} Heading={Heading} />
      {a.verdict === "found" && <Link clip={clip} />}
      {children}
    </div>
  );
}

function Words({ a, Heading }: { a: Answer; Heading: "h2" | "h3" }) {
  if (a.verdict === "rejected") {
    const r = rejected(a);
    return (
      <div class="space-y-2">
        <Heading class="type-heading">{r.title}</Heading>
        <p class="text-ink-2">{r.body}</p>
        {a.detail && <p class="text-sm text-muted">Details: {a.detail}</p>}
      </div>
    );
  }
  if (a.verdict === "not_found" || a.start_unix === null) {
    return (
      <div class="space-y-3">
        <Tag found={false} />
        <Heading class="type-subheading">{sentence(a)}</Heading>
        <p class="text-ink-2">Nothing is wrong with the recording. Three minutes or more, close to something plugged in, is found far more often.</p>
      </div>
    );
  }
  return (
    <div class="space-y-3">
      <Tag found />
      <Heading class="space-y-2">
        <span class="type-title num block">{clock(a.start_unix)}</span>
        {/* To the second, the time above only lacks its day; looser than that, the sentence says the range. */}
        <span class="type-subheading block">{(a.uncertainty_s ?? 0) <= 1 ? `${zoneName(a.start_unix)} on ${day(a.start_unix)}${a.uncertainty_s ? ", give or take a second" : ""}` : sentence(a)}</span>
      </Heading>
      {a.chance_of_coincidence !== null && (
        <p class="text-ink-2">The chance that it's a coincidence is <strong class="num text-ink">{odds(a.chance_of_coincidence)}</strong>.</p>
      )}
    </div>
  );
}

function Tag({ found }: { found: boolean }) {
  return (
    <p class={`ml-2 inline-flex lean items-center border px-3 py-1 ${found ? "border-gold-deep bg-gold text-night" : "border-neutral-line bg-neutral-soft text-neutral"}`}>
      <span class="lean-back spec inline-flex items-center gap-1.5 font-semibold"><Icon name={found ? "check" : "question"} size={18} />{found ? "Found" : "Can't tell"}</span>
    </p>
  );
}

const Link = ({ clip }: { clip: Clip }) => <CopyField label="Link to this result" value={`${location.origin}/c/${clip.id}`} />;
