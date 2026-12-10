/**
 * A value to copy into another app (a wallet's memo field, an agent's prompt): shown in full, in a
 * read-only field that selects all on focus, so it still works where the clipboard API does not
 * (plain http on a LAN, some in-app browsers).
 */
import { useRef, useState } from "preact/hooks";
import { Button } from "./Button.tsx";
import { Icon } from "./Icon.tsx";

async function writeClipboard(text: string): Promise<boolean> {
  if (!navigator.clipboard || !window.isSecureContext) return false;
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    return false; // permission refused: the field below is selected for a manual copy instead
  }
}

export function CopyField({ label, value, hint, multiline = false, onCopy, emphasis }: {
  label: string;
  value: string;
  hint?: string;
  multiline?: boolean;
  /** Called once the value is on the clipboard or selected for the visitor to copy. */
  onCopy?: () => void;
  emphasis?: "required";
}) {
  const field = useRef<HTMLInputElement & HTMLTextAreaElement>(null);
  const [state, setState] = useState<"idle" | "copied" | "select">("idle");
  const id = `copy-${label.toLowerCase().replace(/[^a-z0-9]+/g, "-")}`;

  const copy = async () => {
    const ok = await writeClipboard(value);
    if (!ok) {
      field.current?.focus();
      field.current?.select();
    }
    setState(ok ? "copied" : "select");
    onCopy?.();
  };

  const fieldClass =
    "mono w-full min-w-0 rounded-md border border-line-strong bg-white px-3 py-2.5 text-sm text-ink " +
    "focus-visible:border-action focus-visible:outline-none focus-visible:ring-3 focus-visible:ring-action-soft";

  return (
    <div class="space-y-1.5">
      <div class="flex items-baseline justify-between gap-3">
        <label for={id} class="font-semibold text-ink">
          {label}
          {emphasis === "required" && <span class="ml-2 text-sm font-semibold text-hum-ink">required</span>}
        </label>
        <span aria-live="polite" class="text-sm text-muted">
          {state === "copied" ? "Copied" : state === "select" ? "Selected: copy it from your keyboard" : ""}
        </span>
      </div>
      <div class="flex items-stretch gap-2">
        {multiline ? (
          <textarea id={id} ref={field} readOnly rows={8} value={value} class={`${fieldClass} resize-y leading-relaxed`}
            onFocus={(e) => e.currentTarget.select()} />
        ) : (
          <input id={id} ref={field} readOnly value={value} class={fieldClass}
            onFocus={(e) => e.currentTarget.select()} />
        )}
        <Button onClick={copy} class="mr-3 ml-2 shrink-0 self-start">
          <Icon name={state === "copied" ? "check" : "copy"} size={18} />
          {state === "copied" ? "Copied" : "Copy"}
          <span class="sr-only"> {label}</span>
        </Button>
      </div>
      {hint && <p class="text-sm text-muted">{hint}</p>}
    </div>
  );
}
