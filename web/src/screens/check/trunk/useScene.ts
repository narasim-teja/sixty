/**
 * A 3D scene on a canvas. Its code, three.js included, loads when its box comes near the screen; the loop runs while the
 * box is on it, and everything is disposed of with the component.
 */
import type { RefObject } from "preact";
import { useEffect, useRef, useState } from "preact/hooks";
import { readInks, type Inks } from "../../../ui/inks.ts";

const reducedMotion = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

export interface Framing { x: number; y: number; zoom: number }

/** What a scene has to offer for a canvas to run it. */
export interface Runnable {
  resize(width: number, height: number, centre: { x: number; y: number }, zoom: number): void;
  setSharpness(share: number): void;
  frame(dt: number): void;
  dispose(): void;
}

export type Create<S extends Runnable> = (canvas: HTMLCanvasElement, inks: Inks, still: boolean) => S;

/** Loads the trunk. */
export const trunkScene = () => import("./scene.ts").then((m) => m.createTrunkScene);

export function useScene<S extends Runnable>({ load, box, canvas, framing, onFrame }: {
  load: () => Promise<Create<S>>;
  box: RefObject<HTMLElement | null>;
  canvas: RefObject<HTMLCanvasElement | null>;
  /** Where in the box it stands, and how large. */
  framing: (width: number, height: number) => Framing;
  /** Before each frame is drawn. */
  onFrame: (scene: S, now: number) => void;
}): { scene: S | null; failed: boolean } {
  const [scene, setScene] = useState<S | null>(null);
  const [failed, setFailed] = useState(false);
  const before = useRef(onFrame);
  before.current = onFrame;

  useEffect(() => {
    let live = true, made: S | null = null;
    const near = new IntersectionObserver(([e]) => {
      if (!e?.isIntersecting) return;
      near.disconnect();
      load()
        .then((create) => {
          if (!live) return;
          made = create(canvas.current!, readInks(), reducedMotion());
          setScene(() => made);
        })
        .catch((error: unknown) => {
          console.warn("No 3D here, so it is drawn flat:", error);
          if (live) setFailed(true);
        });
    }, { rootMargin: "600px" });
    near.observe(box.current!);
    return () => {
      live = false;
      near.disconnect();
      made?.dispose();
    };
  }, []);

  useEffect(() => {
    if (!scene) return;
    const el = box.current!;
    const size = () => {
      const { x, y, zoom } = framing(el.clientWidth, el.clientHeight);
      scene.resize(el.clientWidth, el.clientHeight, { x, y }, zoom);
    };
    size();
    const sized = new ResizeObserver(size);
    sized.observe(el);
    let visible = true, frame = 0, last = performance.now();
    // Frames that took too long, less the ones that didn't. Too many, and the picture gets a little softer.
    let late = 0, sharpness = 1;
    const settled = performance.now() + 4000;       // loading and compiling are slow everywhere
    const seen = new IntersectionObserver(([e]) => { visible = !!e?.isIntersecting; });
    seen.observe(el);
    const tick = (now: number) => {
      frame = requestAnimationFrame(tick);
      const dt = Math.min(0.05, (now - last) / 1000);
      const took = now - last;
      last = now;
      if (!visible || document.hidden) return;
      // A pause is a tab coming back, not a slow device.
      if (took < 250 && now > settled) late = Math.max(0, late + (took > 24 ? 1 : -0.5));
      if (late > 45 && sharpness > 0.5) {
        sharpness -= 0.15;
        late = 0;
        scene.setSharpness(sharpness);
      }
      before.current(scene, now);
      scene.frame(dt);
    };
    frame = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(frame);
      sized.disconnect();
      seen.disconnect();
    };
  }, [scene]);

  return { scene, failed };
}
