import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { BriefDemo } from "@/components/brief-demo";
import { DemoButton } from "@/components/demo-button";
import { Logo } from "@/components/logo";
import { LinkButton } from "@/components/ui";

const STEPS = [
  ["Read the message", "Paste what the client wrote. Each point is sorted into confirmed, unclear, missing or contradictory, next to the words it came from."],
  ["Practise the call", "Rehearse with a simulated client who hesitates and leaves things undecided. You get a list of what you forgot to ask."],
  ["Map the project", "Requirements become a dependency map you can edit. Agreed work and suggestions never look alike."],
  ["Test every change", "Change one decision and see what it touches, why, and what becomes unnecessary. Nothing moves until you approve it."],
  ["Watch the scope", "Vague wording, loose deadlines and quiet extra requests are listed as risks, each with a question to ask."],
];
const CHAIN: [string, string, string][] = [
  ["Payment Gateway", "Replaced by WhatsApp Ordering", "conflict"],
  ["Payment Confirmation", "Cannot work without the gateway", "conflict"],
  ["Inventory", "Stock is reduced once payment is confirmed", "unclear"],
  ["Shopping Cart", "Checks that items are in stock", "unclear"],
];

export default function Landing() {
  return (
    <>
      <header className="mx-auto flex max-w-6xl items-center justify-between px-5 py-5">
        <Link href="/" aria-label="BriefReady home"><Logo /></Link>
        <nav className="flex items-center gap-1 sm:gap-2"><LinkButton variant="ghost" href="/login">Sign in</LinkButton><LinkButton href="/signup">Create account</LinkButton></nav>
      </header>
      <main>
        <section className="mx-auto grid max-w-6xl items-center gap-x-14 gap-y-10 px-5 pb-20 pt-10 lg:grid-cols-[1fr_1.1fr] lg:pt-16">
          <div>
            <h1 className="text-[2.6rem] font-bold leading-[1.05] tracking-[-0.03em] sm:text-[3.4rem]">Turn vague ideas into clear project requirements.</h1>
            <p className="mt-5 max-w-lg text-lg text-muted">BriefReady separates what your client said from what you assumed, before the difference costs you a rebuild.</p>
            <div className="mt-7 flex flex-wrap items-start gap-3"><DemoButton /><LinkButton variant="outline" href="/signup">Create account</LinkButton></div>
            <p className="mt-3 text-sm text-muted">The demo needs no account. It uses sample data and is deleted after 24 hours.</p>
          </div>
          <BriefDemo />
        </section>

        <section className="bg-ink text-white">
          <div className="mx-auto grid max-w-6xl gap-x-14 gap-y-10 px-5 py-20 lg:grid-cols-2">
            <div>
              <h2 className="text-3xl leading-tight sm:text-4xl">“Actually, let customers order on WhatsApp.”</h2>
              <p className="mt-4 max-w-md text-white/70">One sentence from the client reaches the shopping cart three steps away. BriefReady follows the dependencies in your map and shows the whole route, so you can price the change before you agree to it.</p>
            </div>
            <ol className="border-l border-white/20">
              {CHAIN.map(([name, why, tone]) => (
                <li key={name} className="relative py-3 pl-7">
                  <span className={`absolute -left-[5px] top-5 size-2.5 rounded-full ${tone === "conflict" ? "bg-[#ff7b82]" : "bg-mark"}`} aria-hidden />
                  <p className="text-lg font-semibold">{name}</p><p className="text-sm text-white/65">{why}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        <section className="mx-auto max-w-6xl px-5 py-20">
          <h2 className="max-w-lg text-3xl leading-tight">From first message to signed-off specification</h2>
          <ol className="mt-10 divide-y divide-line border-y border-line">
            {STEPS.map(([title, body], i) => (
              <li key={title} className="grid gap-x-8 gap-y-1 py-5 sm:grid-cols-[2rem_15rem_1fr]">
                <span className="font-semibold tabular-nums text-faint">{i + 1}</span><h3 className="text-lg">{title}</h3><p className="max-w-xl text-muted">{body}</p>
              </li>
            ))}
          </ol>
        </section>

        <section className="mx-auto max-w-6xl px-5 pb-24">
          <div className="grid items-center gap-8 rounded-2xl bg-mark px-7 py-12 sm:px-12 lg:grid-cols-[1.4fr_1fr]">
            <div><h2 className="text-3xl leading-tight">A guess can never become a requirement.</h2>
              <p className="mt-3 max-w-xl text-ink/75">Only items backed by the client’s own words can be approved. Practice conversations are kept apart, and a pasted simulator reply is refused.</p></div>
            <div className="flex flex-wrap gap-3 lg:justify-end"><DemoButton variant="outline">Open the sample project</DemoButton><LinkButton href="/signup">Start with your own brief <ArrowRight size={16} /></LinkButton></div>
          </div>
        </section>
      </main>
      <footer className="border-t border-line"><div className="mx-auto flex max-w-6xl flex-wrap justify-between gap-3 px-5 py-7 text-sm text-muted"><p>BriefReady by ByteForce: Vanshika Sharda and Lakshay Munjal</p><p>Text is sent to OpenAI only if live AI is enabled and you agree.</p></div></footer>
    </>
  );
}
