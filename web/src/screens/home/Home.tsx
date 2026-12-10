/** Home: the claim with a real clip finding its second, how it works in four lines, and the check itself. */
import { getLog } from "../../api.ts";
import { useResource } from "../../app/useResource.ts";
import { Hero } from "./Hero.tsx";
import { HowItWorks } from "./HowItWorks.tsx";
import { TryIt } from "./TryIt.tsx";

export function Home() {
  const [resource] = useResource(getLog, { everyMs: 60_000 });
  const log = resource.status === "ready" ? resource.value : null;
  return (
    <>
      <Hero log={log} />
      <HowItWorks />
      <TryIt log={log} />
    </>
  );
}
