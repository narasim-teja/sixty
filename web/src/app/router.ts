/** A small History router: the path is a signal; links push state; a #fragment is brought into view. */
import { signal } from "@preact/signals";

export type Route = { name: "home" } | { name: "clip"; id: string } | { name: "docs" } | { name: "missing" };

export function routeOf(path: string): Route {
  const p = path.replace(/\/+$/, "");
  if (p === "") return { name: "home" };
  if (p === "/docs") return { name: "docs" };
  const clip = /^\/c\/([0-9a-f]{32})$/.exec(p);
  return clip ? { name: "clip", id: clip[1]! } : { name: "missing" };
}

export const path = signal(location.pathname);
addEventListener("popstate", () => { path.value = location.pathname; });

/** Bring `#id` into view once its screen has rendered; the top of the page otherwise. */
export function reveal(hash: string): void {
  requestAnimationFrame(() => {
    const target = hash ? document.getElementById(hash.slice(1)) : null;
    if (target) target.scrollIntoView({ block: "start" });
    else window.scrollTo({ top: 0 });
  });
}

export function navigate(to: string): void {
  history.pushState(null, "", to);
  path.value = location.pathname;
  reveal(location.hash);
}

/** Route left clicks on <a href="/..."> without a reload. */
export function onLinkClick(e: MouseEvent): void {
  if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
  const a = (e.target as Element | null)?.closest("a");
  const href = a?.getAttribute("href");
  if (!a || a.target || !href?.startsWith("/") || href.startsWith("//")) return;
  e.preventDefault();
  navigate(href);
}
