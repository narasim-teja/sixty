/** How it works, in four steps drawn from the example's own readings. The long version is in the docs. */
import type { ComponentChildren } from "preact";
import type { Log } from "../../api.ts";
import { now } from "../../app/clock.ts";
import { monthDay, relative } from "../../format/time.ts";
import { LiveDot } from "../../ui/Bits.tsx";
import type { Example } from "../check/tracks.ts";
import { Drawing } from "../check/trunk/Drawing.tsx";

export function HowItWorks({ log, example }: { log: Log | null; example: Example | null }) {
  const drawing = "mx-auto h-full";
  const steps: { title: string; body: ComponentChildren; drawn: ComponentChildren }[] = [
    {
      title: "The grid, every second",
      body: <>A recorder in Boston logs its hum day and night. Each ring is a few seconds of it.</>,
      drawn: example && <Drawing grid={example.grid} piece={null} step="empty" class={drawing} />,
    },
    {
      title: "Your recording's hum",
      body: <>The same hum, pulled out of your recording, whatever else is on it.</>,
      drawn: example && <Drawing grid={example.grid} piece={example.hum} step="held" trunk={false} class={drawing} />,
    },
    {
      title: "One place fits",
      body: <>It is tried against every second of the log until the rings line up.</>,
      drawn: example && <Drawing grid={example.grid} piece={example.hum} step="searching" class={drawing} />,
    },
    {
      title: "The time it was made",
      body: <>Often to the second, with the odds that it's a coincidence.</>,
      drawn: example && <Drawing grid={example.grid} piece={example.hum} step="seated" class={drawing} />,
    },
  ];
  return (
    <section id="how" aria-labelledby="how-title" class="mx-auto max-w-wide px-4 pt-24 pb-28 sm:px-6 sm:pt-32">
      <h2 id="how-title" class="type-title max-w-[16ch]">Trees are dated the same way.</h2>
      <p class="mt-5 max-w-measure text-ink-2 sm:text-lg">
        Good and bad years leave wide and narrow rings, so a piece of old wood fits one place in the record and no other. The power grid leaves
        its own rings: its frequency drifts all day, the same everywhere on it, and never the same way twice.
      </p>
      <ol class="mt-16 grid gap-x-8 gap-y-14 sm:grid-cols-2 lg:grid-cols-4">
        {steps.map(({ title, body, drawn }) => (
          <li key={title}>
            <div class="h-52">{drawn}</div>
            <h3 class="type-subheading mt-7">{title}</h3>
            <p class="mt-1.5 text-ink-2">{body}</p>
          </li>
        ))}
      </ol>
      <div class="mt-16 flex flex-wrap items-center justify-between gap-x-8 gap-y-4 border-t border-line pt-6 text-sm text-ink-2">
        {log?.start_unix && log.end_unix ? (
          <p class="num flex items-center gap-3">
            <LiveDot live={!log.stale} />
            {log.stale ? "The log is running behind." : "Logging now."} Since {monthDay(log.start_unix)}, last reading {relative(log.end_unix, now.value)}.
          </p>
        ) : <span />}
        <a href="/docs" class="inline-flex min-h-11 items-center text-link">The full story, and its limits</a>
      </div>
    </section>
  );
}
