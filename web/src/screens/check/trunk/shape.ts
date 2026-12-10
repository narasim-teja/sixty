/**
 * The trunk's shape, shared by the shaders (as GLSL constants) and by the pointer, which has to turn a
 * point on the cut back into a ring. A point of the cut is (r, theta): r runs from the pith (0) to the
 * outside of the bark (1), theta around it from the middle of the notch. Time runs outward, as in a
 * tree: the first second is the innermost ring, the last the outermost.
 */
/** Scene units. The notch is cut NOTCH deep; the trunk below fades into the dark before it ends. */
export const RADIUS = 5;
export const NOTCH = 1.9;
export const HEIGHT = 7;
/** Half the notch's angle, and what the wedge is short of it on each side. */
export const GAP = 0.45;
export const KERF = 0.005;
/** The readings lie between these radii: inside is the pith, outside the bark. */
export const INNER = 0.09;
export const OUTER = 0.9;

/** Out of round, like a real trunk: [waves around, size, phase], and how far the pith is off centre. */
const LOBES = [[2, 0.045, 0.6], [3, 0.032, 2.1], [5, 0.014, 4.0], [8, 0.006, 1.2]] as const;
const PITH = [0.3, -0.55] as const;

/**
 * Yearly rings for the trunk when it is only a tree: how many years have passed at a share of the radius.
 * Steep where the rings are narrow, shallow where they are wide. [years, waves, phase]
 */
const YEARS = 21;
const SEASONS = [[1, 10, 0.5], [0.36, 27, 1]] as const;

/** How wide the ring is at a share of the radius, against the average ring. */
export function ringWidth(along: number): number {
  return YEARS / (YEARS + SEASONS.reduce((sum, [a, n, p]) => sum + a * n * Math.cos(n * along + p), 0));
}

const f = (n: number) => n.toFixed(5);

export const SHAPE_GLSL = /* glsl */ `
  const float RADIUS = ${f(RADIUS)}, NOTCH = ${f(NOTCH)}, HEIGHT = ${f(HEIGHT)}, GAP = ${f(GAP)};
  const float INNER = ${f(INNER)}, OUTER = ${f(OUTER)};
  float roundness(float theta) {
    return 1.0 + ${LOBES.map(([n, a, p]) => `${f(a)} * cos(${f(n)} * theta + ${f(p)})`).join(" + ")};
  }
  float years(float t) {
    return ${f(YEARS)} * t + ${SEASONS.map(([a, n, p]) => `${f(a)} * sin(${f(n)} * t + ${f(p)})`).join(" + ")};
  }
  vec2 place(float r, float theta) {
    float out_ = r * RADIUS * mix(1.0, roundness(theta), 0.35 + 0.65 * r);
    return vec2(sin(theta), cos(theta)) * out_ + vec2(${f(PITH[0])}, ${f(PITH[1])}) * (1.0 - r);
  }
`;

/** Where a point of the cut is, seen from above. */
export function place(r: number, theta: number): [number, number] {
  const round = 1 + LOBES.reduce((sum, [n, a, p]) => sum + a * Math.cos(n * theta + p), 0);
  const out = r * RADIUS * (1 + (round - 1) * (0.35 + 0.65 * r));
  return [Math.sin(theta) * out + PITH[0] * (1 - r), Math.cos(theta) * out + PITH[1] * (1 - r)];
}

/** The (r, theta) of a point on the cut. `place` has no closed inverse; a few corrections settle it. */
export function ringAt(x: number, z: number): { r: number; theta: number } {
  let r = Math.hypot(x, z) / RADIUS, theta = Math.atan2(x, z);
  for (let i = 0; i < 6; i++) {
    const cx = PITH[0] * (1 - r), cz = PITH[1] * (1 - r);
    theta = Math.atan2(x - cx, z - cz);
    const [px, pz] = place(r, theta);
    const reach = Math.hypot(px - cx, pz - cz);
    if (reach < 1e-6) break;
    r *= Math.hypot(x - cx, z - cz) / reach;
  }
  return { r, theta };
}
