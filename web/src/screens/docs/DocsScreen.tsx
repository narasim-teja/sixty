/** How it works, how to make a recording that can be dated, what the answer means, its limits, and what happens to a recording. */
import type { ComponentChildren } from "preact";
import type { Log } from "../../api.ts";
import { clock, day, duration, zoneName } from "../../format/time.ts";
import { LinkButton } from "../../ui/Button.tsx";
import { Icon } from "../../ui/Icon.tsx";

const SECTIONS = [["record", "Make one that works"], ["sure", "How sure is it?"], ["limits", "Limits"], ["privacy", "Your recording"]] as const;

export function DocsScreen({ log }: { log: Log | null }) {
  const since = log?.start_unix ? `${day(log.start_unix)}, ${clock(log.start_unix, false)} ${zoneName(log.start_unix)}` : null;
  return (
    <article class="mx-auto max-w-column px-4 pt-12 pb-24 sm:px-6 sm:pt-16">
      <h1 class="type-title text-ink">How it works</h1>
      <nav aria-label="On this page" class="mt-6">
        <ul class="flex flex-wrap gap-x-5 gap-y-1">
          {SECTIONS.map(([id, label]) => <li key={id}><a href={`/docs#${id}`} class="inline-flex min-h-11 items-center text-sm text-link">{label}</a></li>)}
        </ul>
      </nav>

      <div class="mt-6 space-y-4 text-ink-2">
        <p>
          The power grid runs at about 60 Hz, but its exact frequency wanders by a few hundredths of a hertz. The wander is the same everywhere
          on the same grid at the same moment, and over a few minutes its pattern is as good as unique. Recordings made near mains power
          often pick it up as a faint hum.
        </p>
        <p>A recorder in Boston measures the US Eastern grid every second, day and night. That is the log.</p>
        <p>
          When you check a recording, Sixty pulls out its hum, one reading a second, and slides it along the log. A long enough recording
          fits one place and no other. That place is when it was made.
        </p>
        <p>Only the hum decides. Sixty never uses the file's name, its date or anything else written in it.</p>
        <p>
          Forensic labs have dated recordings this way for two decades. They call it Electric Network Frequency analysis:{" "}
          <a href="https://en.wikipedia.org/wiki/Electrical_network_frequency_analysis" target="_blank" rel="noopener">more on Wikipedia</a>.
        </p>
      </div>

      <Section id="record" title="Make a recording that works">
        <ul class="space-y-3">
          <Item lead="Use Voice Memos on an iPhone.">None of the Camera app videos we tried had enough hum to date.</Item>
          <Item lead="Get close to a motor.">Put the phone right next to a running fan, or low down behind a running fridge. On top of the fridge was too far away when we tried it.</Item>
          <Item lead="Record for three minutes or more.">Five is better. A movie playing in the background was fine when we tried it.</Item>
        </ul>
      </Section>

      <Section id="sure" title="How sure is it?">
        <p>
          Any recording fits some part of a long log a little. So every answer comes with the chance that the match is a coincidence,
          measured by how well the same recording fits everywhere else in the log.
        </p>
        <p>Sixty only gives a time when that chance is below 1 in 1,000, the fit is close, and it fits one time only. Otherwise it says it can't tell.</p>
        <p>
          We tested it by searching for 266 recordings in stretches of the log where they could not have been made. In about 4,400 searches it
          never gave a time. Only 9 of those recordings came from phones, and the rest from the recorder itself.
        </p>
        <p>
          For those 9, the odds came out two to five times better than they should have. Until we have tested more phones, treat the odds on a
          phone recording as a rough guide.
        </p>
      </Section>

      <Section id="limits" title="Limits">
        <ul class="space-y-3">
          <Item lead="It needs hum.">Outdoors, or far from anything plugged in, there often is none.</Item>
          <Item lead="One grid.">{`The eastern US and Canada, except Québec and most of Texas.${since ? ` The log starts ${since}; nothing made before then can be dated.` : ""}`}</Item>
          <Item lead="Three minutes or more.">{`It takes ${log ? `${duration(log.clip.min_seconds)} to ${duration(log.clip.max_seconds)}` : "about 2 to 10 minutes"}, but short recordings often can't be told apart from a coincidence.`}</Item>
          <Item lead="Two weeks back.">Sixty searches everything in the log from the two weeks before you upload, and can't date anything older.</Item>
          <Item lead="It doesn't detect edits or AI.">It tells you when the hum was recorded, and nothing about what was said. Someone with their own log of the grid could fake the hum.</Item>
        </ul>
      </Section>

      <Section id="privacy" title="Your recording">
        <p>It is used for the check and deleted as soon as the check ends. Sixty keeps the result, the recording's hum readings and a fingerprint of the file, but not the audio or your IP address.</p>
        <p>Anyone with a result's link can open it. There is no list of results.</p>
      </Section>

      <p class="mt-14 border-t border-line pt-8"><LinkButton href="/#try" variant="primary" size="lg">Check a recording</LinkButton></p>
    </article>
  );
}

function Section({ id, title, children }: { id: string; title: string; children: ComponentChildren }) {
  return (
    <section id={id} aria-labelledby={`${id}-title`} class="mt-14 scroll-mt-8">
      <h2 id={`${id}-title`} class="type-heading border-t border-line pt-8 text-ink">{title}</h2>
      <div class="mt-4 space-y-4 text-ink-2">{children}</div>
    </section>
  );
}

function Item({ lead, children }: { lead: string; children: ComponentChildren }) {
  return (
    <li class="grid grid-cols-[1.25rem_minmax(0,1fr)] gap-3">
      <Icon name="wave" size={18} class="mt-1 text-link" />
      <p><strong class="font-semibold text-ink">{lead}</strong> {children}</p>
    </li>
  );
}
