/** The two hums as a plain chart, where there is no 3D. */
import { useEffect, useRef, useState } from "preact/hooks";
import { clock, zoneName } from "../../../format/time.ts";
import { runs } from "../../../ui/trace.ts";
import { spanOf, type Track } from "../../check/trunk/track.ts";

/** The two hums over the same three minutes, drawn when they come into view: the grid's, then the recording's. */
export function Overlay({ grid, hum }: { grid: Track; hum: Track }) {
  const box = useRef<HTMLElement>(null);
  const [drawn, setDrawn] = useState(false);
  useEffect(() => {
    const seen = new IntersectionObserver(([e]) => {
      if (!e?.isIntersecting) return;
      setDrawn(true);
      seen.disconnect();
    }, { threshold: 0.5 });
    seen.observe(box.current!);
    return () => seen.disconnect();
  }, []);

  const { mid, half } = spanOf(grid.values);
  const path = (track: Track) => runs(Array.from(track.values, (mhz, t) => ({ t, mhz })))
    .map((run) => run.map((p, i) => `${i ? "L" : "M"}${((p.t / grid.seconds) * 1000).toFixed(1)} ${(100 - ((p.mhz! - mid) / half) * 88).toFixed(1)}`).join("")).join("");
  const line = (cls: string) => (
    `absolute inset-0 size-full transition-[clip-path] duration-[1600ms] ease-in-out ${cls} ` + (drawn ? "[clip-path:inset(0_0_0_0)]" : "[clip-path:inset(0_100%_0_0)]")
  );
  const svg = { viewBox: "0 0 1000 200", preserveAspectRatio: "none", fill: "none", "aria-hidden": "true" } as const;
  const start = grid.startUnix!;
  return (
    <figure ref={box} class="mx-auto max-w-wide px-4 sm:px-6">
      <div role="img" aria-label="The fan recording's hum follows the grid's, second by second, for three minutes." class="relative h-44 sm:h-60">
        <svg {...svg} class={line("stroke-grid")}><path d={path(grid)} stroke-width="9" stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke" /></svg>
        <svg {...svg} class={line("stroke-ink delay-[1300ms]")}><path d={path(hum)} stroke-width="2" stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke" /></svg>
      </div>
      <figcaption class="num mt-5 flex flex-wrap justify-between gap-x-8 gap-y-2 border-t border-line pt-4 text-sm text-ink-2">
        <span class="flex flex-wrap gap-x-6 gap-y-1">
          <span class="flex items-center gap-2"><span aria-hidden="true" class="h-2 w-6 rounded-full bg-grid" />The grid's hum</span>
          <span class="flex items-center gap-2"><span aria-hidden="true" class="h-0.5 w-6 bg-ink" />The fan recording's</span>
        </span>
        <span>{clock(start)} to {clock(start + grid.seconds)} {zoneName(start)}</span>
      </figcaption>
    </figure>
  );
}
