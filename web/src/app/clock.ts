/** The page's clock, one tick a second, for "2 minutes ago" and countdowns. */
import { signal } from "@preact/signals";

export const now = signal(Math.floor(Date.now() / 1000));
setInterval(() => { now.value = Math.floor(Date.now() / 1000); }, 1000);
