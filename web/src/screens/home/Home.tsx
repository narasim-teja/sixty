/** Home: the claim on the trunk it is about, with the check itself; then how it works. */
import { useMemo } from "preact/hooks";
import type { Log } from "../../api.ts";
import { useResource } from "../../app/useResource.ts";
import { loadDemo } from "../check/demo.ts";
import { exampleOf } from "../check/tracks.ts";
import { Check } from "./Check.tsx";
import { Story } from "./Story.tsx";

export function Home({ log }: { log: Log | null }) {
  const [demo] = useResource(loadDemo);
  const example = useMemo(() => (demo.status === "ready" ? exampleOf(demo.value) : null), [demo.status]);
  return (
    <>
      <Check log={log} example={example} />
      <Story example={example} />
    </>
  );
}
