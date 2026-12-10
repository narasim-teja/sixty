/**
 * What is printed on the sheet: the grid's log across its length, a minute scale, and the clip
 * piece on its way to the one place it fits (match.ts). One 2D canvas, drawn for every frame of the
 * demonstration; the 3D sheet wears it as a texture, and without WebGL it is shown flat.
 */
import { clock } from "../../../format/time.ts";
import { runs, spanOf, type TracePoint } from "../../../ui/trace.ts";
import { misfit, readingAt, type Motion, type Piece } from "../match.ts";

export const PRINT_W = 2048;
export const PRINT_H = 1024;

/** The print's plot area, as fractions of the print: where the trace may run. */
export const PLOT = { left: 0.045, right: 0.955, top: 0.17, bottom: 0.83 } as const;

/** Colours read from the theme's tokens, once, so the print and the page never drift apart. */
export interface Inks {
  sheet: string; ink: string; ink2: string; muted: string; line: string; mountain: string;
  blue: string; gold: string; goldDeep: string; goldSoft: string;
}

/** A CSS colour (any syntax the browser knows, oklch included) as sRGB hex, which three.js can read. */
function srgb(css: string, probe: CanvasRenderingContext2D): string {
  probe.clearRect(0, 0, 1, 1);
  probe.fillStyle = css;
  probe.fillRect(0, 0, 1, 1);
  const [r, g, b] = probe.getImageData(0, 0, 1, 1).data;
  return `#${[r, g, b].map((c) => c!.toString(16).padStart(2, "0")).join("")}`;
}

export function readInks(el: Element = document.documentElement): Inks {
  const css = getComputedStyle(el);
  const probe = document.createElement("canvas").getContext("2d", { willReadFrequently: true })!;
  const v = (name: string) => {
    const value = css.getPropertyValue(`--color-${name}`).trim();
    if (!value) throw new Error(`theme token --color-${name} is missing`);
    return srgb(value, probe);
  };
  return {
    sheet: v("bg"), ink: v("ink"), ink2: v("ink-2"), muted: v("muted"), line: v("line"), mountain: v("mountain"),
    blue: v("blue"), gold: v("gold"), goldDeep: v("gold-deep"), goldSoft: v("gold-soft"),
  };
}

export interface PrintScale {
  x: (index: number) => number;
  y: (mhz: number) => number;
  span: number;
}

export function scaleOf(points: TracePoint[]): PrintScale {
  const span = spanOf(points);
  const n = Math.max(1, points.length - 1);
  const x0 = PLOT.left * PRINT_W, x1 = PLOT.right * PRINT_W;
  const mid = ((PLOT.top + PLOT.bottom) / 2) * PRINT_H;
  const half = ((PLOT.bottom - PLOT.top) / 2) * PRINT_H;
  return { x: (i) => x0 + (i / n) * (x1 - x0), y: (m) => mid - (m / span) * half, span };
}

/** Index runs where `ok(i)` holds, for drawing a line or a fill that breaks across gaps. */
function spans(n: number, ok: (i: number) => boolean): [number, number][] {
  const out: [number, number][] = [];
  let from = -1;
  for (let i = 0; i <= n; i++) {
    if (i < n && ok(i)) { if (from < 0) from = i; }
    else if (from >= 0) { out.push([from, i - 1]); from = -1; }
  }
  return out;
}

/** `title`: what the sheet carries, printed along its top edge. */
export function drawPrint(ctx: CanvasRenderingContext2D, points: TracePoint[], piece: Piece | null, m: Motion, inks: Inks, title: string): void {
  const W = PRINT_W, H = PRINT_H;
  const { x, y, span } = scaleOf(points);
  ctx.save();
  ctx.fillStyle = inks.sheet;
  ctx.fillRect(0, 0, W, H);

  // Scale: the +span and -span rules, 60 Hz dashed, and minute ticks (every minute on a short log).
  ctx.lineWidth = 2;
  ctx.strokeStyle = inks.line;
  for (const v of [span, -span]) line(ctx, PLOT.left * W, y(v), PLOT.right * W, y(v));
  ctx.setLineDash([10, 14]);
  ctx.strokeStyle = inks.mountain;
  line(ctx, PLOT.left * W, y(0), PLOT.right * W, y(0));
  ctx.setLineDash([]);
  ctx.font = `500 26px "Martian Mono Variable", ui-monospace, monospace`;
  ctx.fillStyle = inks.muted;
  ctx.textBaseline = "alphabetic";
  ctx.fillText(`+${span} MHZ`, PLOT.left * W, y(span) - 16);
  ctx.fillText(`−${span} MHZ`, PLOT.left * W, y(-span) + 40);
  ctx.fillText("60.000 HZ", PLOT.left * W, y(0) - 16);
  const every = (points.at(-1)?.t ?? 0) - (points[0]?.t ?? 0) <= 600 ? 60 : 300;
  points.forEach((p, i) => {
    if (p.t % every !== 0) return;
    ctx.strokeStyle = inks.mountain;
    line(ctx, x(i), PLOT.bottom * H + 22, x(i), PLOT.bottom * H + 44);
    ctx.textAlign = "center";
    ctx.fillText(clock(p.t, false).replace(/\s?[AP]M$/i, ""), x(i), PLOT.bottom * H + 84);
    ctx.textAlign = "left";
  });
  ctx.fillStyle = inks.ink2;
  ctx.font = `600 30px "Martian Mono Variable", ui-monospace, monospace`;
  ctx.fillText(title.toUpperCase(), PLOT.left * W, 0.09 * H);

  // The piece's window and the gap between it and the trace, under the trace.
  if (piece && m.shown > 0) {
    const left = x(m.at), right = x(m.at + piece.values.length - 1);
    ctx.globalAlpha = m.shown;
    ctx.fillStyle = inks.goldSoft;
    ctx.fillRect(left, PLOT.top * H - 18, right - left, (PLOT.bottom - PLOT.top) * H + 36);
    ctx.globalAlpha = m.shown * m.locked * 0.3;
    ctx.fillStyle = inks.gold;
    ctx.fillRect(left, PLOT.top * H - 18, right - left, (PLOT.bottom - PLOT.top) * H + 36);
    ctx.globalAlpha = 1;
    const under = piece.values.map((_, i) => readingAt(points, m.at + i));
    if (m.locked < 1) {
      ctx.globalAlpha = 0.16 * m.shown * (1 - m.locked);
      ctx.fillStyle = inks.ink;
      for (const [a, b] of spans(under.length, (i) => under[i] !== null && piece.values[i] !== null)) {
        ctx.beginPath();
        for (let i = a; i <= b; i++) (i > a ? ctx.lineTo : ctx.moveTo).call(ctx, x(m.at + i), y(piece.values[i]!));
        for (let i = b; i >= a; i--) ctx.lineTo(x(m.at + i), y(under[i]!));
        ctx.closePath();
        ctx.fill();
      }
      ctx.globalAlpha = 1;
    }
  }

  // The trace: valley blue, broken where a reading is missing.
  ctx.lineJoin = "round";
  ctx.lineCap = "round";
  ctx.strokeStyle = inks.blue;
  ctx.lineWidth = 7;
  const index = new Map(points.map((p, i) => [p, i]));
  for (const run of runs(points)) {
    ctx.beginPath();
    run.forEach((p, k) => (k ? ctx.lineTo : ctx.moveTo).call(ctx, x(index.get(p)!), y(p.mhz!)));
    ctx.stroke();
  }

  // The piece's own line: haloed ink while it searches, a finer ink once it sits on the log.
  if (piece && m.shown > 0) {
    const path = () => {
      ctx.beginPath();
      for (const [a, b] of spans(piece.values.length, (i) => piece.values[i] !== null)) {
        for (let i = a; i <= b; i++) (i > a ? ctx.lineTo : ctx.moveTo).call(ctx, x(m.at + i), y(piece.values[i]!));
      }
    };
    ctx.globalAlpha = m.shown * (1 - m.locked);
    path();
    ctx.strokeStyle = inks.sheet;
    ctx.lineWidth = 20;
    ctx.stroke();
    ctx.strokeStyle = inks.ink;
    ctx.lineWidth = 9;
    ctx.stroke();
    ctx.globalAlpha = m.shown * m.locked;
    path();
    ctx.strokeStyle = inks.ink;
    ctx.lineWidth = 6;
    ctx.stroke();
    ctx.globalAlpha = 1;
  }

  // The live end.
  let last = points.length - 1;
  while (last >= 0 && points[last]!.mhz === null) last--;
  if (last >= 0) {
    ctx.beginPath();
    ctx.arc(x(last), y(points[last]!.mhz!), 14, 0, Math.PI * 2);
    ctx.fillStyle = inks.blue;
    ctx.fill();
  }
  ctx.restore();
}

function line(ctx: CanvasRenderingContext2D, x0: number, y0: number, x1: number, y1: number) {
  ctx.beginPath();
  ctx.moveTo(x0, y0);
  ctx.lineTo(x1, y1);
  ctx.stroke();
}

/** The misfit of the piece at its current place, mHz, for the label that rides with it. */
export function offBy(points: TracePoint[], piece: Piece, m: Motion): number {
  return Math.round(misfit(points, piece.values, m.at) ?? 0);
}
