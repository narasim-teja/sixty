/** Colours read from the theme's tokens, once, so what the 3D scene draws and the page never drift apart. */
export interface Inks { night: string; bone: string; blue: string; gold: string }

/** A CSS colour (any syntax the browser knows, oklch included) as sRGB hex, which three.js can read. */
function srgb(css: string, probe: CanvasRenderingContext2D): string {
  probe.clearRect(0, 0, 1, 1);
  probe.fillStyle = css;
  probe.fillRect(0, 0, 1, 1);
  const [r, g, b] = probe.getImageData(0, 0, 1, 1).data;
  return `#${[r, g, b].map((c) => c!.toString(16).padStart(2, "0")).join("")}`;
}

export function readInks(): Inks {
  const css = getComputedStyle(document.documentElement);
  const probe = document.createElement("canvas").getContext("2d", { willReadFrequently: true })!;
  const token = (name: string) => {
    const value = css.getPropertyValue(`--color-${name}`).trim();
    if (!value) throw new Error(`theme token --color-${name} is missing`);
    return srgb(value, probe);
  };
  return { night: token("bg"), bone: token("ink"), blue: token("grid"), gold: token("gold") };
}
