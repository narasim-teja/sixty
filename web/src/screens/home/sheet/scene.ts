/**
 * The sheet in three.js: a rigid Miura-ori mesh wearing the print, its mountain and valley creases
 * drawn as lines, lit like paper on a table. Loaded on demand (HeroSheet imports it dynamically), so
 * the page never waits on WebGL. The caller drives it: fold angle, print, tilt; it only renders.
 */
import {
  AmbientLight, BufferAttribute, BufferGeometry, CanvasTexture, Color, DirectionalLight, Group, LinearMipmapLinearFilter,
  LineBasicMaterial, LineSegments, Mesh, MeshStandardMaterial, PerspectiveCamera, Scene, SRGBColorSpace, Vector3, WebGLRenderer,
} from "three";
import { creases, facets, SHEET, vertices, vix } from "./miura.ts";
import type { Inks } from "../../../ui/inks.ts";

export interface SheetScene {
  /** Fold to `theta` (radians), show the print as it is now, apply the pointer tilt, and render. */
  frame(theta: number, tilt: { x: number; y: number }, printChanged: boolean): void;
  /** Where a point of the print (u, v in 0..1) is on screen, in CSS px from the canvas's top left. */
  locate(u: number, v: number): { x: number; y: number };
  resize(width: number, height: number): void;
  dispose(): void;
}

export function createSheetScene(canvas: HTMLCanvasElement, print: HTMLCanvasElement, inks: Inks): SheetScene {
  const renderer = new WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: "low-power" });
  renderer.setPixelRatio(Math.min(2, devicePixelRatio));
  renderer.outputColorSpace = SRGBColorSpace;

  const scene = new Scene();
  const camera = new PerspectiveCamera(26, 1, 0.1, 200);

  const texture = new CanvasTexture(print);
  texture.colorSpace = SRGBColorSpace;
  texture.anisotropy = renderer.capabilities.getMaxAnisotropy();
  texture.minFilter = LinearMipmapLinearFilter;

  // Facets: non-indexed, so every triangle keeps its own normal and the folds read as light and shade.
  const { tris, uv } = facets(SHEET);
  const geometry = new BufferGeometry();
  const positions = new Float32Array(tris.length * 3);
  geometry.setAttribute("position", new BufferAttribute(positions, 3));
  geometry.setAttribute("uv", new BufferAttribute(new Float32Array(uv), 2));
  const paper = new MeshStandardMaterial({
    map: texture, roughness: 0.92, metalness: 0, side: 2,
    polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1,
  });
  const sheet = new Mesh(geometry, paper);

  const { mountain, valley } = creases(SHEET);
  const lineGeometry = (pairs: number[]) => {
    const g = new BufferGeometry();
    g.setAttribute("position", new BufferAttribute(new Float32Array(pairs.length * 3), 3));
    return g;
  };
  const mountainLines = new LineSegments(lineGeometry(mountain), new LineBasicMaterial({ color: new Color(inks.mountain), transparent: true, opacity: 0.9 }));
  const valleyLines = new LineSegments(lineGeometry(valley), new LineBasicMaterial({ color: new Color(inks.blue), transparent: true, opacity: 0.55 }));

  const group = new Group();
  group.add(sheet, mountainLines, valleyLines);
  scene.add(group);

  scene.add(new AmbientLight(0xffffff, 1.55));
  const key = new DirectionalLight(0xffffff, 2.1);
  key.position.set(-6, 9, 14);
  scene.add(key);
  const rim = new DirectionalLight(0xdde8ff, 0.7);
  rim.position.set(10, -6, 6);
  scene.add(rim);

  let verts = vertices(SHEET, 0.5);
  let theta = NaN;
  const fold = (next: number) => {
    if (next === theta) return;
    theta = next;
    verts = vertices(SHEET, theta);
    tris.forEach((vi, k) => {
      positions[k * 3] = verts[vi * 3]!;
      positions[k * 3 + 1] = verts[vi * 3 + 1]!;
      positions[k * 3 + 2] = verts[vi * 3 + 2]!;
    });
    geometry.attributes.position!.needsUpdate = true;
    geometry.computeVertexNormals();
    geometry.computeBoundingSphere();
    for (const [lines, pairs] of [[mountainLines, mountain], [valleyLines, valley]] as const) {
      const arr = lines.geometry.attributes.position!.array as Float32Array;
      pairs.forEach((vi, k) => {
        arr[k * 3] = verts[vi * 3]!;
        arr[k * 3 + 1] = verts[vi * 3 + 1]!;
        arr[k * 3 + 2] = verts[vi * 3 + 2]!;
      });
      lines.geometry.attributes.position!.needsUpdate = true;
    }
  };

  let width = 1, height = 1;
  const place = (tilt: { x: number; y: number }) => {
    // Lying on a table, turned onto a diagonal, nudged by the pointer.
    group.rotation.set(-0.62 + tilt.y * 0.05, 0.05 + tilt.x * 0.07, 0.2 + tilt.x * 0.025);
    const wide = width / height;
    camera.aspect = wide;
    camera.position.set(1.5, -0.6, wide > 1.1 ? 44 : 62);
    camera.lookAt(1.5, -0.6, 0);
    camera.updateProjectionMatrix();
  };

  const scratch = new Vector3();
  return {
    frame(next, tilt, printChanged) {
      fold(next);
      if (printChanged) texture.needsUpdate = true;
      place(tilt);
      renderer.render(scene, camera);
    },
    locate(u, v) {
      // The nearest vertex to (u, v): the label only needs to ride with the clip, not sit on a facet.
      const i = Math.round(u * 2 * SHEET.m), j = Math.round(v * 2 * SHEET.n);
      const k = vix(SHEET, Math.min(2 * SHEET.m, Math.max(0, i)), Math.min(2 * SHEET.n, Math.max(0, j))) * 3;
      scratch.set(verts[k]!, verts[k + 1]!, verts[k + 2]!);
      group.updateMatrixWorld();
      scratch.applyMatrix4(group.matrixWorld).project(camera);
      return { x: ((scratch.x + 1) / 2) * width, y: ((1 - scratch.y) / 2) * height };
    },
    resize(w, h) {
      width = Math.max(1, w);
      height = Math.max(1, h);
      renderer.setSize(width, height, false);
    },
    dispose() {
      geometry.dispose();
      paper.dispose();
      texture.dispose();
      mountainLines.geometry.dispose();
      valleyLines.geometry.dispose();
      renderer.dispose();
    },
  };
}
