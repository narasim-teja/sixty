/**
 * The example recording lying on the grid's log, carved in wood, to slide along by hand. It drops flush
 * in one place only; anywhere else it rides on the ridges. Let go and it finds its way back.
 */
import { useEffect, useRef, useState } from "preact/hooks";
import { clock } from "../../../format/time.ts";
import type { Example } from "../../check/tracks.ts";
import { reliefOf, spanOf } from "../../check/trunk/track.ts";
import { useScene } from "../../check/trunk/useScene.ts";
import { Overlay } from "./Overlay.tsx";

const load = () => import("./scene.ts").then((m) => m.createSlabScene);
/** After it is let go, this long to look at the gap before it goes home. */
const LINGER_MS = 1400;

export function Slab({ example }: { example: Example }) {
  const box = useRef<HTMLDivElement>(null), canvas = useRef<HTMLCanvasElement>(null), tag = useRef<HTMLDivElement>(null);
  const home = example.hum.startUnix! - example.log.startUnix!;
  const far = example.log.seconds - example.hum.seconds;
  const [now, setNow] = useState({ offset: 0, fits: false });
  const [tried, setTried] = useState(false);
  const drag = useRef<{ x: number; from: number } | null>(null);
  const back = useRef(0);

  const { scene, failed } = useScene({
    load, box, canvas,
    framing: (w) => (w < 640 ? { x: 0.5, y: 0.56, zoom: 1.14 } : { x: 0.5, y: 0.53, zoom: 1.0 }),
    onFrame: (scene) => {
      const { offset, fits } = scene.state(), whole = Math.round(offset);
      setNow((was) => (was.offset === whole && was.fits === fits ? was : { offset: whole, fits }));
      const at = scene.tag();
      if (tag.current) tag.current.style.transform = `translate(${at.x.toFixed(1)}px, ${at.y.toFixed(1)}px)`;
    },
  });

  useEffect(() => {
    if (!scene) return;
    const span = spanOf(example.log.values);
    scene.carry(reliefOf(example.log, span).levels, reliefOf(example.hum, span).levels, home);
    // It starts at the near end, and slides home the first time it is seen.
    const seen = new IntersectionObserver(([e]) => {
      if (!e?.isIntersecting) return;
      seen.disconnect();
      back.current = window.setTimeout(() => scene.slideTo(home, false), 500);
    }, { threshold: 0.6 });
    seen.observe(box.current!);
    return () => { seen.disconnect(); clearTimeout(back.current); };
  }, [scene, example]);

  const goHome = () => { back.current = window.setTimeout(() => scene?.slideTo(home, false), LINGER_MS); };
  const letGo = () => {
    if (!drag.current) return;
    drag.current = null;
    goHome();
  };
  const onKey = (e: KeyboardEvent) => {
    const by: Record<string, number> = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1, PageUp: 10, PageDown: -10 };
    if (!scene || !(e.key in by)) return;
    e.preventDefault();
    clearTimeout(back.current);
    setTried(true);
    scene.slideTo(now.offset + by[e.key]!, true);
  };

  const start = example.startUnix + now.offset - home;
  if (failed) return <Overlay grid={example.grid} hum={example.hum} />;
  return (
    <div
      ref={box} role="slider" tabIndex={0} aria-label="Slide the recording along the grid's log"
      aria-valuemin={0} aria-valuemax={far} aria-valuenow={now.offset} aria-valuetext={`${clock(start)}, ${now.fits ? "fits" : "doesn't fit"}`}
      class="relative isolate h-[clamp(17rem,46vw,36rem)] cursor-grab touch-pan-y overflow-hidden select-none focus-visible:outline-offset-[-6px] active:cursor-grabbing"
      onKeyDown={onKey}
      onBlur={() => { if (!drag.current) goHome(); }}
      onPointerDown={(e) => {
        if (!scene) return;
        e.currentTarget.setPointerCapture(e.pointerId);
        clearTimeout(back.current);
        drag.current = { x: e.clientX, from: scene.state().offset };
        setTried(true);
      }}
      onPointerMove={(e) => {
        if (scene && drag.current) scene.slideTo(drag.current.from + (e.clientX - drag.current.x) * scene.readingsPerPixel(), true);
      }}
      onPointerUp={letGo}
      onPointerCancel={letGo}
    >
      <canvas ref={canvas} aria-hidden="true" class={`relative -z-10 size-full transition-opacity duration-700 ${scene ? "opacity-100" : "opacity-0"}`} />
      {scene && (
        <div ref={tag} aria-hidden="true" class="pointer-events-none absolute top-0 left-0">
          <p class="absolute bottom-3 -translate-x-1/2 text-center whitespace-nowrap">
            <span class="num block text-xl font-light text-ink sm:text-2xl">{clock(start)}</span>
            <span class={`block text-sm ${now.fits ? "font-semibold text-ink" : "text-ink-2"}`}>{now.fits ? "It fits" : "Doesn't fit"}</span>
          </p>
        </div>
      )}
      {scene && (
        <p aria-hidden="true" class={`pointer-events-none absolute inset-x-6 bottom-3 text-center text-sm text-ink-2 transition-opacity duration-500 ${tried ? "opacity-0" : ""}`}>
          The fan recording, lying on the grid. Drag it: it only fits in one place.
        </p>
      )}
    </div>
  );
}
