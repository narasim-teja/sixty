/**
 * The one container vocabulary, as classes for whatever element fits (section, aside, figure, ol),
 * so one look serves any element. `raised` holds the screen's decision (what to do
 * next), `framed` holds a chart or a list, `sunken` sets an aside apart. Panels never nest.
 */
export type PanelLook = "raised" | "framed" | "sunken";

const LOOKS: Record<PanelLook, string> = {
  raised: "chamfer border border-line bg-white shadow-md",
  framed: "chamfer border border-line bg-white",
  sunken: "chamfer bg-surface",
};

const PAD = { none: "", md: "p-5 sm:p-6", chart: "px-2 pt-3 pb-1 sm:px-4" } as const;

export function panelClass(look: PanelLook, pad: keyof typeof PAD = "md", extra = ""): string {
  return `${LOOKS[look]} ${PAD[pad]} ${extra}`;
}
