/** Home: the check itself, then a real one worth seeing, then how it works. */
import { useMemo, useState } from "preact/hooks";
import type { Log } from "../../api.ts";
import { useResource } from "../../app/useResource.ts";
import { loadDemo } from "../check/demo.ts";
import { exampleOf } from "../check/tracks.ts";
import { Check } from "./Check.tsx";
import { Proof } from "./Proof.tsx";
import { Story } from "./Story.tsx";

export function Home({ log }: { log: Log | null }) {
  const [demo] = useResource(loadDemo);
  const example = useMemo(() => (demo.status === "ready" ? exampleOf(demo.value) : null), [demo.status]);
  /** How often the example has been asked for from further down the page. */
  const [asked, setAsked] = useState(0);
  const run = () => {
    setAsked((n) => n + 1);
    document.getElementById("try")?.scrollIntoView();
  };
  return (
    <>
      <Check log={log} example={example} runExample={asked} />
      <Proof example={example} onRun={run} />
      <Story example={example} />
    </>
  );
}
