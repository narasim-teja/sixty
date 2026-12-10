/** The frame: skip link, top bar, the routed screen, footer. */
import { useEffect } from "preact/hooks";
import { onLinkClick, path, reveal, routeOf, type Route } from "./router.ts";
import { LinkButton } from "../ui/Button.tsx";
import { Logo } from "../ui/Logo.tsx";
import { ClipScreen } from "../screens/clip/ClipScreen.tsx";
import { DocsScreen } from "../screens/docs/DocsScreen.tsx";
import { Home } from "../screens/home/Home.tsx";

const CONTACT = "reddy@narasim.me";

const TITLES: Record<Route["name"], string> = {
  home: "Sixty: when was this recorded?",
  clip: "Your check · Sixty",
  docs: "How it works · Sixty",
  missing: "Not found · Sixty",
};

function Screen({ route }: { route: Route }) {
  switch (route.name) {
    case "home": return <Home />;
    case "clip": return <ClipScreen key={route.id} id={route.id} />;
    case "docs": return <DocsScreen />;
    case "missing": return (
      <div class="mx-auto max-w-column space-y-4 px-4 py-16 sm:px-6">
        <h1 class="type-title">There's nothing at this address</h1>
        <p class="text-ink-2">Check that the link is complete, or <a href="/#try">check a recording</a>.</p>
      </div>
    );
  }
}

export function App() {
  const route = routeOf(path.value);
  useEffect(() => { document.title = TITLES[route.name]; }, [route.name]);
  useEffect(() => { if (location.hash) reveal(location.hash); }, []);

  return (
    <div class="flex min-h-dvh flex-col" onClick={onLinkClick}>
      <a href="#main" class="sr-only focus:not-sr-only focus:absolute focus:top-3 focus:left-3 focus:z-50 focus:rounded-sm focus:bg-ink focus:px-4 focus:py-2 focus:text-white">
        Skip to content
      </a>
      <header class="relative z-20 border-b border-line bg-bg/90 backdrop-blur-sm">
        <div class="mx-auto flex max-w-wide items-center gap-3 px-4 py-2.5 sm:gap-5 sm:px-6">
          <a href="/" class="inline-flex min-h-11 items-center text-ink no-underline" aria-label="Sixty, home"><Logo /></a>
          <nav aria-label="Main" class="ml-auto flex items-center gap-3">
            <a
              href="/docs"
              aria-current={route.name === "docs" ? "page" : undefined}
              class="spec inline-flex min-h-11 items-center px-2 text-ink-2 no-underline transition-colors duration-150 hover:text-blue-deep aria-[current=page]:text-blue-deep aria-[current=page]:shadow-[inset_0_-2px_0_var(--color-blue)] sm:px-3"
            >
              How it works
            </a>
            <span class="hidden sm:block"><LinkButton href="/#try" size="sm">Check a recording</LinkButton></span>
          </nav>
        </div>
      </header>
      <main id="main" class="flex-1"><Screen route={route} /></main>
      <footer class="border-t border-line bg-surface text-sm">
        <div class="mx-auto flex max-w-wide flex-wrap items-end justify-between gap-6 px-4 py-10 sm:px-6">
          <div class="space-y-3">
            <Logo />
            <p class="max-w-[38ch] text-ink-2">Finds out when a recording was made, from the power grid's hum.</p>
          </div>
          <ul class="flex flex-wrap gap-x-5 gap-y-1 text-ink-2">
            <li><a href="/docs" class="inline-flex min-h-11 items-center">How it works</a></li>
            <li><a href="/docs#api" class="inline-flex min-h-11 items-center">API</a></li>
            <li><a href={`mailto:${CONTACT}`} class="inline-flex min-h-11 items-center">{CONTACT}</a></li>
          </ul>
        </div>
      </footer>
    </div>
  );
}
