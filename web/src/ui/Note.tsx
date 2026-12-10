/** An inline message. The tone has a shape (icon) and words, never colour alone. */
import type { ComponentChildren } from "preact";
import { Icon, type IconName } from "./Icon.tsx";

export type Tone = "info" | "ok" | "warn" | "error" | "neutral";

const tones: Record<Tone, { box: string; icon: string; name: IconName }> = {
  info: { box: "bg-link-soft border-link-line", icon: "text-link", name: "info" },
  ok: { box: "bg-link-soft border-link-line", icon: "text-link", name: "check" },
  warn: { box: "bg-warn-soft border-warn-line", icon: "text-warn", name: "warn" },
  error: { box: "bg-bad-soft border-bad-line", icon: "text-bad", name: "warn" },
  neutral: { box: "bg-surface border-line", icon: "text-muted", name: "info" },
};

export function Note({ tone = "info", title, children, role }: {
  tone?: Tone;
  title?: ComponentChildren;
  children?: ComponentChildren;
  /** "alert" for something that just went wrong; "status" for news the visitor waited for. */
  role?: "alert" | "status";
}) {
  const t = tones[tone];
  return (
    <div role={role} class={`grid grid-cols-[auto_1fr] items-start gap-3 rounded-md border p-4 ${t.box}`}>
      <Icon name={t.name} class={`mt-0.5 ${t.icon}`} />
      <div class="min-w-0 space-y-1.5">
        {title && <p class="font-semibold text-ink">{title}</p>}
        {children && <div class="space-y-2 text-ink-2">{children}</div>}
      </div>
    </div>
  );
}
