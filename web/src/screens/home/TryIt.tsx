/** Check a recording: the title, one line, and the form. */
import type { Log } from "../../api.ts";
import { panelClass } from "../../ui/Panel.tsx";
import { UploadForm } from "./UploadForm.tsx";

export function TryIt({ log }: { log: Log | null }) {
  return (
    <section id="try" aria-labelledby="try-title" class="bg-surface">
      <div class="mx-auto max-w-3xl px-4 py-20 sm:px-6 sm:py-24">
        <h2 id="try-title" class="type-title text-ink">Check a recording</h2>
        <p class="mt-3 text-lg text-ink-2">Free, no account. It works for recordings made in the eastern US and Canada.</p>
        <div class={panelClass("raised", "md", "mt-8")}><UploadForm log={log} /></div>
      </div>
    </section>
  );
}
