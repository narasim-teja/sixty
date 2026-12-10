/** Home: the claim on the trunk it is about, with the check itself; then how it works, in four steps. */
import { useMemo } from "preact/hooks";
import { getLog } from "../../api.ts";
import { useResource } from "../../app/useResource.ts";
import { loadDemo } from "../check/demo.ts";
import { exampleOf } from "../check/tracks.ts";
import { Check } from "./Check.tsx";
import { HowItWorks } from "./HowItWorks.tsx";

export function Home() {
  const [resource] = useResource(getLog, { everyMs: 60_000 });
  const log = resource.status === "ready" ? resource.value : null;
  const [demo] = useResource(loadDemo);
  const example = useMemo(() => (demo.status === "ready" ? exampleOf(demo.value) : null), [demo.status]);
  return (
    <>
      <Check log={log} example={example} />
      <HowItWorks log={log} example={example} />
    </>
  );
}
