/** Grid frequency in plain words. Wire units: millihertz offsets from 60 Hz. */

/** "60.012 Hz" from an offset in mHz. */
export function hz(offsetMhz: number): string {
  return `${(60 + offsetMhz / 1000).toFixed(3)} Hz`;
}

/** "12 thousandths of a hertz fast", "right on 60 Hz". */
export function offsetWords(offsetMhz: number): string {
  const m = Math.round(Math.abs(offsetMhz));
  if (m === 0) return "right on 60 Hz";
  return `${m} thousandth${m === 1 ? "" : "s"} of a hertz ${offsetMhz > 0 ? "fast" : "slow"}`;
}

/** Signed millihertz, with a true minus sign: "−12 mHz", "+3 mHz". */
export function mhz(offsetMhz: number, digits = 0): string {
  const v = offsetMhz.toFixed(digits);
  return offsetMhz > 0 ? `+${v} mHz` : offsetMhz < 0 ? `−${v.slice(1)} mHz` : `${v} mHz`;
}
