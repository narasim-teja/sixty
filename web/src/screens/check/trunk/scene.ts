/**
 * The stage in three.js: a trunk whose rings are the grid's readings, with a notch, and the wedge that
 * is a recording. Loaded on demand. The caller sets what each carries and which step the check is at;
 * `frame` eases everything there and renders, and only when something moved.
 */
import {
  ClampToEdgeWrapping, Color, DataTexture, DataUtils, DepthTexture, DoubleSide, GLSL3, Group, HalfFloatType, LinearFilter, Matrix4, Mesh,
  NearestFilter, OrthographicCamera, PerspectiveCamera, Plane, PlaneGeometry, Raycaster, RepeatWrapping, RGFormat, Scene, ShaderMaterial, UnsignedIntType,
  Vector2, Vector3, WebGLRenderer, WebGLRenderTarget, type BufferGeometry,
} from "three";
import { trunkGeometry, wedgeGeometry } from "./geometry.ts";
import type { Inks } from "../../../ui/inks.ts";
import { poseOf, Spring, type Pose, type Step } from "./motion.ts";
import { GAP, INNER, NOTCH, OUTER, place, ringAt } from "./shape.ts";
import { BARK_FRAGMENT, BARK_VERTEX, FRAGMENT, SHADOW_FRAGMENT, VERTEX } from "./shaders.ts";
import { secondsPerRing, type Relief } from "./track.ts";

/** What the pointer is over: the trunk or the wedge, and how far out, 0 (first second) to 1 (last). */
export interface Touch { on: "trunk" | "wedge"; along: number }

export interface TrunkScene {
  setTrunk(relief: Relief): void;
  setWedge(relief: Relief | null): void;
  setStep(step: Step): void;
  /** Show an ordinary tree with yearly rings, or the grid. */
  setTree(on: boolean): void;
  /** 0 to 1: how much of the recording has been sent. */
  setFill(share: number): void;
  /** A recording is being dragged over the page. */
  setInvite(strong: boolean): void;
  /** Light the ring at `along`, or none. */
  setNeedle(along: number | null): void;
  /** Turn the trunk by hand, in pixels; it keeps the turn until the step changes. */
  turn(dx: number, dy: number): void;
  touch(x: number, y: number): Touch | null;
  /** Where a ring is, at an angle round from the notch, in CSS px. */
  locate(on: Touch["on"], along: number, theta: number): { x: number; y: number };
  /** Where the middle of the notch is, in CSS px, and whether it faces the viewer. */
  notch(): { x: number; y: number; facing: boolean };
  /** Centre the trunk at this share of the canvas, with this share of its height to fill. */
  resize(width: number, height: number, centre: { x: number; y: number }, zoom: number): void;
  /** Draw at a share of full resolution: for a device that can't keep up. */
  setSharpness(share: number): void;
  frame(dt: number): void;
  dispose(): void;
}

const TEXELS = 1024;
const SHADOW = 2048;
const KEY = new Vector3(-0.62, 0.5, -0.42).normalize();

/** A piece: its mesh, its readings as a texture, and the changes it is easing through. */
class Piece {
  readonly uniforms;
  readonly mesh: Mesh;
  private readonly shadow: ShaderMaterial;
  private readonly look: ShaderMaterial;
  private readonly pixels = new Uint16Array(TEXELS * 2);
  private readonly data: DataTexture;
  private readonly mix = new Spring(1, 2.6);

  constructor(geometry: BufferGeometry, kind: 0 | 1, shared: Record<string, { value: unknown }>) {
    this.data = new DataTexture(this.pixels, TEXELS, 1, RGFormat, HalfFloatType);
    this.data.minFilter = this.data.magFilter = LinearFilter;
    this.data.wrapS = this.data.wrapT = ClampToEdgeWrapping;
    this.data.needsUpdate = true;
    this.uniforms = {
      ...shared,
      uData: { value: this.data }, uMix: { value: 1 }, uGrow: { value: 0 }, uRelief: { value: 0.44 }, uPiece: { value: kind },
      uTurn: { value: new Matrix4() }, uLines: { value: new Vector2(48, 48) }, uGold: { value: 0 }, uDim: { value: 0 }, uOwn: { value: 1 },
      uFill: { value: 1 }, uTouched: { value: 0 },
    };
    const common = { glslVersion: GLSL3, vertexShader: VERTEX, uniforms: this.uniforms, side: DoubleSide } as const;
    this.look = new ShaderMaterial({ ...common, fragmentShader: FRAGMENT });
    this.shadow = new ShaderMaterial({ ...common, fragmentShader: SHADOW_FRAGMENT, colorWrite: false });
    this.mesh = new Mesh(geometry, this.look);
    this.mesh.frustumCulled = false;
  }

  /** Change to these readings; what is shown now becomes what it changes from. */
  carry(relief: Relief) {
    const { uMix, uLines } = this.uniforms;
    for (let i = 0; i < TEXELS; i++) {
      this.pixels[i * 2] = this.pixels[i * 2 + 1]!;
      this.pixels[i * 2 + 1] = DataUtils.toHalfFloat(sample(relief.levels, i / (TEXELS - 1)));
    }
    this.data.needsUpdate = true;
    uLines.value.set(uLines.value.y, relief.seconds / secondsPerRing(relief.seconds));
    this.mix.jump(0);
    uMix.value = 0;
  }

  step(dt: number): boolean {
    const moving = this.mix.step(1, dt);
    this.uniforms.uMix.value = this.mix.value;
    this.mesh.updateMatrixWorld();
    this.uniforms.uTurn.value.extractRotation(this.mesh.matrixWorld);
    return moving;
  }

  castShadow(on: boolean) { this.mesh.material = on ? this.shadow : this.look; }

  dispose() {
    this.mesh.geometry.dispose();
    this.look.dispose();
    this.shadow.dispose();
    this.data.dispose();
  }
}

/** The relief at a share of its length, on a Catmull-Rom curve, so the light runs smoothly over it. */
function sample(levels: ArrayLike<number>, at: number): number {
  const n = levels.length;
  if (n === 0) return 0;
  const x = at * (n - 1), i = Math.floor(x), f = x - i;
  const p = (k: number) => levels[Math.min(n - 1, Math.max(0, k))]!;
  const a = p(i - 1), b = p(i), c = p(i + 1), d = p(i + 2);
  return b + 0.5 * f * (c - a + f * (2 * a - 5 * b + 4 * c - d + f * (3 * (b - c) + d - a)));
}

const radiusOf = (along: number) => INNER + along * (OUTER - INNER);

export function createTrunkScene(canvas: HTMLCanvasElement, inks: Inks, still: boolean): TrunkScene {
  const renderer = new WebGLRenderer({ canvas, antialias: true, powerPreference: "high-performance" });
  const small = matchMedia("(max-width: 1023px)").matches;
  const ratio = Math.min(small ? 1.75 : 2, devicePixelRatio);
  renderer.setPixelRatio(ratio);
  renderer.setClearColor(inks.night);

  const scene = new Scene();
  const camera = new PerspectiveCamera(24, 1, 1, 120);
  const light = new OrthographicCamera(-8.5, 8.5, 8.5, -8.5, 1, 40);
  light.position.copy(KEY).multiplyScalar(20);
  light.lookAt(0, -0.8, 0);
  light.updateMatrixWorld();
  light.updateProjectionMatrix();
  const toLight = new Matrix4().makeTranslation(0.5, 0.5, 0.5).scale(new Vector3(0.5, 0.5, 0.5))
    .multiply(light.projectionMatrix).multiply(light.matrixWorldInverse);
  const shadowSize = small ? SHADOW / 2 : SHADOW;
  const depth = new DepthTexture(shadowSize, shadowSize, UnsignedIntType);
  depth.minFilter = depth.magFilter = NearestFilter;
  const shadowMap = new WebGLRenderTarget(shadowSize, shadowSize, { depthTexture: depth });

  const bark = new WebGLRenderTarget(small ? 2048 : 4096, 512, { type: HalfFloatType, wrapS: RepeatWrapping, depthBuffer: false });
  const map = new Mesh(new PlaneGeometry(2, 2), new ShaderMaterial({ glslVersion: GLSL3, vertexShader: BARK_VERTEX, fragmentShader: BARK_FRAGMENT, depthTest: false }));
  map.frustumCulled = false;
  renderer.setRenderTarget(bark);
  renderer.render(map, light);
  renderer.setRenderTarget(null);
  map.geometry.dispose();
  (map.material as ShaderMaterial).dispose();

  const rgb = (hex: string) => new Color(hex);                                   // linear, for the light
  const shown = (hex: string) => new Color(hex).convertLinearToSRGB();           // as it is on the page
  const shared = {
    uBark: { value: bark.texture }, uLight: { value: toLight }, uShadow: { value: depth }, uKey: { value: KEY }, uTime: { value: 0 },
    uNight: { value: shown(inks.night) }, uBone: { value: rgb(inks.bone) }, uBlue: { value: rgb(inks.blue) }, uGoldInk: { value: rgb(inks.gold) },
    uNeedle: { value: 0 }, uInvite: { value: 0 }, uTree: { value: 0 }, uFoot: { value: 1 },
  };
  const detail = small ? 0.7 : 1;
  const trunk = new Piece(trunkGeometry(detail), 0, shared);
  const wedge = new Piece(wedgeGeometry(detail), 1, shared);
  const group = new Group();
  group.add(trunk.mesh, wedge.mesh);
  scene.add(group);
  wedge.mesh.visible = false;

  let step: Step = "empty", since = 0, tree = 0, fresh = true, fill = 1, invite = 0.55, needle: number | null = null;
  let hand = { turn: 0, rise: 0 };
  let changed = true;
  const begin = poseOf("empty", 0, still);
  const springs = Object.fromEntries(Object.entries(begin).map(([k, v]) => [k, new Spring(v, k === "lift" || k === "pull" ? 6.5 : k === "gold" ? 30 : 3.4)])) as Record<keyof Pose, Spring>;
  const grow = new Spring(0, 1.5), glow = new Spring(0, 12), ask = new Spring(0.55, 6), wooden = new Spring(0, 2.2), sent = new Spring(1, 8);

  let width = 1, height = 1, zoom = 1;
  const ray = new Raycaster(), at = new Vector2(), hit = new Vector3(), plane = new Plane(new Vector3(0, 1, 0), 0), scratch = new Vector3();

  const drawShadow = () => {
    trunk.castShadow(true);
    wedge.castShadow(true);
    // A texture can't be read while it is drawn into.
    shared.uShadow.value = null as unknown as DepthTexture;
    renderer.setRenderTarget(shadowMap);
    renderer.clear();
    renderer.render(scene, light);
    renderer.setRenderTarget(null);
    shared.uShadow.value = depth;
    trunk.castShadow(false);
    wedge.castShadow(false);
  };

  return {
    setTrunk(relief) { trunk.carry(relief); changed = true; },
    setWedge(relief) {
      wedge.mesh.visible = relief !== null;
      if (relief) wedge.carry(relief);
      changed = true;
    },
    setStep(next) {
      if (next === step) return;
      // A recording comes in from outside, not from wherever the last one was left; a whole trunk was never cut.
      if (step === "empty" || next === "whole" && fresh) {
        const out = poseOf(next === "whole" ? "whole" : "empty", 0, still);
        for (const k of ["pull", "lift", "tip", "twist", "gold", "dim", "own"] as const) springs[k].jump(out[k]);
      }
      step = next;
      since = 0;
      hand = { turn: 0, rise: 0 };
      // The long way round is never the way back.
      springs.turn.jump(((springs.turn.value + Math.PI) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) - Math.PI);
      changed = true;
    },
    setTree(on) {
      tree = on ? 1 : 0;
      if (fresh) wooden.jump(tree);
      changed = true;
    },
    setFill(share) { fill = share; changed = true; },
    setInvite(strong) { invite = strong ? 1.6 : 0.55; changed = true; },
    setNeedle(along) { needle = along; changed = true; },
    turn(dx, dy) {
      hand.turn += dx * 0.0075;
      hand.rise = Math.min(0.5, Math.max(-0.42, hand.rise + dy * 0.004));
      changed = true;
    },
    touch(x, y) {
      at.set((x / width) * 2 - 1, 1 - (y / height) * 2);
      ray.setFromCamera(at, camera);
      const under = (mesh: Mesh) => {
        const inverse = scratchMatrix.copy(mesh.matrixWorld).invert();
        const local = ray.ray.clone().applyMatrix4(inverse);
        const p = local.intersectPlane(plane, hit);
        return p && ringAt(p.x, p.z);
      };
      const on = (along: number) => along >= 0 && along <= 1;
      if (wedge.mesh.visible) {
        const w = under(wedge.mesh);
        const along = w ? (w.r - INNER) / (OUTER - INNER) : -1;
        if (w && Math.abs(w.theta) < GAP && on(along)) return { on: "wedge", along };
      }
      const w = under(trunk.mesh);
      const along = w ? (w.r - INNER) / (OUTER - INNER) : -1;
      return w && Math.abs(w.theta) > GAP && on(along) ? { on: "trunk", along } : null;
    },
    locate(on, along, theta) {
      const [x, z] = place(radiusOf(along), theta);
      (on === "wedge" ? wedge : trunk).mesh.localToWorld(scratch.set(x, 0.15, z)).project(camera);
      return { x: ((scratch.x + 1) / 2) * width, y: ((1 - scratch.y) / 2) * height };
    },
    notch() {
      scratch.set(0, -NOTCH, small ? 2.9 : 3.3).applyMatrix4(group.matrixWorld);
      const facing = scratch.z > 1.2;
      scratch.project(camera);
      return { x: ((scratch.x + 1) / 2) * width, y: ((1 - scratch.y) / 2) * height, facing };
    },
    resize(w, h, centre, size) {
      width = Math.max(1, w);
      height = Math.max(1, h);
      zoom = size;
      renderer.setSize(width, height, false);
      camera.aspect = width / height;
      camera.setViewOffset(width, height, (0.5 - centre.x) * width, (0.5 - centre.y) * height, width, height);
      changed = true;
    },
    setSharpness(share) { renderer.setPixelRatio(ratio * share); changed = true; },
    frame(dt) {
      since += dt;
      fresh = false;
      const time = still ? 60 : dt;      // with reduced motion every spring is there at once
      const pose = poseOf(step, since, still);
      pose.turn += hand.turn;
      pose.rise = Math.min(1.35, Math.max(0.3, pose.rise + hand.rise));
      let moving = changed;
      for (const k of Object.keys(springs) as (keyof Pose)[]) {
        if (k === "gold" && pose.gold < springs.gold.value) springs.gold.jump(pose.gold);
        moving = springs[k].step(pose[k], time) || moving;
      }
      moving = grow.step(1, time) || moving;
      moving = wooden.step(tree, time) || moving;
      moving = trunk.step(time) || moving;
      moving = wedge.step(time) || moving;
      // These only change colours, so the shadows can stay as they are.
      const shapes = moving;
      moving = glow.step(needle === null ? 0 : 1, time) || moving;
      moving = ask.step(step === "empty" ? invite : 0, time) || moving;
      moving = sent.step(fill, time) || moving;
      if (still && !moving) return;
      changed = false;

      if (!still) shared.uTime.value += dt;
      shared.uInvite.value = ask.value;
      shared.uTree.value = wooden.value;
      if (needle !== null) shared.uNeedle.value = radiusOf(needle);
      for (const p of [trunk, wedge]) {
        p.uniforms.uGrow.value = grow.value;
        p.uniforms.uTouched.value = glow.value;
        p.uniforms.uGold.value = springs.gold.value;
      }
      wedge.uniforms.uDim.value = springs.dim.value;
      wedge.uniforms.uOwn.value = springs.own.value;
      wedge.uniforms.uFill.value = sent.value;

      group.rotation.y = springs.turn.value;
      wedge.mesh.position.set(0, springs.lift.value, springs.pull.value);
      wedge.mesh.rotation.set(springs.tip.value, springs.twist.value, 0);
      group.updateMatrixWorld();
      for (const p of [trunk, wedge]) p.uniforms.uTurn.value.extractRotation(p.mesh.matrixWorld);

      const rise = springs.rise.value, far = springs.distance.value / zoom;
      // At rest it is the viewer who sways, not the trunk: the light and its shadows hold still.
      const sway = still || hand.turn ? 0 : -Math.sin(shared.uTime.value * 0.22) * 0.07;
      camera.position.set(Math.sin(sway) * Math.cos(rise) * far, Math.sin(rise) * far - 1, Math.cos(sway) * Math.cos(rise) * far);
      camera.lookAt(0, -1, 0);
      camera.updateMatrixWorld();
      shared.uFoot.value = canvas.height * 0.16;
      if (shapes) drawShadow();
      renderer.render(scene, camera);
    },
    dispose() {
      trunk.dispose();
      wedge.dispose();
      shadowMap.dispose();
      depth.dispose();
      bark.dispose();
      renderer.dispose();
    },
  };
}

const scratchMatrix = new Matrix4();
