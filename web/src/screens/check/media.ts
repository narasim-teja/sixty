/**
 * How long a picked file plays, read from its own metadata in the browser (nothing is uploaded).
 * Advisory: the server measures the clip itself; null when the browser can't read this format.
 */
const PROBE_TIMEOUT_MS = 8000;

export function probeDuration(file: File): Promise<number | null> {
  return new Promise((resolve) => {
    const url = URL.createObjectURL(file);
    const media = document.createElement(file.type.startsWith("video/") ? "video" : "audio");
    const finish = (value: number | null) => {
      clearTimeout(timer);
      media.removeAttribute("src");
      media.load();
      URL.revokeObjectURL(url);
      resolve(value);
    };
    const timer = setTimeout(() => finish(null), PROBE_TIMEOUT_MS);
    media.preload = "metadata";
    media.onloadedmetadata = () => finish(Number.isFinite(media.duration) && media.duration > 0 ? media.duration : null);
    media.onerror = () => finish(null);
    media.src = url;
  });
}

/** Decoding holds the whole recording in memory: past this, the wedge stays smooth instead. */
const DECODE_MAX_BYTES = 60 * 2 ** 20;
const DECODE_RATE = 8000;

/**
 * How loud a picked file is along its length, from -1 (its quietest) to 1 (its loudest): what its wedge
 * shows until it has been checked. Read on this device. Null when the browser can't decode it; Sixty
 * may still be able to.
 */
export async function readLoudness(file: File): Promise<Float32Array | null> {
  if (file.size > DECODE_MAX_BYTES) return null;
  let audio: AudioBuffer;
  try {
    audio = await new OfflineAudioContext(1, 1, DECODE_RATE).decodeAudioData(await file.arrayBuffer());
  } catch {
    return null; // a format this browser doesn't know
  }
  return loudness(audio.getChannelData(0), audio.duration);
}

export function loudness(samples: Float32Array, seconds: number): Float32Array {
  const n = Math.round(Math.min(200, Math.max(48, seconds)));
  const each = Math.max(1, Math.floor(samples.length / n));
  const db = Float32Array.from({ length: n }, (_, i) => {
    let sum = 0;
    for (let k = i * each; k < (i + 1) * each; k++) sum += (samples[k] ?? 0) ** 2;
    return 10 * Math.log10(sum / each + 1e-9);
  });
  // The middle ninety percent spans the relief, so one knock on the table doesn't flatten the rest.
  const sorted = db.slice().sort();
  const low = sorted[Math.floor(n * 0.05)]!, high = sorted[Math.floor(n * 0.95)]!;
  const half = Math.max(3, (high - low) / 2), mid = (high + low) / 2;
  return db.map((v) => Math.min(1.1, Math.max(-1.1, (v - mid) / half)) * 0.8);
}
