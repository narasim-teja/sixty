/** Where everything on the stage should be, for each step of a check. The scene eases towards it. */

/**
 * empty: the notch waits. held: a recording is picked, and hovers in front of it. searching: it is being
 * checked, and tries the notch. seated: found, and it drops in. lost: it was checked and does not fit.
 * whole: the trunk before anything is cut from it, the wedge still a part of it.
 */
export type Step = "whole" | "empty" | "held" | "searching" | "seated" | "lost";

export interface Pose {
  /** The wedge: how far it is drawn out of the notch, how high it floats, and how it is tipped. */
  pull: number; lift: number; tip: number; twist: number;
  /** 0 to 1: how far the gold has spread; whether the wedge is dimmed. */
  gold: number; dim: number;
  /** 0 while the wedge is only a slice of the trunk, 1 once it is a recording. */
  own: number;
  /** The view: the trunk's turn, the camera's height (radians) and distance. */
  turn: number; rise: number; distance: number;
}

const VIEW = { turn: -0.3, rise: 0.74, distance: 28 };

/** Seconds into `seated` at which the wedge starts down, and the gold starts to spread. */
export const DROP_AT = 0.9;
export const GOLD_AT = 1.55;
const GOLD_FOR = 1.5;

const clamp01 = (v: number) => Math.min(1, Math.max(0, v));
const easeOut = (p: number) => 1 - (1 - p) ** 3;

/** `t`: seconds since the step began. `still`: reduced motion, so only where things end up. */
export function poseOf(step: Step, t: number, still: boolean): Pose {
  const bob = still ? 0 : Math.sin(t * 1.5) * 0.07;
  switch (step) {
    case "whole":
      return { ...VIEW, rise: 0.86, pull: 0, lift: 0, tip: 0, twist: 0, gold: 0, dim: 0, own: 0 };
    case "empty":
      return { ...VIEW, pull: 7, lift: 5, tip: 0.5, twist: 0.3, gold: 0, dim: 0, own: 1 };
    case "held":
      return { ...VIEW, turn: -0.24, pull: 2.6, lift: 1.7 + bob, tip: 0.1, twist: -0.1, gold: 0, dim: 0, own: 1 };
    case "searching": {
      // In and out over the notch, as a piece is tried for a fit.
      const at = still ? 0 : Math.sin(t * 2.1);
      return { ...VIEW, turn: -0.2, rise: 0.8, pull: 1.15 + 1.15 * at, lift: 1.25 + 0.12 * Math.cos(t * 4.2), tip: 0.06, twist: 0.05 * at, gold: 0, dim: 0, own: 1 };
    }
    case "seated": {
      const down = still || t > DROP_AT;
      const gold = still ? 1 : easeOut(clamp01((t - GOLD_AT) / GOLD_FOR));
      return { turn: -0.12, rise: 0.88, distance: 27, pull: 0, lift: down ? 0 : 1.1, tip: 0, twist: 0, gold, dim: 0, own: 1 };
    }
    case "lost":
      return { ...VIEW, pull: 2.7, lift: 0.5 + bob * 0.5, tip: 0.13, twist: 0.16, gold: 0, dim: 1, own: 1 };
  }
}

/** A value on a critically damped spring: it follows its target and never overshoots. */
export class Spring {
  private speed = 0;
  constructor(public value: number, private readonly stiffness = 5.5) {}

  /** Whether it is still moving. */
  step(target: number, dt: number): boolean {
    const k = this.stiffness, off = this.value - target;
    const push = (this.speed + k * off) * dt, fade = Math.exp(-k * dt);
    this.value = target + (off + push) * fade;
    this.speed = (this.speed - k * push) * fade;
    return Math.abs(this.value - target) > 1e-4 || Math.abs(this.speed) > 1e-4;
  }

  jump(to: number) { this.value = to; this.speed = 0; }
}
