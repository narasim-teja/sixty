/**
 * The first viewport: the claim, one sentence, the action, and how fresh the log is; beside it the
 * folding sheet, where a real clip's hum finds its place on the grid's log.
 */
import { useEffect, useMemo, useRef, useState } from "preact/hooks";
import type { Log } from "../../api.ts";
import { now } from "../../app/clock.ts";
import { useResource } from "../../app/useResource.ts";
import { day, duration, monthDay, relative } from "../../format/time.ts";
import { Button, LinkButton } from "../../ui/Button.tsx";
import { Icon } from "../../ui/Icon.tsx";
import { LiveDot, Skeleton } from "../../ui/Bits.tsx";
import { PITCH, playWander, SPEED, STRETCH, type Playing } from "../check/wander.ts";
import { loadDemo, type Demo } from "../check/demo.ts";
import { HeroSheet, type SheetStory } from "./sheet/HeroSheet.tsx";

export function Hero({ log }: { log: Log | null }) {
  const [example] = useResource(loadDemo);
  const demo = example.status === "ready" ? example.value : null;
  const story = useMemo(() => demo && storyOf(demo), [demo]);

  return (
    <section aria-labelledby="claim" class="relative overflow-hidden">
      <div class="mx-auto max-w-wide px-4 sm:px-6 lg:flex lg:min-h-[calc(100dvh-4.25rem)] lg:items-center">
        <div class="flex flex-col py-10 sm:py-14 lg:w-1/2 lg:py-14">
          <h1 id="claim" class="type-display relative z-10 text-ink">
            <span class="block whitespace-nowrap">Your audio</span>
            <span class="block whitespace-nowrap">has a clock</span>
            <span class="block whitespace-nowrap">in it.</span>
          </h1>
          {/* On phones the sheet sits under the claim; from lg it leaves the flow and fills the right side. */}
          <div class="relative -mx-4 mt-4 h-[300px] sm:-mx-6 sm:h-[440px] lg:absolute lg:inset-y-0 lg:right-[-10%] lg:left-[47%] lg:m-0 lg:h-auto">
            {story ? <><HeroSheet story={story} class="size-full" /><Legend /></> : example.status === "loading" && <Skeleton class="absolute inset-8" />}
          </div>
          <div class="relative z-10">
            <p class="mt-4 max-w-[34ch] text-lg leading-relaxed text-ink-2 sm:text-xl sm:leading-relaxed lg:mt-7">
              Anything recorded near a plug catches the power grid's hum, and the hum never repeats. Sixty logs it every second, so it can tell you when your recording was made.
            </p>
            <div class="mt-9 flex flex-wrap items-center gap-x-5 gap-y-4 pl-3">
              <LinkButton href="/#try" variant="primary" size="lg">Check a recording</LinkButton>
              {demo && <Hear readings={demo.clip_mhz} />}
            </div>
            <Status log={log} />
          </div>
        </div>
      </div>
    </section>
  );
}

/** The clip on the log: it starts a third of its length early and slides into place. */
function storyOf(d: Demo): SheetStory {
  const start = d.start_unix + d.first_reading_s - d.log_start_unix;
  return {
    points: d.log_mhz.map((mhz, i) => ({ t: d.log_start_unix + i, mhz })),
    piece: { start, from: start - Math.round(d.clip_mhz.length / 3), values: d.clip_mhz, fitMhz: d.fit_mhz, runnerUpMhz: d.runner_up_mhz },
    title: `US Eastern grid · ${day(d.start_unix)} · 1 s`,
    leadInS: d.first_reading_s,
  };
}

/** The clip's hum made audible: pitched up and sped up, because 60 Hz drifting by thousandths can't be heard as is. */
function Hear({ readings }: { readings: (number | null)[] }) {
  const [playing, setPlaying] = useState(false);
  const sound = useRef<Playing | null>(null);
  useEffect(() => () => sound.current?.stop(), []);
  const hear = () => {
    sound.current?.stop();
    const s = playWander(readings);
    sound.current = s;
    setPlaying(true);
    void s.done.then(() => { if (sound.current === s) setPlaying(false); });
  };
  return (
    <Button variant="quiet" size="lg" onClick={hear} disabled={playing} title={`The clip's hum, ${PITCH}× higher and ${SPEED}× faster, its wander ${STRETCH}× wider`}>
      <Icon name="wave" size={16} />
      {playing ? "Playing its hum…" : "Hear its hum"}
    </Button>
  );
}

function Status({ log }: { log: Log | null }) {
  if (!log?.start_unix || !log.end_unix) return <div class="mt-12 h-16" />;
  const rows: [string, preact.ComponentChildren][] = [
    ["Grid log", log.stale ? <span class="text-warn">Running behind</span> : `Since ${monthDay(log.start_unix)}`],
    ["Logged so far", duration(log.end_unix - log.start_unix)],
    ["Last minute", relative(log.end_unix, now.value)],
  ];
  return (
    <dl class="mt-12 grid max-w-md grid-cols-[auto_auto] justify-start gap-x-10 gap-y-4 border-t border-line-strong pt-5 sm:grid-cols-[repeat(3,auto)]">
      {rows.map(([label, value], i) => (
        <div key={label} class="min-w-0">
          <dt class="spec flex items-center gap-2 text-micro text-muted">{i === 0 && <LiveDot live={!log.stale} />}{label}</dt>
          <dd class="num mt-1 font-semibold text-ink">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

/** The sheet's key: what each line and the gold strip are. */
function Legend() {
  return (
    <dl aria-hidden="true" class="pointer-events-none absolute bottom-[15%] left-[7%] hidden gap-x-5 gap-y-1.5 border border-line bg-bg/85 px-4 py-3 lg:grid lg:grid-cols-[1.5rem_auto]">
      {[["h-0.5 bg-blue", "The grid's log"], ["h-0.5 bg-ink", "The clip's hum"], ["h-2.5 bg-gold", "Where it fits"]].map(([mark, label]) => (
        <div key={label} class="contents">
          <dt class="flex items-center"><span class={`block w-full ${mark}`} /></dt>
          <dd class="spec text-nano text-ink-2">{label}</dd>
        </div>
      ))}
    </dl>
  );
}
