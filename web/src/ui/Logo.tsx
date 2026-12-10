/** The mark: a trunk's rings with a gold wedge where a clock's hand would be, and the name. Decorative; the link around it is labelled. */
export function Logo() {
  return (
    <span class="inline-flex items-center gap-2.5" aria-hidden="true">
      <svg width="28" height="28" viewBox="-16 -16 32 32" class="shrink-0" fill="none">
        {[4, 9, 14].map((r) => <circle key={r} r={r} class="stroke-ink" stroke-width="2.4" />)}
        <path d="M0 0 5.5-17 17-5.5Z" class="fill-gold stroke-bg" stroke-width="2.5" stroke-linejoin="round" />
      </svg>
      <span class="text-xl leading-none font-extrabold tracking-[-0.02em] text-ink [font-variation-settings:'FLAR'_100,'VOLM'_100]">Sixty</span>
    </span>
  );
}
