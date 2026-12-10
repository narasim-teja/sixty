/**
 * How it works, as one trunk that changes while the words scroll past it. It starts as a tree with
 * yearly rings, becomes the grid, gives up a slice (the example recording), and takes it back where it
 * fits. The labels point at real places on it: the tree's widest and narrowest ring, the example's
 * fastest and slowest second.
 */
import type { ComponentChildren } from "preact";
import { useEffect, useMemo, useRef, useState } from "preact/hooks";
import { hz } from "../../format/grid.ts";
import { clock, zoneName } from "../../format/time.ts";
import { LinkButton } from "../../ui/Button.tsx";
import type { Example } from "../check/tracks.ts";
import { Drawing } from "../check/trunk/Drawing.tsx";
import type { Step } from "../check/trunk/motion.ts";
import type { Touch } from "../check/trunk/scene.ts";
import { ringWidth } from "../check/trunk/shape.ts";
import { reliefOf, spanOf, type Track } from "../check/trunk/track.ts";
import { useScene } from "../check/trunk/useScene.ts";

interface Label {
  on: Touch["on"];
  along: number;
  /** Round from the notch, radians. */
  theta: number;
  /** Which way its line runs: up over the trunk, or down in front of it. */
  to: "above" | "below";
  text: string;
  note: string;
}

const CHAPTERS: { title: string; body: ComponentChildren }[] = [
  {
    title: "Trees are dated the same way.",
    body: "A tree adds a ring every year: wide in a wet year, narrow in a dry one. The order never repeats, so a plank from an old house can be matched to the exact years it grew.",
  },
  {
    title: "The power grid grows rings too.",
    body: "Mains power in North America runs at 60 hertz, give or take. It speeds up and slows down by tiny amounts all day, by the same amount everywhere on the grid. Sixty writes that down every second. Draw it like a tree and you get this.",
  },
  {
    title: "Your recording has a slice of it.",
    body: "Fridges, fans and chargers hum along with the grid, and microphones pick it up even when you don't hear it. Three minutes of audio holds three minutes of rings.",
  },
  {
    title: "The slice only fits in one place.",
    body: "Sixty tries it against every second of the last four days. Where the rings line up is when you pressed record.",
  },
];

/** How long the slice tries the notch before it drops. */
const TRY_MS = 1900;

export function Story({ example }: { example: Example | null }) {
  const [chapter, setChapter] = useState(0);
  const [fitted, setFitted] = useState(false);
  const words = useRef<HTMLOListElement>(null);

  // The chapter is whichever one crosses a line a little below the middle of the screen.
  useEffect(() => {
    const items = [...words.current!.children];
    const seen = new IntersectionObserver((entries) => {
      for (const e of entries) if (e.isIntersecting) setChapter(items.indexOf(e.target));
    }, { rootMargin: "-62% 0px -37% 0px" });
    items.forEach((el) => seen.observe(el));
    return () => seen.disconnect();
  }, []);
  useEffect(() => {
    setFitted(false);
    if (chapter !== 3) return;
    const timer = setTimeout(() => setFitted(true), TRY_MS);
    return () => clearTimeout(timer);
  }, [chapter]);

  const step: Step = chapter < 2 ? "whole" : chapter === 2 ? "held" : fitted ? "seated" : "searching";
  const labels = useMemo(() => (example ? labelsOf(example) : null), [example]);
  const shown = labels?.[chapter === 3 && !fitted ? 4 : chapter] ?? [];

  return (
    <section id="how" aria-label="How it works" class="mx-auto max-w-wide px-4 sm:px-6 lg:grid lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)] lg:gap-12">
      <div class="sticky top-0 z-10 -mx-4 h-[46svh] bg-bg sm:-mx-6 lg:mx-0 lg:h-dvh">
        {example && <Model example={example} tree={chapter === 0} step={step} labels={shown} />}
        {/* On a phone the words pass under the trunk: they fade out at its edge. */}
        <div aria-hidden="true" class="absolute inset-x-0 top-full h-8 bg-linear-to-b from-bg to-transparent lg:hidden" />
      </div>
      <ol ref={words} class="pb-[12svh] lg:pb-0">
        {CHAPTERS.map(({ title, body }, i) => (
          <li key={title} class="flex min-h-[54svh] flex-col justify-center lg:min-h-dvh">
            <h2 class="type-title">{title}</h2>
            <p class="mt-5 max-w-[34rem] text-ink-2 sm:text-lg">{body}</p>
            {i === 3 && <p class="mt-8"><LinkButton href="/#try" variant="primary" size="lg">Check a recording</LinkButton></p>}
          </li>
        ))}
      </ol>
    </section>
  );
}

/** What is pointed at in each chapter; the last entry is the moment before the slice fits. */
function labelsOf({ grid, hum, startUnix }: Example): Label[][] {
  // Among the outer rings, which are large enough to point at.
  const outer = Array.from({ length: 200 }, (_, i) => 0.5 + (i / 199) * 0.42);
  const best = (score: (along: number) => number) => outer.reduce((a, b) => (score(b) > score(a) ? b : a));
  const reading = (track: Track, along: number) => track.values[Math.round(along * (track.values.length - 1))] ?? 0;
  const fast = Array.from({ length: 200 }, (_, i) => 0.08 + (i / 199) * 0.86).reduce((a, b) => (reading(grid, b) > reading(grid, a) ? b : a));
  const slow = best((a) => -reading(grid, a));
  return [
    [
      { on: "trunk", along: best(ringWidth), theta: 2.5, to: "above", text: "Wide ring", note: "a wet year" },
      { on: "trunk", along: best((a) => -ringWidth(a)), theta: -2.4, to: "above", text: "Narrow ring", note: "a dry year" },
    ],
    [
      { on: "trunk", along: fast, theta: -2.3, to: "above", text: hz(reading(grid, fast)), note: "running fast" },
      { on: "trunk", along: slow, theta: 2.45, to: "above", text: hz(reading(grid, slow)), note: "running slow" },
    ],
    [{ on: "wedge", along: 0.72, theta: 0, to: "below", text: "A real phone recording", note: `${Math.round(hum.seconds / 60)} minutes of hum` }],
    [{ on: "wedge", along: 0.5, theta: 0, to: "below", text: `${clock(startUnix)} ${zoneName(startUnix)}`, note: "when it was recorded" }],
    [],
  ];
}

function Model({ example, tree, step, labels }: { example: Example; tree: boolean; step: Step; labels: Label[] }) {
  const box = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const tags = useRef<(HTMLDivElement | null)[]>([]);
  const { scene, failed } = useScene({
    box, canvas,
    framing: (w, h) => ({ x: 0.5, y: 0.53, zoom: Math.min(0.9, (w / h) * 1.06) }),
    onFrame: (scene) => labels.forEach(({ on, along, theta, to }, i) => {
      const el = tags.current[i], { clientWidth: w, clientHeight: h } = box.current!;
      if (!el) return;
      const at = scene.locate(on, along, theta);
      const end = to === "above" ? Math.max(58, h * 0.14) : Math.min(h - 58, h * 0.9);
      // The words stay inside the box, however near its edge their line is.
      const half = (el.querySelector("p")?.offsetWidth ?? 0) / 2 + 12;
      const words = Math.min(w - half, Math.max(half, at.x));
      el.style.transform = `translate(${at.x.toFixed(1)}px, ${at.y.toFixed(1)}px)`;
      el.style.setProperty("--reach", `${Math.abs(at.y - end).toFixed(1)}px`);
      el.style.setProperty("--aside", `${(words - at.x).toFixed(1)}px`);
    }),
  });
  useEffect(() => {
    if (!scene) return;
    const span = spanOf(example.grid.values);
    scene.setTree(tree);
    scene.setStep(step);
    scene.setTrunk(reliefOf(example.grid, span));
    scene.setWedge(reliefOf(example.hum, span));
  }, [scene, example]);
  useEffect(() => scene?.setTree(tree), [scene, tree]);
  useEffect(() => scene?.setStep(step), [scene, step]);

  return (
    <div ref={box} aria-hidden="true" class="absolute inset-0 overflow-hidden">
      <canvas ref={canvas} class={`size-full transition-opacity duration-700 ${scene ? "opacity-100" : "opacity-0"}`} />
      {failed && <Drawing grid={example.grid} piece={example.hum} step={step} class="absolute inset-0 size-full p-6" />}
      {scene && labels.map((l, i) => (
        <div key={l.text} ref={(el) => { tags.current[i] = el; }} class="absolute top-0 left-0">
          <Pointer label={l} />
        </div>
      ))}
    </div>
  );
}

/** A dot on the ring, a line out of it, and what it is at the line's end. */
function Pointer({ label: { to, text, note } }: { label: Label }) {
  const above = to === "above";
  return (
    <div class="animate-enter motion-safe:[animation-delay:700ms]">
      <span class={`absolute left-0 h-(--reach) w-px bg-ink/70 ${above ? "bottom-0" : "top-0"}`} />
      <span class="absolute -top-1 -left-1 size-2 rounded-full bg-ink outline-2 outline-bg" />
      <p class={`absolute left-(--aside) -translate-x-1/2 text-center text-sm whitespace-nowrap ${above ? "bottom-(--reach) pb-1.5" : "top-(--reach) pt-1.5"}`}>
        <span class="num block font-semibold text-ink">{text}</span>
        <span class="block text-ink-2">{note}</span>
      </p>
    </div>
  );
}
