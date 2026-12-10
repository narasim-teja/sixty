/**
 * The trunk drawn flat: the same rings, the same notch, the same wedge. It stands in where there is no
 * WebGL, and explains the steps on the home page.
 */
import type { Step } from "./motion.ts";
import { GAP, INNER, OUTER } from "./shape.ts";
import { reliefOf, spanOf, type Track } from "./track.ts";

const R = 110, RINGS = 15;

export function Drawing({ grid, piece, step, trunk = true, class: cls }: {
  grid: Track;
  piece: Track | null;
  step: Step;
  /** False draws the wedge alone. */
  trunk?: boolean;
  class: string;
}) {
  const out = step === "seated" || step === "whole" ? 0 : 26;
  return (
    <svg viewBox="-104 -104 208 224" aria-hidden="true" class={cls}>
      {trunk && <Rings track={grid} span={spanOf(grid.values)} from={GAP} to={2 * Math.PI - GAP} ink="stroke-grid" />}
      {piece && (
        <g transform={`translate(0 ${out})`}>
          <Rings track={piece} span={spanOf((piece.kind === "hum" ? grid : piece).values)} from={-GAP} to={GAP} ink={step === "seated" ? "stroke-gold" : step === "whole" ? "stroke-grid" : "stroke-ink"} />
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
        return <path key={i} d={`M${at(from)}A${r} ${r} 0 ${to - from > Math.PI ? 1 : 0} 0 ${at(to)}`} stroke-width={(3 + level * 2.2).toFixed(2)} />;
      })}
    </g>
  );
}
