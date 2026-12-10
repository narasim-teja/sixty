/** The frame: skip link, top bar, the routed screen, footer. */
import { useEffect } from "preact/hooks";
import { getLog, type Log } from "../api.ts";
import { onLinkClick, path, reveal, routeOf, type Route } from "./router.ts";
import { useResource } from "./useResource.ts";
import { clock, monthDay, zoneName } from "../format/time.ts";
import { LiveDot } from "../ui/Bits.tsx";
import { LinkButton } from "../ui/Button.tsx";
import { Logo } from "../ui/Logo.tsx";
import { ClipScreen } from "../screens/clip/ClipScreen.tsx";
import { DocsScreen } from "../screens/docs/DocsScreen.tsx";
import { Home } from "../screens/home/Home.tsx";

const CODE = "https://github.com/narasim-teja/sixty";

const TITLES: Record<Route["name"], string> = {
  home: "Sixty: Shazam, but for time",
  clip: "Your check · Sixty",
  docs: "How it works · Sixty",
  missing: "Not found · Sixty",
};

function Screen({ route, log }: { route: Route; log: Log | null }) {
  switch (route.name) {
    case "home": return <Home log={log} />;
    case "clip": return <ClipScreen key={route.id} id={route.id} />;
    case "docs": return <DocsScreen log={log} />;
    case "missing": return (
      <div class="mx-auto max-w-column space-y-4 px-4 py-16 sm:px-6">
        <h1 class="type-title">There's nothing at this address</h1>
        <p class="text-ink-2">Check that the link is complete, or <a href="/">check a recording</a>.</p>
      </div>
    );
  }
}

export function App() {
  const route = routeOf(path.value);
  const [resource] = useResource(getLog, { everyMs: 60_000 });
  const log = resource.status === "ready" ? resource.value : null;
  useEffect(() => { document.title = TITLES[route.name]; }, [route.name]);
  useEffect(() => { if (location.hash) reveal(location.hash); }, []);

  return (
    <div class="flex min-h-dvh flex-col" onClick={onLinkClick}>
      <a href="#main" class="sr-only focus:not-sr-only focus:absolute focus:top-3 focus:left-3 focus:z-50 focus:rounded-sm focus:bg-ink focus:px-4 focus:py-2 focus:text-bg">
        Skip to content
      </a>
      <header class="relative z-20">
        <div class="mx-auto flex max-w-wide items-center px-4 py-2.5 sm:px-6">
          <a href="/" class="inline-flex min-h-11 items-center no-underline" aria-label="Sixty, home"><Logo /></a>
          <Logging log={log} short={route.name !== "home"} />
          <nav aria-label="Main" class="ml-auto flex items-center gap-1 sm:gap-3">
            <a
              href="/docs"
              aria-current={route.name === "docs" ? "page" : undefined}
              class="inline-flex min-h-11 items-center px-2 text-sm whitespace-nowrap text-ink-2 no-underline transition-colors duration-150 hover:text-ink aria-[current=page]:text-ink aria-[current=page]:underline aria-[current=page]:decoration-gold aria-[current=page]:decoration-2 aria-[current=page]:underline-offset-8"
            >
              How it works
            </a>
            {route.name !== "home" && <LinkButton href="/" size="sm"><span class="sm:hidden">Check</span><span class="hidden sm:inline">Check a recording</span></LinkButton>}
          </nav>
        </div>
      </header>
      <main id="main" class="flex-1"><Screen route={route} log={log} /></main>
      <footer class="border-t border-line text-sm text-ink-2">
        <div class="mx-auto flex max-w-wide flex-wrap items-center justify-between gap-x-8 px-4 py-4 sm:px-6">
          <p>A Raspberry Pi in Boston, listening to the power grid.</p>
          <a href={CODE} target="_blank" rel="noopener" aria-label="Sixty's code on GitHub" class="-mr-3 inline-flex size-11 items-center justify-center transition-colors duration-150 hover:text-ink">
            <GitHubMark />
          </a>
        </div>
      </footer>
    </div>
  );
}

/** That the log is running, and since when. `short`: the bar also holds a button, so there is no room on a phone. */
function Logging({ log, short }: { log: Log | null; short: boolean }) {
  if (log?.start_unix == null) return null;
  const since = monthDay(log.start_unix);
  return (
    <p class={`num ml-4 hidden items-center gap-2.5 text-xs whitespace-nowrap text-ink-2 sm:ml-8 sm:flex sm:text-sm ${short ? "" : "min-[24rem]:flex"}`}>
      <LiveDot live={!log.stale} />
      {log.stale ? "Log running behind" : (
        <>
          <span class="sm:hidden">Live since {since}</span>
          <span class="hidden sm:inline">Logging the grid since {since}, {clock(log.start_unix, false)} {zoneName(log.start_unix)}</span>
        </>
      )}
    </p>
  );
}

/** GitHub's own mark, filled, so it is not one of ui/Icon's drawn ones. */
function GitHubMark() {
  return (
    <svg width="22" height="22" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true">
      <path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27s1.36.09 2 .27c1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.01 8.01 0 0 0 16 8c0-4.42-3.58-8-8-8Z" />
    </svg>
  );
}
