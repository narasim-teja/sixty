/**
 * How two carved surfaces rest on each other. The recording lies on the grid with its readings facing
 * down; it can't sink into the wood, so it sits as high as the tallest place where the two would cross.
 */

/** Height the recording rests at with its first reading over the grid's at `offset` (in readings, fractions allowed). */
export function restAt(grid: ArrayLike<number>, recording: ArrayLike<number>, offset: number): number {
  const whole = Math.floor(offset), part = offset - whole;
  let height = -Infinity;
  for (let i = 0; i < recording.length; i++) {
    const a = grid[whole + i], b = grid[whole + i + 1] ?? a;
    if (a === undefined || b === undefined) continue;
    height = Math.max(height, a + (b - a) * part - recording[i]!);
  }
  return height === -Infinity ? 0 : height;
}
