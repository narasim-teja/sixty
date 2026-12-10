/**
 * The one action vocabulary, in the sheet's geometry: a parallelogram leaning at the fold angle, its
 * label standing upright inside. `primary` is gold foil (one per screen: the main action), `secondary`
 * is a blue crease outline, `quiet` is a blue label alone. Buttons and links share every part.
 */
import type { ButtonHTMLAttributes, ComponentChildren } from "preact";

type Variant = "primary" | "secondary" | "quiet";
type Size = "lg" | "md" | "sm";

const shell =
  "group/btn inline-flex lean items-center justify-center border font-semibold uppercase tracking-[0.08em] no-underline select-none " +
  "transition-[background-color,border-color,color,box-shadow,translate] duration-150 ease-out [-webkit-tap-highlight-color:transparent] " +
  "active:translate-y-px focus-visible:outline-offset-4 " +
  "disabled:cursor-not-allowed disabled:translate-y-0 disabled:border-line disabled:bg-surface disabled:text-muted disabled:shadow-none " +
  "aria-disabled:cursor-not-allowed aria-disabled:border-line aria-disabled:bg-surface aria-disabled:text-muted";

const variants: Record<Variant, string> = {
  primary:
    "border-gold-deep bg-gold text-night shadow-[0_1px_0_oklch(1_0_0/0.5)_inset,0_6px_14px_-8px_oklch(0.5_0.1_80/0.7)] " +
    "hover:bg-gold-hover hover:text-night active:bg-gold-press",
  secondary: "border-blue bg-transparent text-blue-deep hover:bg-blue-soft hover:text-blue-deep",
  quiet: "border-transparent bg-transparent text-blue-deep hover:bg-blue-soft hover:text-blue-deep",
};

const sizes: Record<Size, string> = {
  lg: "min-h-13 px-8 text-sm",
  md: "min-h-11 px-6 text-sm",
  sm: "min-h-11 px-4 text-xs sm:min-h-9",
};

function classes(variant: Variant, size: Size, extra: string): string {
  return `${shell} ${variants[variant]} ${sizes[size]} ${extra}`;
}

function Label({ busy, children }: { busy?: boolean; children: ComponentChildren }) {
  return (
    <span class="lean-back inline-flex items-center gap-2">
      {busy && (
        <span aria-hidden="true" class="size-4 rounded-full border-2 border-current border-r-transparent animate-spin motion-reduce:animate-none" />
      )}
      {children}
    </span>
  );
}

export function Button({ variant = "secondary", size = "md", busy = false, class: cls = "", children, ...rest }: {
  variant?: Variant;
  size?: Size;
  /** Working on it: disabled, with a spinner, and announced. */
  busy?: boolean;
  class?: string;
  children: ComponentChildren;
} & Omit<ButtonHTMLAttributes<HTMLButtonElement>, "class" | "size">) {
  return (
    <button type="button" {...rest} disabled={busy || rest.disabled} aria-busy={busy || undefined} class={classes(variant, size, cls)}>
      <Label busy={busy}>{children}</Label>
    </button>
  );
}

export function LinkButton({ href, variant = "secondary", size = "md", class: cls = "", children }: {
  href: string;
  variant?: Variant;
  size?: Size;
  class?: string;
  children: ComponentChildren;
}) {
  return (
    <a href={href} class={classes(variant, size, cls)}>
      <Label>{children}</Label>
    </a>
  );
}

/** A file picker in the same vocabulary: the label is the control, the input stays for the keyboard and screen readers. */
export function FileButton({ onPick, accept, id, variant = "secondary", size = "md", class: cls = "", children }: {
  onPick: (file: File | undefined) => void;
  accept?: string;
  /** For another label that opens the same picker. */
  id?: string;
  variant?: Variant;
  size?: Size;
  class?: string;
  children: ComponentChildren;
}) {
  return (
    <label class={classes(variant, size, `cursor-pointer focus-within:outline-2 focus-within:outline-offset-4 focus-within:outline-hum-ink ${cls}`)}>
      <input
        type="file" id={id} accept={accept} class="sr-only"
        // Cleared, so choosing the same file again counts as a choice.
        onChange={(e) => { const file = e.currentTarget.files?.[0]; e.currentTarget.value = ""; onPick(file); }}
      />
      <Label>{children}</Label>
    </label>
  );
}
