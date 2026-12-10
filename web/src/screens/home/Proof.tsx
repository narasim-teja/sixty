/**
 * The site's own experiment, before any explanation: what two copies of one recording say about
 * themselves, and what Sixty said about both. The dates are the files' own (`creation_time`); both
 * answers are from real checks (METHOD.md, "Measured").
 */
import { clock } from "../../format/time.ts";
import { Button } from "../../ui/Button.tsx";
import type { Example } from "../check/tracks.ts";
import { Slab } from "./slab/Slab.tsx";

/** When each copy of the file says it was made: the phone's stamp, and the one WhatsApp put over it. */
const PHONE_UNIX = 1796520337;
const WHATSAPP_UNIX = 1796520899;

export function Proof({ example, onRun }: { example: Example | null; onRun: () => void }) {
  const answer = example?.startUnix ?? null;
  return (
    <section aria-labelledby="proof-title" class="pt-20 pb-16 sm:pt-28">
      <div class="mx-auto grid max-w-wide px-4 sm:px-6 gap-x-16 gap-y-12 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        <div>
          <h2 id="proof-title" class="type-title">Three minutes of a desk fan.</h2>
          <div class="mt-5 max-w-[32rem] space-y-4 text-ink-2 sm:text-lg">
            <p>We put an iPhone next to a fan and pressed record. Sixty got the sound, 11 hours of grid to search, and no date. It was one second off.</p>
            <p>Then we sent the recording through WhatsApp, which stamped a new time on the file. Sixty gave the same answer.</p>
          </div>
          <p class="mt-8"><Button size="lg" onClick={onRun}>Run it yourself</Button></p>
        </div>
        {answer !== null && (
          <table class="w-full self-start text-left">
            <thead class="text-sm text-ink-2">
              <tr>
                <th scope="col" class="w-1/2 pb-3 font-normal">What the file says</th>
                <th scope="col" class="w-1/2 pb-3 font-normal">What Sixty says</th>
              </tr>
            </thead>
            <tbody>
              <Copy from="Straight from the phone" file={PHONE_UNIX} answer={answer} />
              <Copy from="After WhatsApp" file={WHATSAPP_UNIX} answer={answer} wrong />
            </tbody>
          </table>
        )}
      </div>
      {example && <div class="mt-14"><Slab example={example} /></div>}
    </section>
  );
}

function Copy({ from, file, answer, wrong = false }: { from: string; file: number; answer: number; wrong?: boolean }) {
  const time = "num text-[clamp(1.5rem,1rem+2.3vw,3rem)] leading-none font-light tracking-[-0.03em] whitespace-nowrap";
  return (
    <>
      <tr><th scope="rowgroup" colSpan={2} class="border-t border-line pt-5 text-sm font-semibold">{from}</th></tr>
      <tr>
        <td class="pt-3 pr-3 pb-6 align-top">
          <span class={`${time} block py-4 ${wrong ? "text-muted line-through decoration-1" : ""}`}>{clock(file)}</span>
        </td>
        <td class="pt-3 pb-6 align-top">
          <span class={`${time} block rounded-sm bg-gold px-3 py-4 text-on-gold sm:px-5`}>{clock(answer)}</span>
        </td>
      </tr>
    </>
  );
}
