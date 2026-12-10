/** One check, followed until it is finished. It polls only while the tab is visible. */
import { useEffect, useState } from "preact/hooks";
import { getClip, type Clip } from "../../api.ts";

/** Checked often while it runs (it takes a second or two), slower while it waits for the grid log. */
const everyMs = (c: Clip) => (c.status === "waiting" ? 10_000 : 700);
const RETRY_MS = 5000;
const finished = (c: Clip) => c.status === "done" || c.status === "failed";

/** `first`: what is already known of it, such as the upload's own answer. A null id follows nothing. */
export function useClip(id: string | null, first: Clip | null = null): { clip: Clip | null; error: unknown } {
  const [state, setState] = useState<{ clip: Clip | null; error: unknown }>({ clip: first, error: null });
  useEffect(() => {
    setState({ clip: first, error: null });
    if (id === null) return;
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
  // Until the effect above has run for a new id, the state is still the last one's.
  return state.clip && state.clip.id !== id ? { clip: first, error: null } : state;
}
