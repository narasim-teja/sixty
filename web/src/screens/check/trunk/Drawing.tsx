/** The trunk drawn flat, for a browser without WebGL: the same rings, the same notch, the same wedge. */
import type { Step } from "./motion.ts";
import { GAP, INNER, OUTER } from "./shape.ts";
import { reliefOf, spanOf, type Track } from "./track.ts";

const R = 100, RINGS = 46;

export function Drawing({ grid, piece, step }: { grid: Track | null; piece: Track | null; step: Step }) {
  if (!grid) return null;
  const out = step === "seated" ? 0 : 26;
  return (
    <svg viewBox="-130 -130 260 290" aria-hidden="true" class="absolute inset-0 size-full p-6 lg:left-auto lg:w-2/3">
      <Rings track={grid} span={spanOf(grid.values)} from={GAP} to={2 * Math.PI - GAP} ink="stroke-blue-deep" />
      {piece && (
        <g transform={`translate(0 ${out})`}>
          <Rings track={piece} span={spanOf((piece.kind === "hum" ? grid : piece).values)} from={-GAP} to={GAP} ink={step === "seated" ? "stroke-gold" : "stroke-ink"} />
        </g>
      )}
    </svg>
  );
}

/** The higher the reading, the heavier its ring. */
function Rings({ track, span, from, to, ink }: { track: Track; span: ReturnType<typeof spanOf>; from: number; to: number; ink: string }) {
  const { levels } = reliefOf(track, span);
  return (
    <g fill="none" class={ink}>
      {Array.from({ length: RINGS }, (_, i) => {
        const along = i / (RINGS - 1), r = R * (INNER + along * (OUTER - INNER));
        const at = (a: number) => `${(Math.sin(a) * r).toFixed(2)} ${(Math.cos(a) * r).toFixed(2)}`;
        const level = levels[Math.round(along * (levels.length - 1))] ?? 0;
        return <path key={i} d={`M${at(from)}A${r} ${r} 0 ${to - from > Math.PI ? 1 : 0} 0 ${at(to)}`} stroke-width={(0.9 + level * 0.65).toFixed(2)} />;
      })}
    </g>
  );
}
