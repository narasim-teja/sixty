/**
 * The dark stage a check happens on: the trunk, with the title over its top left and what to do next at
 * its bottom left. On a phone the three stack. Home and a result's own page both stand on it.
 */
import type { ComponentChildren, ComponentProps } from "preact";
import { Trunk } from "./trunk/Trunk.tsx";

export function Stage({ id, title, lead, level = 2, children, onFile, ...trunk }: {
  id?: string;
  title: string;
  lead: ComponentChildren;
  /** The title's heading level: 1 where it is the page's own. */
  level?: 1 | 2;
  /** What to do, or what was found. */
  children: ComponentChildren;
  /** Take files dropped anywhere on the stage, and say when one is over it. */
  onFile?: { over: (over: boolean) => void; drop: (file: File | undefined) => void };
} & Omit<ComponentProps<typeof Trunk>, "class">) {
  const Title = `h${level}` as const;
  return (
    <section
      id={id} aria-labelledby="stage-title" class="night relative -scroll-mt-6 overflow-hidden"
      onDragOver={onFile && ((e) => { e.preventDefault(); onFile.over(true); })}
      onDragLeave={onFile && ((e) => { if (!e.currentTarget.contains(e.relatedTarget as Node | null)) onFile.over(false); })}
      onDrop={onFile && ((e) => { e.preventDefault(); onFile.over(false); onFile.drop(e.dataTransfer?.files[0]); })}
    >
      <div class="mx-auto flex max-w-wide flex-col px-4 pt-14 pb-14 sm:px-6 lg:min-h-[max(47rem,min(100dvh,64rem))] lg:justify-between lg:gap-10 lg:pt-16 lg:pb-12">
        <header class="pointer-events-none relative z-10 lg:max-w-[25rem]">
          <Title id="stage-title" class="type-title">{title}</Title>
          <div class="mt-3 text-lg text-ink-2">{lead}</div>
        </header>
        <Trunk {...trunk} class="relative -mx-4 sm:-mx-6 lg:absolute lg:inset-0 lg:m-0" />
        <div class="relative z-10 mt-6 lg:mt-0 lg:w-[25rem]" aria-live="polite">{children}</div>
      </div>
    </section>
  );
}
