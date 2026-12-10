/**
 * One icon set, drawn for this app: 20-unit grid, 1.75 stroke, round joins. Icons always sit next to
 * words; on their own they are decorative (aria-hidden) unless given a label.
 */
import type { JSX } from "preact";

const PATHS = {
  check: <path d="M4.5 10.5l3.5 3.5 7.5-8" />,
  question: (
    <>
      <path d="M7.6 7.6a2.5 2.5 0 114 2.1c-.9.6-1.6 1.1-1.6 2.3" />
      <circle cx="10" cy="15" r="0.4" fill="currentColor" />
    </>
  ),
  info: (
    <>
      <circle cx="10" cy="10" r="7.5" />
      <path d="M10 9v5" />
      <circle cx="10" cy="6.4" r="0.4" fill="currentColor" />
    </>
  ),
  warn: (
    <>
      <path d="M10 3.2l7.3 12.6H2.7z" />
      <path d="M10 8.2v3.6" />
      <circle cx="10" cy="14" r="0.4" fill="currentColor" />
    </>
  ),
  copy: (
    <>
      <rect x="7" y="7" width="9.5" height="9.5" rx="1.8" />
      <path d="M13 4.6v-.4A1.7 1.7 0 0011.3 2.5H4.2a1.7 1.7 0 00-1.7 1.7v7.1A1.7 1.7 0 004.2 13h.4" />
    </>
  ),
  upload: (
    <>
      <path d="M10 13V3.5m-4 4L10 3.5l4 4" />
      <path d="M3.5 12.5v2.3a1.7 1.7 0 001.7 1.7h9.6a1.7 1.7 0 001.7-1.7v-2.3" />
    </>
  ),
  file: (
    <>
      <path d="M11.5 2.5H5.2a1.7 1.7 0 00-1.7 1.7v11.6a1.7 1.7 0 001.7 1.7h9.6a1.7 1.7 0 001.7-1.7V7.5z" />
      <path d="M11.5 2.5v5h5" />
    </>
  ),
  wave: <path d="M1.5 10c1.4 0 1.4-4.5 2.8-4.5S5.7 14.5 7.1 14.5 8.5 5.5 9.9 5.5s1.4 9 2.8 9 1.4-9 2.8-9 1.4 4.5 2.8 4.5" />,
} as const;

export type IconName = keyof typeof PATHS;

export function Icon({ name, label, size = 20, class: cls }: {
  name: IconName;
  label?: string;
  size?: number;
  class?: string;
}): JSX.Element {
  return (
    <svg
      class={cls}
      width={size}
      height={size}
      viewBox="0 0 20 20"
      fill="none"
      stroke="currentColor"
      stroke-width="1.75"
      stroke-linecap="round"
      stroke-linejoin="round"
      role={label ? "img" : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : "true"}
      focusable="false"
    >
      {PATHS[name]}
    </svg>
  );
}
