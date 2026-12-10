/**
 * The section break in the sheet's geometry: a hairline that steps down through one 60-degree crease,
 * the way the board's frame does, instead of a straight rule across the page.
 */
export function FoldRule({ at = "40%" }: { at?: string }) {
  return (
    <div aria-hidden="true" class="flex h-5 items-stretch">
      <span class="border-t border-line-strong" style={{ width: at }} />
      <svg width="12" height="20" viewBox="0 0 12 20" class="shrink-0 overflow-visible">
        <path d="M0 0.5 11.5 19.5" class="stroke-line-strong" stroke-width="1" vector-effect="non-scaling-stroke" />
      </svg>
      <span class="flex-1 self-end border-b border-line-strong" />
    </div>
  );
}
