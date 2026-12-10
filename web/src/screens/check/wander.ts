/**
 * The grid's wander, made audible. Mains hum sits at 60 Hz, below what laptop and phone speakers play,
 * and its drift is thousandths of a hertz, far below what anyone can hear. So the tone is the hum
 * pitched up PITCH times, its drift exaggerated STRETCH times more, and the readings played faster than
 * life: one second of clip per 1/SPEED second. The button's title says all three numbers.
 */
export const PITCH = 8;
export const STRETCH = 50;
export const SPEED = 20;

export interface Playing {
  /** Seconds the sound lasts. */
  seconds: number;
  stop(): void;
  done: Promise<void>;
}

type AudioCtor = typeof AudioContext;

function openAudio(): AudioContext {
  const Ctor: AudioCtor | undefined = window.AudioContext ?? (window as unknown as { webkitAudioContext?: AudioCtor }).webkitAudioContext;
  if (!Ctor) throw new Error("this browser can't make sound");
  return new Ctor();
}

export function playWander(readingsMhz: (number | null)[]): Playing {
  const ctx = openAudio();
  const seconds = readingsMhz.length / SPEED;
  // A missing reading holds the last one: silence would read as a gap in the grid, which it isn't.
  let last = 0;
  const curve = Float32Array.from(readingsMhz, (m) => {
    if (m !== null) last = m;
    return PITCH * (60 + (last / 1000) * STRETCH);
  });

  const osc = ctx.createOscillator();
  osc.type = "triangle";
  const gain = ctx.createGain();
  const t0 = ctx.currentTime + 0.05;
  osc.frequency.setValueAtTime(curve[0] ?? PITCH * 60, t0);
  osc.frequency.setValueCurveAtTime(curve, t0, seconds);
  gain.gain.setValueAtTime(0, t0);
  gain.gain.linearRampToValueAtTime(0.16, t0 + 0.25);
  gain.gain.setValueAtTime(0.16, t0 + seconds - 0.3);
  gain.gain.linearRampToValueAtTime(0, t0 + seconds);
  osc.connect(gain).connect(ctx.destination);
  osc.start(t0);
  osc.stop(t0 + seconds + 0.05);

  const done = new Promise<void>((resolve) => { osc.onended = () => { void ctx.close(); resolve(); }; });
  return {
    seconds,
    done,
    // stop() throws only before start(), which ran above; after the end it is a no-op.
    stop: () => osc.stop(),
  };
}

/** A tone that follows whichever reading is under the pointer. Made on a click: browsers ask for one. */
export interface Needle {
  /** Sound this reading, or fall silent. */
  at(mhz: number | null): void;
  close(): void;
}

export function createNeedle(): Needle {
  const ctx = openAudio();
  const tone = ctx.createOscillator(), level = ctx.createGain();
  tone.type = "triangle";
  tone.frequency.value = PITCH * 60;
  level.gain.value = 0;
  tone.connect(level).connect(ctx.destination);
  tone.start();
  return {
    at(mhz) {
      if (mhz !== null) tone.frequency.setTargetAtTime(PITCH * (60 + (mhz / 1000) * STRETCH), ctx.currentTime, 0.02);
      level.gain.setTargetAtTime(mhz === null ? 0 : 0.16, ctx.currentTime, mhz === null ? 0.08 : 0.03);
    },
    close() { void ctx.close(); },
  };
}
