/** Small shared pieces: a skeleton, a live dot, a list of facts. */
import type { ComponentChildren } from "preact";

export function Skeleton({ class: cls = "" }: { class?: string }) {
  return (
    <div
      aria-hidden="true"
      class={`rounded-sm bg-[linear-gradient(90deg,var(--color-surface)_0%,var(--color-surface-2)_50%,var(--color-surface)_100%)] bg-size-[200%_100%] animate-shimmer ${cls}`}
    />
  );
}

export function LiveDot({ live }: { live: boolean }) {
  return <span aria-hidden="true" class={`inline-block size-2.5 shrink-0 rounded-full ${live ? "bg-hum animate-pulse-dot" : "bg-line-strong"}`} />;
}

/** Labelled facts (dt/dd), stacking on phones. */
export function Facts({ rows }: { rows: [string, ComponentChildren][] }) {
  return (
    <dl class="grid grid-cols-1 gap-x-6 text-sm sm:grid-cols-[minmax(9rem,max-content)_1fr] sm:gap-y-2">
      {rows.map(([k, v]) => (
        <div key={k} class="contents">
          <dt class="text-muted">{k}</dt>
          <dd class="mb-3 min-w-0 text-ink [overflow-wrap:anywhere] sm:mb-0">{v}</dd>
        </div>
      ))}
    </dl>
  );
}
