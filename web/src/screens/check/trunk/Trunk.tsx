/**
 * The trunk on the page: the canvas, and everything a hand can do to it. Run across the rings to read
 * each one (and hear it, with sound on); drag to turn it; with the keyboard, the arrows move along the
 * rings.
 */
import type { ComponentChildren } from "preact";
import { useEffect, useMemo, useRef, useState } from "preact/hooks";
import { now } from "../../../app/clock.ts";
import { hz } from "../../../format/grid.ts";
import { clock, countdown, day } from "../../../format/time.ts";
import { Button } from "../../../ui/Button.tsx";
import { Icon } from "../../../ui/Icon.tsx";
import { createNeedle, PITCH, SPEED, STRETCH, type Needle } from "../wander.ts";
import { Drawing } from "./Drawing.tsx";
import type { Step } from "./motion.ts";
import { reliefOf, spanOf, valueAt, type Track } from "./track.ts";
import { trunkScene, useScene } from "./useScene.ts";

const LARGE = "(min-width: 1024px)";

export function Trunk({ grid, piece, step, fill = 1, inviting = false, recordingSince = null, notch, class: cls = "" }: {
  /** What the trunk's rings are: the grid's log, or a found recording's own hum. Null until it has loaded. */
  grid: Track | null;
  /** What the wedge carries, or null while there is none. */
  piece: Track | null;
  step: Step;
  /** 0 to 1: how much of the recording has been sent. */
  fill?: number;
  inviting?: boolean;
  /** When the recorder started, to count its seconds while nothing else is going on. */
  recordingSince?: number | null;
  /** Set over the empty notch. */
  notch?: ComponentChildren;
  class?: string;
}) {
  const box = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const tag = useRef<HTMLDivElement>(null);
  const [reading, setReading] = useState<Reading | null>(null);
  const sweep = useRef<{ from: number } | null>(null);
  const [needle, setNeedle] = useState<Needle | null>(null);
  const read = useRef<(r: Reading | null) => void>(() => {});

  const { scene, failed } = useScene({
    load: trunkScene, box, canvas,
    // Beside the words on a wide screen; filling its own box on a narrow one.
    framing: (w, h) => matchMedia(LARGE).matches
      ? { x: 0.655, y: 0.555, zoom: Math.min(1, (w * 0.63) / h) }
      : { x: 0.5, y: 0.49, zoom: Math.min(1.15, (w / h) * 1.04) },
    onFrame: (scene, now) => {
      if (sweep.current) read.current({ on: "trunk", along: ((now - sweep.current.from) / 1000) * SPEED, sweeping: true });
      if (!tag.current) return;
      const at = scene.notch();
      tag.current.style.transform = `translate(${at.x.toFixed(1)}px, ${at.y.toFixed(1)}px) translate(-50%, -50%)`;
      tag.current.style.visibility = at.facing ? "visible" : "hidden";
    },
  });

  useEffect(() => {
    if (!scene || !grid) return;
    const span = spanOf(grid.values);
    scene.setTrunk(reliefOf(grid, span));
  }, [scene, grid]);
  useEffect(() => {
    scene?.setWedge(piece && reliefOf(piece, spanOf((piece.kind === "hum" && grid ? grid : piece).values)));
  }, [scene, piece, grid]);
  useEffect(() => scene?.setStep(step), [scene, step]);
  useEffect(() => scene?.setFill(fill), [scene, fill]);
  useEffect(() => scene?.setInvite(inviting), [scene, inviting]);

  // `read` is what every way of moving the needle calls: it lights the ring, says what it is, and sounds it.
  read.current = (r) => {
    if (r?.sweeping && grid) {
      const along = r.along / grid.seconds;
      r = along <= 1 ? { ...r, along } : null;
    }
    if (!r?.sweeping) sweep.current = null;
    scene?.setNeedle(r?.along ?? null);
    setReading(r);
    // A wedge that hasn't been checked has loudness, not a pitch.
    const track = r?.on === "wedge" && piece?.kind === "hum" ? piece : r?.on === "wedge" ? null : grid;
    needle?.at(r && track ? valueAt(track, r.along).value : null);
  };
  useEffect(() => () => needle?.close(), [needle]);
  useEffect(() => { read.current(null); }, [step, grid]);

  const toggleSound = () => {
    if (needle) {
      setNeedle(null);
      read.current(null);
      return;
    }
    setNeedle(createNeedle());
    sweep.current = { from: performance.now() };
  };

  const hand = useRef<{ x: number; y: number } | null>(null);
  const [holding, setHolding] = useState(false);
  const move = (e: PointerEvent) => {
    if (!scene) return;
    const b = box.current!.getBoundingClientRect();
    if (hand.current) {
      scene.turn(e.clientX - hand.current.x, e.pointerType === "mouse" ? e.clientY - hand.current.y : 0);
      hand.current = { x: e.clientX, y: e.clientY };
    }
    const touched = scene.touch(e.clientX - b.left, e.clientY - b.top);
    if (touched || !sweep.current) read.current(touched);
  };
  const release = () => { hand.current = null; setHolding(false); };
  const onKey = (e: KeyboardEvent) => {
    if (!grid) return;
    const by: Record<string, number> = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1, PageUp: 30, PageDown: -30, Home: -Infinity, End: Infinity };
    if (!(e.key in by)) return;
    e.preventDefault();
    const second = (reading?.along ?? 0.5) * grid.seconds + by[e.key]!;
    read.current({ on: "trunk", along: Math.min(1, Math.max(0, second / grid.seconds)) });
  };

  const said = useMemo(() => describe(reading, grid, piece, step === "seated"), [reading, grid, piece, step]);
  const counting = !said.big && step === "empty" && recordingSince !== null;
  return (
    <div class={cls}>
      <div
        ref={box} role="slider" tabIndex={0} aria-label={grid?.kind === "hum" ? "The rings of the recording's hum" : "The rings of the grid's log"}
        aria-valuemin={0} aria-valuemax={grid?.seconds ?? 0} aria-valuenow={Math.round((reading?.along ?? 0) * (grid?.seconds ?? 0))}
        aria-valuetext={said.big ? `${said.big}, ${said.small}` : said.small}
        class={`relative isolate h-[max(18rem,44svh)] touch-pan-y select-none lg:absolute lg:inset-0 lg:h-auto focus-visible:outline-offset-[-6px] ${holding ? "cursor-grabbing" : "cursor-grab"}`}
        onKeyDown={onKey}
        onBlur={() => read.current(null)}
        onPointerDown={(e) => {
          e.currentTarget.setPointerCapture(e.pointerId);
          hand.current = { x: e.clientX, y: e.clientY };
          setHolding(true);
          move(e);
        }}
        onPointerMove={move}
        onPointerUp={(e) => { release(); if (e.pointerType !== "mouse") read.current(null); }}
        onPointerCancel={() => { release(); read.current(null); }}
        onPointerLeave={() => { if (!sweep.current) read.current(null); }}
      >
        <canvas ref={canvas} aria-hidden="true" class={`relative -z-10 size-full transition-opacity duration-700 ${scene ? "opacity-100" : "opacity-0"}`} />
        {failed && grid && <Drawing grid={grid} piece={piece} step={step} class="absolute inset-0 size-full p-6 lg:top-36 lg:left-auto lg:h-[calc(100%-11rem)] lg:w-3/5" />}
      </div>
      {notch && step === "empty" && scene && <div ref={tag} class="absolute top-0 left-0">{notch}</div>}
      <div class="pointer-events-none flex min-h-16 items-start justify-between gap-4 px-4 sm:px-6 lg:absolute lg:top-10 lg:right-[max(0px,calc((100%-80rem)/2))] lg:flex-col lg:items-end lg:gap-1 lg:text-right">
        <p aria-hidden="true" class="min-w-0 lg:min-h-15">
          {counting && <Count since={recordingSince} />}
          {said.big && <span class="num block text-lg whitespace-nowrap text-ink lg:text-2xl lg:font-light">{said.big}</span>}
          <span class={`num text-sm text-ink-2 lg:ml-auto lg:block lg:max-w-60 ${counting ? "hidden" : "block"}`}>{said.small}</span>
        </p>
        {scene && grid && (
          <Button
            variant="quiet" size="sm" title={`The grid's hum, ${PITCH}× higher and its drift ${STRETCH}× wider, so it can be heard`}
            aria-pressed={needle !== null} onClick={toggleSound} class="pointer-events-auto -mr-3 shrink-0">
            <Icon name="wave" size={16} />{needle ? "Sound off" : "Hear the rings"}
          </Button>
        )}
      </div>
    </div>
  );
}

/** Every second of the grid recorded so far, going up as it is. */
function Count({ since }: { since: number }) {
  return (
    <>
      <span class="num block text-lg text-ink lg:text-2xl lg:font-light">{(now.value - since).toLocaleString()}</span>
      <span class="block text-sm text-ink-2">seconds of the grid, and counting</span>
    </>
  );
}

interface Reading { on: "trunk" | "wedge"; along: number; sweeping?: boolean }

/** What is under the needle, or with nothing under it, what the trunk is. */
function describe(r: Reading | null, grid: Track | null, piece: Track | null, seated: boolean): { big: string; small: string } {
  if (r?.on === "wedge" && piece && !seated) {
    return { big: countdown(r.along * piece.seconds), small: "into your recording" };
  }
  if (!grid || grid.startUnix === null) return { big: "", small: "" };
  const own = grid.kind === "hum";
  if (!r) return { big: "", small: own ? "These rings are the recording's own hum. Touch one." : seated ? "These rings are the minutes it was recorded in. Touch one." : `These rings are four minutes from ${day(grid.startUnix)}. Touch one.` };
  const { second, value } = valueAt(grid, r.along);
  const yours = seated && piece && !own ? valueAt(piece, r.along).value : null;
  const at = grid.startUnix + second;
  const its = value === null ? "no reading" : `${own ? "the recording's hum" : "the grid"} was at ${hz(value)}`;
  // The day comes first: these rings are never now, and a bare time would read as if they were.
  return { big: clock(at), small: `${day(at)}: ${its}${yours === null ? "" : `, your recording at ${hz(yours)}`}` };
}
