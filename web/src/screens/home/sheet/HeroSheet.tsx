/**
 * The first viewport's demonstration: the sheet unfolds once with a stretch of the grid's log printed
 * on it, then a clip's hum keeps sliding along it and locking where it fits. The print is shown flat
 * at once; three.js loads on demand and folds it. One loop drives fold, print and label; it pauses off
 * screen, and with reduced motion one locked frame is drawn and held.
 */
import { useEffect, useRef, useState } from "preact/hooks";
import { clock } from "../../../format/time.ts";
import type { TracePoint } from "../../../ui/trace.ts";
import { LOCKED_AT, motionOf, type Motion, type Piece } from "../match.ts";
import { readInks } from "../../../ui/inks.ts";
import { drawPrint, offBy, PLOT, PRINT_H, PRINT_W, scaleOf } from "./print.ts";
import type { SheetScene } from "./scene.ts";

/** What the sheet shows: a log, the piece that finds its place on it, and where they are from. */
export interface SheetStory {
  points: TracePoint[];
  piece: Piece | null;
  /** Printed along the sheet's top edge. */
  title: string;
  /** Seconds between the recording's start and the piece's first reading: times shown are the recording's start. */
  leadInS: number;
}

/** Fold angles, radians: the closed packet and the open sheet. */
const PACKET = 1.48;
const OPEN = 0.34;
const BREATH = 0.025;

const reducedMotion = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

export function HeroSheet({ story, class: cls = "" }: { story: SheetStory; class?: string }) {
  const host = useRef<HTMLDivElement>(null);
  const gl = useRef<HTMLCanvasElement>(null);
  const flat = useRef<HTMLCanvasElement>(null);
  const tag = useRef<HTMLDivElement>(null);
  const scene = useRef<SheetScene | null>(null);
  const [mode, setMode] = useState<"flat" | "fold">("flat");

  // Fold the print in 3D once three.js has loaded; without WebGL the flat print stays.
  useEffect(() => {
    let live = true;
    import("./scene.ts")
      .then(({ createSheetScene }) => {
        if (!live || !gl.current || !flat.current) return;
        scene.current = createSheetScene(gl.current, flat.current, readInks());
        setMode("fold");
      })
      .catch(() => { /* no WebGL here: the flat print is the demonstration */ });
    return () => {
      live = false;
      scene.current?.dispose();
      scene.current = null;
    };
  }, []);

  useEffect(() => {
    const el = host.current, print = flat.current;
    if (!el || !print) return;
    const ctx = print.getContext("2d");
    if (!ctx) return;
    const inks = readInks();
    const still = reducedMotion();
    const began = performance.now();
    const tilt = { x: 0, y: 0 }, aim = { x: 0, y: 0 };
    let visible = true, frame = 0, drawn = "";

    const size = () => scene.current?.resize(el.clientWidth, el.clientHeight);
    size();
    const ro = new ResizeObserver(size);
    ro.observe(el);
    const io = new IntersectionObserver(([e]) => { visible = !!e?.isIntersecting; });
    io.observe(el);
    const onPointer = (e: PointerEvent) => {
      const r = el.getBoundingClientRect();
      aim.x = ((e.clientX - r.left) / r.width - 0.5) * 2;
      aim.y = ((e.clientY - r.top) / r.height - 0.5) * 2;
    };
    el.addEventListener("pointermove", onPointer);

    const tick = (now: number) => {
      if (visible && !document.hidden) {
        const m = motionOf(story.piece, still ? LOCKED_AT : now - began);
        // Redraw the print only when what is on it moved; the hold costs nothing.
        const key = `${m.at.toFixed(2)}|${m.shown.toFixed(2)}|${m.locked.toFixed(2)}`;
        const changed = key !== drawn;
        if (changed) {
          drawPrint(ctx, story.points, story.piece, m, inks, story.title);
          drawn = key;
        }
        tilt.x += (aim.x - tilt.x) * 0.06;
        tilt.y += (aim.y - tilt.y) * 0.06;
        const breathe = still ? 0 : Math.sin(now / 1900) * BREATH * m.deployed;
        scene.current?.frame(PACKET + (OPEN - PACKET) * m.deployed + breathe, tilt, changed);
        placeTag(tag.current, scene.current, el, story, m);
      }
      if (!still) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(frame);
      ro.disconnect();
      io.disconnect();
      el.removeEventListener("pointermove", onPointer);
    };
  }, [story, mode]);

  const { points, piece } = story;
  const t0 = points[0]?.t ?? 0, t1 = points.at(-1)?.t ?? t0;
  return (
    <figure class={`relative m-0 ${cls}`}>
      <div ref={host} class="absolute inset-0">
        <canvas ref={gl} aria-hidden="true" class={`absolute inset-0 size-full ${mode === "fold" ? "" : "hidden"}`} />
        <canvas
          ref={flat} width={PRINT_W} height={PRINT_H} aria-hidden="true"
          class={mode === "fold" ? "hidden" : "absolute inset-x-0 top-1/2 w-full -translate-y-1/2 border border-line"}
        />
        <div ref={tag} aria-hidden="true" class="pointer-events-none absolute top-0 left-0 opacity-0 transition-opacity duration-300" />
      </div>
      <figcaption class="sr-only">
        The log of the grid from {clock(t0, false)} to {clock(t1, false)}, printed on a folding sheet.
        {piece && ` A real recording's hum slides along it and locks at ${clock(timeAt(points, piece.start) - story.leadInS)}, when it was recorded.`}
      </figcaption>
    </figure>
  );
}

/** The log's time at a fractional index, extrapolated past either end (the piece starts off the sheet). */
function timeAt(points: TracePoint[], at: number): number {
  const t0 = points[0]?.t ?? 0;
  const step = points.length > 1 ? points[1]!.t - t0 : 1;
  return Math.round(t0 + at * step);
}

/** The data tag that rides above the piece: how far off it is while it slides, when it was once it fits. */
function placeTag(el: HTMLDivElement | null, scene: SheetScene | null, host: HTMLElement, story: SheetStory, m: Motion) {
  if (!el) return;
  const { points, piece } = story;
  if (!piece || m.shown <= 0) {
    el.style.opacity = "0";
    return;
  }
  const { x } = scaleOf(points);
  const u = x(m.at + (piece.values.length - 1) / 2) / PRINT_W;
  const v = 1 - PLOT.top + 0.06;
  const at = scene ? scene.locate(u, v) : { x: u * host.clientWidth, y: host.clientHeight / 2 - (host.clientWidth / 4) * (2 * v - 1) };
  const locked = m.locked > 0.5;
  const small = locked ? `Matched · ${piece.fitMhz.toFixed(1)} mHz apart` : `This clip · off by ${offBy(points, piece, m)} mHz`;
  const big = locked
    ? `Recorded ${clock(timeAt(points, piece.start) - story.leadInS)}`
    : `${clock(timeAt(points, m.at) - story.leadInS)}?`;
  const html = `<span class="spec ${locked ? "text-gold-ink" : "text-muted"}">${small}</span><span class="block text-lg font-semibold uppercase tracking-[0.04em] text-ink">${big}</span>`;
  if (el.dataset.html !== html) {
    el.innerHTML = `<div class="relative min-w-56 border border-blue bg-white/95 px-4 py-2.5 shadow-md"><span class="absolute top-0 right-0 size-4 bg-gold [clip-path:polygon(0_0,100%_0,100%_100%)]"></span>${html}</div>`;
    el.dataset.html = html;
  }
  // Keep the whole tag inside the sheet's box, however near an edge the piece is.
  const half = el.offsetWidth / 2, pad = 8;
  const left = Math.min(host.clientWidth - half - pad, Math.max(half + pad, at.x));
  const top = Math.max(el.offsetHeight + 14 + pad, at.y);
  el.style.opacity = String(m.shown);
  el.style.transform = `translate(${Math.round(left)}px, ${Math.round(top)}px) translate(-50%, calc(-100% - 14px))`;
}
