/**
 * A trunk scene on a canvas. three.js loads when its box comes near the screen; the loop runs while the
 * box is on it, and everything is disposed of with the component.
 */
import type { RefObject } from "preact";
import { useEffect, useRef, useState } from "preact/hooks";
import { readInks } from "../../../ui/inks.ts";
import type { TrunkScene } from "./scene.ts";

const reducedMotion = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

export interface Framing { x: number; y: number; zoom: number }

export function useScene({ box, canvas, framing, onFrame }: {
  box: RefObject<HTMLElement | null>;
  canvas: RefObject<HTMLCanvasElement | null>;
  /** Where in the box the trunk stands, and how large. */
  framing: (width: number, height: number) => Framing;
  /** Before each frame is drawn. */
  onFrame: (scene: TrunkScene, now: number) => void;
}): { scene: TrunkScene | null; failed: boolean } {
  const [scene, setScene] = useState<TrunkScene | null>(null);
  const [failed, setFailed] = useState(false);
  const before = useRef(onFrame);
  before.current = onFrame;

  useEffect(() => {
    let live = true, made: TrunkScene | null = null;
    const near = new IntersectionObserver(([e]) => {
      if (!e?.isIntersecting) return;
      near.disconnect();
      import("./scene.ts")
        .then(({ createTrunkScene }) => {
          if (!live) return;
          made = createTrunkScene(canvas.current!, readInks(), reducedMotion());
          setScene(made);
        })
        .catch((error: unknown) => {
          console.warn("No 3D here, so the trunk is drawn flat:", error);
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
