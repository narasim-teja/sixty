/**
 * The grid's wander, made audible. Mains hum sits at 60 Hz, below what laptop and phone speakers play,
 * and its drift is thousandths of a hertz, far below what anyone can hear. So the tone is the hum
 * pitched up PITCH times and its drift exaggerated STRETCH times more. Played through by itself, the
 * needle crosses SPEED seconds of rings in one.
 */
export const PITCH = 8;
export const STRETCH = 50;
export const SPEED = 20;

type AudioCtor = typeof AudioContext;

function openAudio(): AudioContext {
  const Ctor: AudioCtor | undefined = window.AudioContext ?? (window as unknown as { webkitAudioContext?: AudioCtor }).webkitAudioContext;
  if (!Ctor) throw new Error("this browser can't make sound");
  return new Ctor();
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
