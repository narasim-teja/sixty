/** One check, followed until it is finished. It polls only while the tab is visible. */
import { useEffect, useState } from "preact/hooks";
import { getClip, type Clip } from "../../api.ts";

/** Checked often while it runs (it takes a second or two), slower while it waits for the grid log. */
const everyMs = (c: Clip) => (c.status === "waiting" ? 10_000 : 700);
const RETRY_MS = 5000;
const finished = (c: Clip) => c.status === "done" || c.status === "failed";

/** The check the upload just answered with, so its page opens without a wait. */
let fresh: Clip | null = null;
export const remember = (clip: Clip) => { fresh = clip; };

export function useClip(id: string): { clip: Clip | null; error: unknown } {
  const [state, setState] = useState<{ clip: Clip | null; error: unknown }>({ clip: fresh?.id === id ? fresh : null, error: null });
  useEffect(() => {
    let alive = true, timer = 0;
    const run = async () => {
      clearTimeout(timer);
      if (document.hidden) return;
      let next: number | null;
      try {
        const clip = await getClip(id);
        if (!alive) return;
        setState({ clip, error: null });
        next = finished(clip) ? null : everyMs(clip);
      } catch (error) {
        if (!alive) return;
        setState((s) => ({ ...s, error }));
        next = RETRY_MS;
      }
      if (next !== null) timer = window.setTimeout(run, next);
    };
    const onVisible = () => { if (!document.hidden) void run(); };
    void run();
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      alive = false;
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [id]);
  return state;
}
