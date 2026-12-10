/** Colours read from the theme's tokens, once, so what a canvas draws and the page never drift apart. */
export interface Inks {
  sheet: string; ink: string; ink2: string; muted: string; line: string; mountain: string;
  blue: string; gold: string; goldDeep: string; goldSoft: string;
}

/** A CSS colour (any syntax the browser knows, oklch included) as sRGB hex, which three.js can read. */
function srgb(css: string, probe: CanvasRenderingContext2D): string {
  probe.clearRect(0, 0, 1, 1);
  probe.fillStyle = css;
  probe.fillRect(0, 0, 1, 1);
  const [r, g, b] = probe.getImageData(0, 0, 1, 1).data;
  return `#${[r, g, b].map((c) => c!.toString(16).padStart(2, "0")).join("")}`;
}

export function readInks(el: Element = document.documentElement): Inks {
  const css = getComputedStyle(el);
  const probe = document.createElement("canvas").getContext("2d", { willReadFrequently: true })!;
  const v = (name: string) => {
    const value = css.getPropertyValue(`--color-${name}`).trim();
    if (!value) throw new Error(`theme token --color-${name} is missing`);
    return srgb(value, probe);
  };
  return {
    sheet: v("bg"), ink: v("ink"), ink2: v("ink-2"), muted: v("muted"), line: v("line"), mountain: v("mountain"),
    blue: v("blue"), gold: v("gold"), goldDeep: v("gold-deep"), goldSoft: v("gold-soft"),
  };
}
