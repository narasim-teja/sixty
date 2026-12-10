/** What a check has come to, in words, at the foot of the stage: still looking, found, or why not. */
import type { ComponentChildren } from "preact";
import type { Answer, Clip } from "../../api.ts";
import { clock, longDay, zoneName } from "../../format/time.ts";
import { Note } from "../../ui/Note.tsx";
import { giveOrTake, notFound, odds, rejected } from "./answers.ts";

export function Outcome({ clip, arriving = false, page, children }: {
  clip: Clip;
  /** The answer has just come: hold the words until the wedge is in. */
  arriving?: boolean;
  /** The check's own page, when this isn't it: where to come back to if the answer takes a while. */
  page?: string;
  /** Where to go next, once it is over. */
  children?: ComponentChildren;
}) {
  if (clip.status === "failed") {
    return (
      <div class="space-y-6">
        <Note tone="error" title="That broke on our side" role="alert">Your recording is fine. Please try it again.</Note>
        {children}
      </div>
    );
  }
  const a = clip.answer;
  if (!a) {
    return (
      <div class="space-y-2" aria-busy="true">
        {clip.status === "waiting" ? (
          <>
            <h2 class="type-heading">Not in the log yet</h2>
            <p class="text-ink-2">
              If you just recorded this, its minutes are still on their way. Sixty will try again by itself every few minutes.
              {page ? <> Keep <a href={page} class="text-link">this link</a> and come back later.</> : " You can come back to this page later."}
            </p>
          </>
        ) : (
          <>
            <h2 class="type-heading">Looking for where it fits</h2>
            <p class="text-ink-2">This takes a few seconds.</p>
          </>
        )}
      </div>
    );
  }
  return (
    <div class={`space-y-6 ${arriving ? "animate-enter motion-safe:[animation-delay:1500ms]" : ""}`}>
      <Words a={a} />
      {children}
    </div>
  );
}

function Words({ a }: { a: Answer }) {
  if (a.verdict === "found" && a.start_unix !== null) {
    return (
      <Found at={a.start_unix} within={giveOrTake(a.uncertainty_s ?? 0)}>
        {a.chance_of_coincidence !== null && <>Odds of a coincidence: <span class="num whitespace-nowrap">{odds(a.chance_of_coincidence)}</span>.</>}
      </Found>
    );
  }
  const { title, body } = a.verdict === "rejected" ? rejected(a) : notFound(a);
  return (
    <div class="space-y-2">
      <h2 class="type-heading">{title}</h2>
      <p class="text-ink-2">{body}</p>
    </div>
  );
}

/** When it was recorded: the time, large, then the day. */
export function Found({ at, within, children }: { at: number; within?: string; children?: ComponentChildren }) {
  return (
    <div>
      <h2>
        <span class="block text-ink-2">Recorded at</span>
        <span class="type-figure mt-1 block">{clock(at)} <span class="text-lg tracking-normal text-ink-2">{zoneName(at)}</span></span>
        <span class="type-subheading mt-2 block">{longDay(at)}{within && `, ${within}`}</span>
      </h2>
      {children && <p class="mt-3 text-sm text-ink-2">{children}</p>}
    </div>
  );
}
