/**
 * The slab in three.js. The caller says where along the log the recording should be; the scene slides it
 * there, riding up over whatever is in its way, and gilds it once it sits where it belongs.
 */
import {
  BufferAttribute, BufferGeometry, ClampToEdgeWrapping, Color, DataTexture, DataUtils, DoubleSide, GLSL3, HalfFloatType, LinearFilter, Mesh,
  PerspectiveCamera, RedFormat, Scene, ShaderMaterial, Sphere, Vector3, WebGLRenderer,
} from "three";
import type { Inks } from "../../../ui/inks.ts";
import { bakeBark } from "../../check/trunk/bark.ts";
import { Spring } from "../../check/trunk/motion.ts";
import { sample } from "../../check/trunk/track.ts";
import type { Runnable } from "../../check/trunk/useScene.ts";
import { restAt } from "./contact.ts";
import { FRAGMENT, LENGTH, RECORDING_DEEP, RELIEF, THICK, VERTEX } from "./shaders.ts";

export interface SlabScene extends Runnable {
  /** Both on one scale, one level a second; `home` is the reading of the log the recording belongs at. */
  carry(grid: Float32Array, recording: Float32Array, home: number): void;
  /** Slide the recording to this reading; `held` follows the hand closely, otherwise it takes its time. */
  slideTo(offset: number, held: boolean): void;
  /** Where it is now, and whether it has dropped into place. */
  state(): { offset: number; fits: boolean };
  /** The middle of the recording's far edge, in CSS px. */
  tag(): { x: number; y: number };
  /** How many readings a pixel of drag is worth. */
  readingsPerPixel(): number;
}

const TEXELS = 1024;
/** It is in place within this many readings of home. */
const SNUG = 0.3;

function grid(parts: [part: number, nu: number, nv: number, point: (u: number, v: number) => [number, number, number]][]): BufferGeometry {
  const at: number[] = [], part: number[] = [], index: number[] = [];
  for (const [kind, nu, nv, point] of parts) {
    const base = part.length;
    for (let j = 0; j <= nv; j++) for (let i = 0; i <= nu; i++) { at.push(...point(i / nu, j / nv)); part.push(kind); }
    for (let j = 0; j < nv; j++) {
      for (let i = 0; i < nu; i++) {
        const a = base + j * (nu + 1) + i, c = a + nu + 1;
        index.push(a, a + 1, c, a + 1, c + 1, c);
      }
    }
  }
  const g = new BufferGeometry();
  g.setAttribute("position", new BufferAttribute(new Float32Array(at), 3));
  g.setAttribute("part", new BufferAttribute(new Float32Array(part), 1));
  g.setIndex(index);
  g.boundingSphere = new Sphere(new Vector3(), LENGTH);
  return g;
}

function texture(levels: Float32Array): DataTexture {
  const pixels = Uint16Array.from({ length: TEXELS }, (_, i) => DataUtils.toHalfFloat(sample(levels, i / (TEXELS - 1))));
  const t = new DataTexture(pixels, TEXELS, 1, RedFormat, HalfFloatType);
  t.minFilter = t.magFilter = LinearFilter;
  t.wrapS = t.wrapT = ClampToEdgeWrapping;
  t.needsUpdate = true;
  return t;
}

export function createSlabScene(canvas: HTMLCanvasElement, inks: Inks, still: boolean): SlabScene {
  const renderer = new WebGLRenderer({ canvas, antialias: true, powerPreference: "high-performance" });
  const small = matchMedia("(max-width: 1023px)").matches;
  const ratio = Math.min(small ? 1.75 : 2, devicePixelRatio);
  renderer.setPixelRatio(ratio);
  renderer.setClearColor(inks.night);
  const bark = bakeBark(renderer, small);
  const scene = new Scene(), camera = new PerspectiveCamera(20, 1, 1, 200);

  const shared = {
    uBark: { value: bark.texture }, uGrid: { value: null as DataTexture | null }, uHum: { value: null as DataTexture | null },
    uShare: { value: 0.7 }, uAt: { value: 0 }, uLift: { value: 0 }, uGold: { value: 0 }, uLines: { value: 48 }, uFoot: { value: 1 },
    uKey: { value: new Vector3(-0.66, 0.54, -0.36).normalize() },
    uNight: { value: new Color(inks.night).convertLinearToSRGB() }, uBone: { value: new Color(inks.bone) },
    uBlue: { value: new Color(inks.blue) }, uGoldInk: { value: new Color(inks.gold) },
  };
  const piece = (kind: 0 | 1, geometry: BufferGeometry) => {
    const mesh = new Mesh(geometry, new ShaderMaterial({
      glslVersion: GLSL3, vertexShader: VERTEX, fragmentShader: FRAGMENT, side: DoubleSide, uniforms: { ...shared, uPiece: { value: kind } },
    }));
    mesh.frustumCulled = false;
    scene.add(mesh);
    return mesh;
  };
  const across = small ? 300 : 480;
  const log = piece(0, grid([
    [0, across, 64, (u, v) => [u, v * 2 - 1, 0]],
    [1, across, 40, (u, v) => [u, v, 0]],
  ]));
  const recording = piece(1, grid([
    [0, across, 12, (u, v) => [u, v * 2 - 1, 0]],
    [1, across, 4, (u, v) => [u, v, 0]],
    [2, 8, 4, (u, v) => [0, v, u * 2 - 1]],
    [3, 8, 4, (u, v) => [1, v, u * 2 - 1]],
  ]));

  let levels: { grid: Float32Array; recording: Float32Array } = { grid: new Float32Array(2), recording: new Float32Array(2) };
  let home = 0, want = 0, held = false, changed = true, width = 1, height = 1;
  const offset = new Spring(0, 1.5), lift = new Spring(0, 11), gold = new Spring(0, 3.2);
  const point = new Vector3();
  const last = () => levels.grid.length - 1;
  const fits = () => Math.abs(offset.value - home) < SNUG;

  return {
    carry(g, r, at) {
      levels = { grid: g, recording: r };
      home = at;
      shared.uGrid.value?.dispose();
      shared.uHum.value?.dispose();
      shared.uGrid.value = texture(g);
      shared.uHum.value = texture(r);
      shared.uShare.value = (r.length - 1) / last();
      shared.uLines.value = last() / 5;
      want = still ? at : 0;
      offset.jump(want);
      lift.jump(restAt(g, r, want) * RELIEF);
      changed = true;
    },
    slideTo(at, by) {
      want = Math.min(last() - levels.recording.length + 1, Math.max(0, at));
      held = by;
      changed = true;
    },
    state: () => ({ offset: offset.value, fits: fits() }),
    tag() {
      const s = (offset.value + (levels.recording.length - 1) / 2) / last();
      point.set((s - 0.5) * LENGTH, RELIEF + lift.value + THICK, -RECORDING_DEEP / 2).project(camera);
      return { x: ((point.x + 1) / 2) * width, y: ((1 - point.y) / 2) * height };
    },
    readingsPerPixel() {
      point.set(0, 0, 0).project(camera);
      const from = point.x;
      point.set(1, 0, 0).project(camera);
      return last() / LENGTH / (((point.x - from) / 2) * width);
    },
    resize(w, h, centre, zoom) {
      width = Math.max(1, w);
      height = Math.max(1, h);
      renderer.setSize(width, height, false);
      camera.aspect = width / height;
      // As far back as it takes for the whole log to fit across.
      const far = LENGTH / zoom / (2 * Math.tan((camera.fov * Math.PI) / 360) * camera.aspect), rise = 0.6;
      camera.position.set(0, Math.sin(rise) * far, Math.cos(rise) * far);
      camera.lookAt(0, 0, 0);
      camera.setViewOffset(width, height, (0.5 - centre.x) * width, (0.5 - centre.y) * height, width, height);
      camera.updateMatrixWorld();
      changed = true;
    },
    setSharpness(share) { renderer.setPixelRatio(ratio * share); changed = true; },
    frame(dt) {
      if (!shared.uGrid.value) return;
      const time = still ? 60 : dt;
      let moving = changed;
      if (held) { offset.jump(offset.value + (want - offset.value) * (1 - Math.exp(-22 * dt))); moving = true; }
      else moving = offset.step(want, time) || moving;
      // Wood doesn't pass through wood: up at once, down under its own weight.
      const rest = restAt(levels.grid, levels.recording, offset.value) * RELIEF;
      moving = lift.step(rest, time) || moving;
      if (lift.value < rest) lift.jump(rest);
      if (fits()) moving = gold.step(1, time) || moving;
      else if (gold.value > 0) { gold.jump(0); moving = true; }
      if (!moving) return;
      changed = false;
      shared.uAt.value = offset.value / last();
      shared.uLift.value = lift.value;
      shared.uGold.value = gold.value;
      shared.uFoot.value = canvas.height * 0.1;
      renderer.render(scene, camera);
    },
    dispose() {
      for (const mesh of [log, recording]) { mesh.geometry.dispose(); mesh.material.dispose(); }
      shared.uGrid.value?.dispose();
      shared.uHum.value?.dispose();
      bark.dispose();
      renderer.dispose();
    },
  };
}
