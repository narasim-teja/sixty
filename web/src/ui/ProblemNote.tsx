/**
 * A failure, said plainly, with the one way forward: wait out Retry-After (counted down, then the
 * retry comes back), or try again. Never retries by itself.
 */
import { useState } from "preact/hooks";
import { countdown } from "../format/time.ts";
import { now } from "../app/clock.ts";
import type { Problem } from "../app/problems.ts";
import { Button } from "./Button.tsx";
import { Note } from "./Note.tsx";

export function ProblemNote({ problem, onRetry, retryLabel = "Try again" }: {
  problem: Problem;
  /** Offer a retry (after any Retry-After wait). Omit when there is nothing to retry. */
  onRetry?: () => void;
  retryLabel?: string;
}) {
  const [until] = useState(() => (problem.retryAfterS === null ? null : now.value + problem.retryAfterS));
  const left = until === null ? 0 : until - now.value;
  return (
    <Note tone={problem.tone} title={problem.title} role="alert">
      <p>{problem.body}</p>
      {problem.detail && <p class="text-sm text-muted">Details: {problem.detail}</p>}
      {onRetry && (
        <div class="pt-1">
          {left > 0 ? (
            <p class="num text-sm font-semibold text-ink">You can try again in {countdown(left)}.</p>
          ) : (
            <Button size="sm" onClick={onRetry}>{retryLabel}</Button>
          )}
        </div>
      )}
    </Note>
  );
}
