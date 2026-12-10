/**
 * Rigid Miura-ori geometry (Schenk and Guest's parametrisation). A sheet of 2m by 2n parallelogram
 * facets, sides a and b at angle gamma, folded by the dihedral angle theta: 0 is flat, pi/2 is the
 * closed packet. Every facet stays a flat parallelogram of the same size at every theta, so the fold
 * is physical, not a morph.
 *
 * Vertex (i, j), i along the zig-zag (time, on the page) and j across it:
 *   x = i S,  y = j L + (i odd ? V : 0),  z = (j odd ? H : 0)
 */

export interface SheetSpec {
  /** Facet pairs along the zig-zag (2m facets). */
  m: number;
  /** Facet pairs across it (2n facets). */
  n: number;
  a: number;
  b: number;
  gamma: number;
}

export const SHEET: SheetSpec = { m: 14, n: 6, a: 1, b: 1, gamma: (60 * Math.PI) / 180 };

export function cell(spec: SheetSpec, theta: number) {
  const { a, b, gamma } = spec;
  const k = Math.sqrt(1 + Math.cos(theta) ** 2 * Math.tan(gamma) ** 2);
  return {
    H: a * Math.sin(theta) * Math.sin(gamma),
    S: (b * Math.cos(theta) * Math.tan(gamma)) / k,
    L: a * Math.sqrt(1 - Math.sin(theta) ** 2 * Math.sin(gamma) ** 2),
    V: b / k,
  };
}

/** Every vertex for this fold angle, row-major over i (0..2m) then j (0..2n), centred on the origin. */
export function vertices(spec: SheetSpec, theta: number): Float32Array {
  const { H, S, L, V } = cell(spec, theta);
  const ni = 2 * spec.m + 1, nj = 2 * spec.n + 1;
  const out = new Float32Array(ni * nj * 3);
  const cx = (2 * spec.m * S) / 2, cy = (2 * spec.n * L + V) / 2, cz = H / 2;
  for (let i = 0; i < ni; i++) {
    for (let j = 0; j < nj; j++) {
      const k = (i * nj + j) * 3;
      out[k] = i * S - cx;
      out[k + 1] = j * L + (i % 2 ? V : 0) - cy;
      out[k + 2] = (j % 2 ? H : 0) - cz;
    }
  }
  return out;
}

/** Index of vertex (i, j) in `vertices`. */
export const vix = (spec: SheetSpec, i: number, j: number) => i * (2 * spec.n + 1) + j;

/** The two triangles of every facet, as vertex-index triples, with each corner's (u, v) on the print. */
export function facets(spec: SheetSpec): { tris: number[]; uv: number[] } {
  const tris: number[] = [];
  const uv: number[] = [];
  const at = (i: number, j: number) => {
    tris.push(vix(spec, i, j));
    uv.push(i / (2 * spec.m), j / (2 * spec.n));
  };
  for (let i = 0; i < 2 * spec.m; i++) {
    for (let j = 0; j < 2 * spec.n; j++) {
      at(i, j); at(i + 1, j); at(i + 1, j + 1);
      at(i, j); at(i + 1, j + 1); at(i, j + 1);
    }
  }
  return { tris, uv };
}

/**
 * The crease lines as vertex-index pairs, split by kind. Mountain folds rise towards the viewer,
 * valley folds sink; the sheet's outline is drawn with the mountains.
 */
export function creases(spec: SheetSpec): { mountain: number[]; valley: number[] } {
  const mountain: number[] = [];
  const valley: number[] = [];
  const I = 2 * spec.m, J = 2 * spec.n;
  for (let j = 0; j <= J; j++) {
    const into = j % 2 || j === 0 || j === J ? mountain : valley;
    for (let i = 0; i < I; i++) into.push(vix(spec, i, j), vix(spec, i + 1, j));
  }
  for (let i = 0; i <= I; i++) {
    for (let j = 0; j < J; j++) {
      const into = i === 0 || i === I ? mountain : (i + j) % 2 ? valley : mountain;
      into.push(vix(spec, i, j), vix(spec, i, j + 1));
    }
  }
  return { mountain, valley };
}
