/** Where the check is, as a three-step rail. Each step is said in words and shown with a shape. */
import type { Clip } from "../../api.ts";
import { Icon } from "../../ui/Icon.tsx";

/** stopped: the recording can't be checked; broken: our fault. Only that one is red. */
type StepState = "done" | "current" | "waiting" | "stopped" | "broken";

const LABELS = ["Upload", "Check", "Answer"] as const;

function states(clip: Clip): StepState[] {
  if (clip.status === "failed") return ["done", "broken", "waiting"];
  if (clip.answer?.verdict === "rejected") return ["done", "stopped", "waiting"];
  return clip.status === "done" ? ["done", "done", "done"] : ["done", "current", "waiting"];
}

const WORD: Record<StepState, string> = { done: "done", current: "in progress", waiting: "not started", stopped: "stopped", broken: "failed" };

export function Steps({ clip }: { clip: Clip }) {
  const s = states(clip);
  return (
    <ol class="grid grid-cols-3 gap-2" aria-label="Progress">
      {LABELS.map((label, i) => {
        const st = s[i]!;
        return (
          <li key={label} class="space-y-2" aria-current={st === "current" ? "step" : undefined}>
            <span
              aria-hidden="true"
              class={
                "block h-2.5 lean overflow-hidden transition-colors duration-300 " +
                (st === "done" ? "bg-blue" : st === "current" ? "bg-hum-soft overflow-hidden" : st === "broken" ? "bg-mismatch" : st === "stopped" ? "bg-line-strong" : "bg-surface-2")
              }
            >
              {st === "current" && <span class="block h-full w-1/2 bg-hum animate-indeterminate motion-reduce:animate-none" />}
            </span>
            <span class={`flex items-center gap-1 text-xs sm:text-sm ${st === "current" ? "font-semibold text-ink" : st === "done" ? "text-ink-2" : "text-muted"}`}>
              {st === "done" && <Icon name="check" size={14} class="hidden text-action sm:block" />}
              {(st === "stopped" || st === "broken") && <Icon name="cross" size={14} class={`hidden sm:block ${st === "broken" ? "text-mismatch" : "text-neutral"}`} />}
              {label}
              <span class="sr-only">: {WORD[st]}</span>
            </span>
          </li>
        );
      })}
    </ol>
  );
}
