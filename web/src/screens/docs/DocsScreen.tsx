/** How it works, what the answer means, its limits, what happens to a recording, and the API. */
import type { ComponentChildren } from "preact";
import { getLog } from "../../api.ts";
import { useResource } from "../../app/useResource.ts";
import { clock, day, duration, zoneName } from "../../format/time.ts";
import { FoldRule } from "../../ui/FoldRule.tsx";
import { Icon } from "../../ui/Icon.tsx";

/** Where others reach the API (in development, this page itself goes through a proxy). */
const API = import.meta.env.VITE_PUBLIC_API as string;

const SECTIONS = [["how", "How it works"], ["sure", "How sure is it?"], ["limits", "Limits"], ["privacy", "Your recording"], ["api", "API"]] as const;

export function DocsScreen() {
  const [resource] = useResource(getLog);
  const log = resource.status === "ready" ? resource.value : null;
  const since = log?.start_unix ? `${day(log.start_unix)}, ${clock(log.start_unix, false)} ${zoneName(log.start_unix)}` : null;
  return (
    <article class="mx-auto max-w-column px-4 pt-12 pb-24 sm:px-6 sm:pt-16">
      <h1 class="type-title text-ink">How it works</h1>
      <nav aria-label="On this page" class="mt-6">
        <ul class="flex flex-wrap gap-x-5 gap-y-1">
          {SECTIONS.slice(1).map(([id, label]) => <li key={id}><a href={`/docs#${id}`} class="spec inline-flex min-h-11 items-center text-blue-deep">{label}</a></li>)}
        </ul>
      </nav>

      <div class="mt-6 space-y-4 text-ink-2">
        <p>
          The power grid runs at about 60 Hz, but its exact frequency wanders by thousandths of a hertz. The wander is the same everywhere
          on the same grid at the same moment, and it never repeats. Anything recorded near mains power picks it up as a faint hum.
        </p>
        <p>A recorder in Boston measures the US Eastern grid every second, day and night. That is the log.</p>
        <p>
          When you check a recording, Sixty pulls out its hum, one reading a second, and slides it along the log. A long enough recording
          fits one place and no other. That place is when it was made.
        </p>
        <p>
          Forensic labs have dated recordings this way for two decades. They call it Electric Network Frequency analysis:{" "}
          <a href="https://en.wikipedia.org/wiki/Electrical_network_frequency_analysis" target="_blank" rel="noopener">more on Wikipedia</a>.
        </p>
      </div>

      <Section id="sure" title="How sure is it?">
        <p>
          Any recording fits some part of a long log a little. So every answer comes with the chance that the match is a coincidence,
          measured by how well the same recording fits everywhere else in the log.
        </p>
        <p>Sixty only says "found" when that chance is below 1 in 1,000, the fit is close, and it fits one time only. Otherwise it says it can't tell.</p>
        <p>
          In tests on thousands of recordings searched where they could not have been made, it never gave a false "found". Most of those
          were made by the recorder itself; tests on phone recordings are still few, and more are under way.
        </p>
      </Section>

      <Section id="limits" title="Limits">
        <ul class="space-y-3">
          <Item lead="It needs hum.">Outdoors, or far from anything plugged in, there often is none. iPhone videos from the Camera app filter it out; Voice Memos keeps it.</Item>
          <Item lead="One grid.">{`The eastern US and Canada, except Québec and most of Texas.${since ? ` The log starts ${since}; nothing made before then can be dated.` : ""}`}</Item>
          <Item lead="Three minutes or more.">{`It takes ${log ? `${duration(log.clip.min_seconds)} to ${duration(log.clip.max_seconds)}` : "about 2 to 10 minutes"}, but short recordings often can't be told apart from a coincidence.`}</Item>
          <Item lead="Four days back.">For anything older, give a rough date when you upload it.</Item>
          <Item lead="It doesn't detect edits or AI.">It tells you when the hum was recorded, and nothing about what was said. Someone with their own log of the grid could fake the hum.</Item>
        </ul>
      </Section>

      <Section id="privacy" title="Your recording">
        <p>It is used for the check and deleted as soon as the check ends. Sixty keeps the result, the recording's hum readings and a fingerprint of the file, but not the audio or your IP address.</p>
        <p>Anyone with a result's link can open it. There is no list of results.</p>
      </Section>

      <Section id="api" title="API">
        <p>The same one this page uses. No key is needed, and the limits are the same.</p>
        <pre class="mono overflow-x-auto bg-surface p-4 text-code text-ink">{`curl --data-binary @clip.m4a ${API}/clips
curl ${API}/clips/ID`}</pre>
        <p>
          The first call returns an <code class="mono">id</code>. Ask for it until <code class="mono">status</code> is <code class="mono">done</code>, then read{" "}
          <code class="mono">answer</code>. To search another time, add <code class="mono">?from_unix=…&amp;to_unix=…</code> to the upload. The full
          reference is at <a href={`${API}/docs`} target="_blank" rel="noopener">{API.replace("https://", "")}/docs</a>.
        </p>
      </Section>
    </article>
  );
}

function Section({ id, title, children }: { id: string; title: string; children: ComponentChildren }) {
  return (
    <section id={id} aria-labelledby={`${id}-title`} class="mt-14 scroll-mt-8">
      <FoldRule at="22%" />
      <h2 id={`${id}-title`} class="type-heading mt-8 text-ink">{title}</h2>
      <div class="mt-4 space-y-4 text-ink-2">{children}</div>
    </section>
  );
}

function Item({ lead, children }: { lead: string; children: ComponentChildren }) {
  return (
    <li class="grid grid-cols-[1.25rem_minmax(0,1fr)] gap-3">
      <Icon name="wave" size={18} class="mt-1 text-blue" />
      <p><strong class="font-semibold text-ink">{lead}</strong> {children}</p>
    </li>
  );
}
