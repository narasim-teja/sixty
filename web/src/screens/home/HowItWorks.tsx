/** How it works, as one folded strip: four facets, one line each. The long version is in the docs. */
import { FoldRule } from "../../ui/FoldRule.tsx";

export function HowItWorks() {
  return (
    <section id="how" aria-labelledby="how-title">
      <FoldRule at="30%" />
      <div class="mx-auto max-w-wide px-4 pt-20 pb-20 sm:px-6 sm:pt-28 sm:pb-24">
      <div class="flex flex-wrap items-end justify-between gap-x-8 gap-y-3">
        <h2 id="how-title" class="type-title text-ink">How it works</h2>
        <a href="/docs" class="spec text-blue-deep">The full story</a>
      </div>
      {/* One strip, four facets: alternate facets take the shade a fold would give them. */}
      <ol class="chamfer mt-10 grid overflow-hidden border border-line sm:grid-cols-2 lg:grid-cols-4">
        {STEPS.map((step, i) => (
          <li key={step.id} class={`relative px-5 pt-5 pb-7 ${i % 2 ? "bg-surface" : "bg-white"} ${FACET_EDGE[i]}`}>
            <div class="relative">
              <span class="spec absolute top-0 left-0 text-micro text-blue-deep">M-{String(i + 1).padStart(2, "0")}</span>
              <Drawing kind={step.id} />
            </div>
            {step.id === "time" && (
              <span aria-hidden="true" class="absolute top-0 right-0 size-4 bg-gold [clip-path:polygon(0_0,100%_0,100%_100%)]" />
            )}
            <h3 class="mt-5 text-lg font-semibold tracking-[0.02em] text-ink uppercase">{step.title}</h3>
            <p class="mt-2 text-ink-2">{step.body}</p>
          </li>
        ))}
      </ol>
      </div>
    </section>
  );
}

type StepId = "grid" | "clip" | "match" | "time";

/** The creases between facets: stacked on phones, two by two on tablets, one row on desktop. */
const FACET_EDGE = [
  "",
  "border-t border-line sm:border-t-0 sm:border-l",
  "border-t border-line lg:border-t-0 lg:border-l",
  "border-t border-line sm:border-l lg:border-t-0",
];

const STEPS: { id: StepId; title: string; body: string }[] = [
  { id: "grid", title: "The grid, every second", body: "A recorder in Boston logs its hum day and night." },
  { id: "clip", title: "Your recording's hum", body: "The same hum, pulled out of your clip." },
  { id: "match", title: "One place fits", body: "It slides along the log until the shapes agree." },
  { id: "time", title: "The time it was made", body: "To the second, with the odds it's a coincidence." },
];

/** Each step drawn in the sheet's line language: blue for the grid, ink for the clip, gold for the answer. */
function Drawing({ kind }: { kind: StepId }) {
  const wave = "M6 40c6 0 7-14 13-14s8 22 14 22 7-18 13-18 8 12 14 12 7-8 13-8 8 10 14 10 7-6 13-6 8 4 14 4";
  return (
    <svg viewBox="0 0 140 72" aria-hidden="true" class="h-[4.5rem] w-full">
      {kind === "grid" && (
        <>
          {[14, 30, 46].map((yy) => (
            <path key={yy} d={`M4 ${yy} l10 -6 l10 6 l10 -6 l10 6 l10 -6 l10 6 l10 -6 l10 6 l10 -6 l10 6 l10 -6 l10 6 l10 -6`} fill="none" class="stroke-mountain" stroke-width="1" />
          ))}
          <path d={wave} fill="none" class="stroke-blue" stroke-width="2.2" stroke-linecap="round" transform="translate(0 6)" />
        </>
      )}
      {kind === "clip" && (
        <>
          <path d="M18 8h116l-14 56H4z" fill="none" class="stroke-line-strong" stroke-width="1" />
          <path d={wave} fill="none" class="stroke-ink" stroke-width="2.2" stroke-linecap="round" transform="translate(4 -4) scale(0.92 1)" />
        </>
      )}
      {kind === "match" && (
        <>
          <rect x="52" y="8" width="44" height="56" class="fill-gold-soft" />
          <path d={wave} fill="none" class="stroke-blue" stroke-width="2.2" stroke-linecap="round" />
          <path d="M53 34c6 0 7 10 13 10s7-14 13-14 8 8 14 8" fill="none" class="stroke-ink" stroke-width="2.4" stroke-linecap="round" transform="translate(0 2)" />
        </>
      )}
      {kind === "time" && (
        <>
          <path d="M44 6h70l-18 60H26z" class="fill-gold stroke-gold-deep" stroke-width="1" />
          <path d="M44 42l7-14 6 18 7-18 6 18 7-14" fill="none" class="stroke-ink" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" />
          <path d="M60 18h36M56 56h24" class="stroke-gold-deep" stroke-width="1.5" />
        </>
      )}
    </svg>
  );
}

