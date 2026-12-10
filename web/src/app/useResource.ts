/**
 * A fetched value, optionally refreshed on an interval. It refreshes only while the tab
 * is visible, keeps the last good value through a failed refresh, and reports the failure alongside.
 */
import { useEffect, useState } from "preact/hooks";

export type Resource<T> =
  | { status: "loading" }
  | { status: "ready"; value: T; error: unknown | null }
  | { status: "error"; error: unknown };

export function useResource<T>(load: () => Promise<T>, opts: { everyMs?: number; key?: string } = {}): [Resource<T>, () => void] {
  const [state, setState] = useState<Resource<T>>({ status: "loading" });
  const [nonce, setNonce] = useState(0);

  useEffect(() => {
    let alive = true;
    let timer: ReturnType<typeof setTimeout> | null = null;
    const run = async () => {
      timer = null;
      if (document.hidden) return;
      try {
        const value = await load();
        if (alive) setState({ status: "ready", value, error: null });
      } catch (error) {
        if (alive) setState((s) => (s.status === "ready" ? { ...s, error } : { status: "error", error }));
      }
      if (alive && opts.everyMs && !document.hidden) timer = setTimeout(run, opts.everyMs);
    };
    const onVisible = () => {
      if (!document.hidden && timer === null) void run();
    };
    void run();
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      alive = false;
      if (timer) clearTimeout(timer);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [opts.key, nonce]);

  return [state, () => setNonce((n) => n + 1)];
}
