/**
 * Detail that most visitors skip, folded away: a native <details>, so it opens with the keyboard and
 * the browser's find-in-page, under a summary line in the sheet's spec type.
 */
import type { ComponentChildren } from "preact";
import { Icon } from "./Icon.tsx";

export function Disclosure({ title, meta, open = false, children }: {
  title: string;
  /** A short note at the summary's right edge, e.g. a count. */
  meta?: ComponentChildren;
  open?: boolean;
  children: ComponentChildren;
}) {
  return (
    <details open={open} class="group border-t border-line-strong">
      <summary class="flex min-h-14 cursor-pointer list-none items-center gap-3 py-3 [&::-webkit-details-marker]:hidden">
        <Icon name="arrow" size={16} class="text-blue transition-transform duration-200 group-open:rotate-90" />
        <span class="font-semibold tracking-[0.02em] text-ink uppercase">{title}</span>
        {meta && <span class="spec ml-auto text-micro text-muted">{meta}</span>}
      </summary>
      <div class="pt-2 pb-8">{children}</div>
    </details>
  );
}
