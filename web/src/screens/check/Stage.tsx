/**
 * The dark stage a check happens on: the trunk, with the title over its top left and what to do next at
 * its bottom left. On a phone the three stack. Home and a result's own page both stand on it.
 */
import type { ComponentChildren, ComponentProps } from "preact";
import { Trunk } from "./trunk/Trunk.tsx";

export function Stage({ id, title, lead, children, onFile, ...trunk }: {
  id?: string;
  title: string;
  lead?: string;
  /** What to do, or what was found. */
  children: ComponentChildren;
  /** Take files dropped anywhere on the stage, and say when one is over it. */
  onFile?: { over: (over: boolean) => void; drop: (file: File | undefined) => void };
} & Omit<ComponentProps<typeof Trunk>, "class">) {
  return (
    <section
      id={id} aria-labelledby="stage-title" class="relative overflow-hidden"
      onDragOver={onFile && ((e) => { e.preventDefault(); onFile.over(true); })}
      onDragLeave={onFile && ((e) => { if (!e.currentTarget.contains(e.relatedTarget as Node | null)) onFile.over(false); })}
      onDrop={onFile && ((e) => { e.preventDefault(); onFile.over(false); onFile.drop(e.dataTransfer?.files[0]); })}
    >
      <div class="mx-auto flex max-w-wide flex-col px-4 pt-6 pb-14 sm:px-6 sm:pt-10 lg:min-h-[max(44rem,min(100dvh-4rem,62rem))] lg:justify-between lg:gap-10 lg:pb-12">
        <header class="pointer-events-none relative z-10 lg:max-w-[27rem]">
          <h1 id="stage-title" class="type-display text-wrap">{title}</h1>
          {lead && <p class="mt-3 text-lg text-ink-2">{lead}</p>}
        </header>
        <Trunk {...trunk} class="relative -mx-4 sm:-mx-6 lg:absolute lg:inset-0 lg:m-0" />
        <div class="relative z-10 mt-5 lg:mt-0 lg:w-[min(26rem,34vw)]" aria-live="polite">{children}</div>
      </div>
    </section>
  );
}
