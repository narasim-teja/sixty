/**
 * The one action vocabulary: cut square, like everything here. `primary` is gold (one per screen: the
 * main action), `secondary` is outlined, `quiet` is a label alone. Buttons and links share every part.
 */
import type { ButtonHTMLAttributes, ComponentChildren } from "preact";

type Variant = "primary" | "secondary" | "quiet";
type Size = "lg" | "md" | "sm";

const shell =
  "inline-flex items-center justify-center gap-2 rounded-sm border font-semibold whitespace-nowrap no-underline select-none " +
  "transition-[background-color,border-color,color,translate] duration-150 ease-out [-webkit-tap-highlight-color:transparent] " +
  "active:translate-y-px " +
  "disabled:cursor-not-allowed disabled:translate-y-0 disabled:border-line disabled:bg-surface disabled:text-muted";

const variants: Record<Variant, string> = {
  primary: "border-transparent bg-gold text-on-gold hover:bg-gold-hover active:bg-gold-press",
  secondary: "border-line-strong bg-bg/60 text-ink hover:border-ink-2 hover:bg-surface-2",
  quiet: "border-transparent bg-transparent text-ink-2 hover:bg-surface-2 hover:text-ink",
};

const sizes: Record<Size, string> = {
  lg: "min-h-13 px-6 text-base",
  md: "min-h-11 px-5 text-sm",
  sm: "min-h-11 px-3 text-sm sm:min-h-9",
};

function classes(variant: Variant, size: Size, extra: string): string {
  return `${shell} ${variants[variant]} ${sizes[size]} ${extra}`;
}

export function Button({ variant = "secondary", size = "md", class: cls = "", children, ...rest }: {
  variant?: Variant;
  size?: Size;
  class?: string;
  children: ComponentChildren;
} & Omit<ButtonHTMLAttributes<HTMLButtonElement>, "class" | "size">) {
  return (
    <button type="button" {...rest} class={classes(variant, size, cls)}>{children}</button>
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
    <a href={href} class={classes(variant, size, cls)}>{children}</a>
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
    <label class={classes(variant, size, `cursor-pointer focus-within:outline-2 focus-within:outline-offset-3 focus-within:outline-link ${cls}`)}>
      <input
        type="file" id={id} accept={accept} class="sr-only"
        // Cleared, so choosing the same file again counts as a choice.
        onChange={(e) => { const file = e.currentTarget.files?.[0]; e.currentTarget.value = ""; onPick(file); }}
      />
      {children}
    </label>
  );
}
