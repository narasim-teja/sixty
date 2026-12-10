/** The meshes of the trunk and the wedge, as grids of (r, theta, v); the vertex shader places them. */
import { BufferAttribute, BufferGeometry, Sphere, Vector3 } from "three";
import { GAP, HEIGHT, KERF, RADIUS } from "./shape.ts";

/** What a vertex belongs to. The shader gives each its place, normal and surface. */
export const PART = { cut: 0, face: 1, bark: 2, floor: 3 } as const;

/** Grids of (r, theta, v) with the part each belongs to; the vertex shader does the rest. */
class Grids {
  private at: number[] = [];
  private part: number[] = [];
  private index: number[] = [];

  add(part: number, nu: number, nv: number, point: (u: number, v: number) => [number, number, number]): this {
    const base = this.part.length;
    for (let j = 0; j <= nv; j++) {
      for (let i = 0; i <= nu; i++) {
        this.at.push(...point(i / nu, j / nv));
        this.part.push(part);
      }
    }
    for (let j = 0; j < nv; j++) {
      for (let i = 0; i < nu; i++) {
        const a = base + j * (nu + 1) + i, b = a + 1, c = a + nu + 1, d = c + 1;
        this.index.push(a, b, c, b, d, c);
      }
    }
    return this;
  }

  build(): BufferGeometry {
    const g = new BufferGeometry();
    g.setAttribute("position", new BufferAttribute(new Float32Array(this.at), 3));
    g.setAttribute("part", new BufferAttribute(new Float32Array(this.part), 1));
    g.setIndex(this.index);
    // `position` holds (r, theta, v), so three.js can't measure it.
    g.boundingSphere = new Sphere(new Vector3(), HEIGHT + RADIUS);
    return g;
  }
}

const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
/** Normals are worked out per pixel, so the mesh only has to carry the outline of the relief. */
const RINGS = 210;

/** v: 0 at the cut's surface, 1 at the bottom of the piece. */
export function trunkGeometry(detail: number): BufferGeometry {
  const around = Math.round(280 * detail), rings = Math.round(RINGS * detail);
  const from = GAP, to = 2 * Math.PI - GAP;
  return new Grids()
    .add(PART.cut, around, rings, (u, v) => [v, lerp(from, to, u), 0])
    .add(PART.face, rings, 10, (u, v) => [u, from, v])
    .add(PART.face, rings, 10, (u, v) => [u, to, v])
    .add(PART.bark, around, Math.round(64 * detail), (u, v) => [1, lerp(from, to, u), v])
    .add(PART.floor, Math.round(44 * detail), Math.round(24 * detail), (u, v) => [v, lerp(-GAP, GAP, u), 0])
    .add(PART.bark, Math.round(44 * detail), Math.round(48 * detail), (u, v) => [1, lerp(-GAP, GAP, u), v])
    .build();
}

export function wedgeGeometry(detail: number): BufferGeometry {
  const half = GAP - KERF, rings = Math.round(RINGS * 1.3 * detail);
  return new Grids()
    .add(PART.cut, Math.round(44 * detail), rings, (u, v) => [v, lerp(-half, half, u), 0])
    .add(PART.face, rings, 8, (u, v) => [u, -half, v])
    .add(PART.face, rings, 8, (u, v) => [u, half, v])
    .add(PART.bark, Math.round(44 * detail), Math.round(28 * detail), (u, v) => [1, lerp(-half, half, u), v])
    .build();
}
