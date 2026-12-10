/**
 * The mark: a gold-foil packet leaning at the fold angle, one fold of hum creased across it, then the
 * name in the sheet's italic caps. Decorative; the link around it is labelled.
 */
export function Logo({ sub = true }: { sub?: boolean }) {
  return (
    <span class="inline-flex items-center gap-3" aria-hidden="true">
      <svg width="34" height="26" viewBox="0 0 34 26" class="shrink-0">
        <path d="M9 1h24l-8 24H1z" class="fill-gold stroke-gold-deep" stroke-width="1" />
        <path d="M7.5 15.5 11 8.5l3 9 3.5-9 3 9 3.5-7" fill="none" class="stroke-ink" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" />
      </svg>
      <span class="flex flex-col leading-none">
        <span class="text-xl font-bold tracking-[0.02em] text-ink uppercase italic">Sixty</span>
        {sub && <span class="spec mt-1 hidden text-nano text-muted sm:block">Dated by the grid</span>}
      </span>
    </span>
  );
}
