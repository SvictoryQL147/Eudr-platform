import type { Metadata } from "next";
import { CtaBand, PageIntro } from "@/components/site/Blocks";
import { PlotPhoto } from "@/components/site/PlotPhoto";
import { SiteShell } from "@/components/site/SiteShell";

const TITLE = "About | Ala Trace";
const DESCRIPTION =
  "Ala Trace is a Lagos-built traceability platform that helps Nigerian smallholder farms and exporters prove where their produce grew.";

export const metadata: Metadata = {
  title: "About",
  description: DESCRIPTION,
  alternates: { canonical: "/about" },
  openGraph: { title: TITLE, description: DESCRIPTION, url: "/about", siteName: "Ala Trace", type: "website", locale: "en_NG" },
  twitter: { card: "summary_large_image", title: TITLE, description: DESCRIPTION },
};

const CONTACT = process.env.NEXT_PUBLIC_CONTACT_EMAIL;

const BELIEFS = [
  ["The farmer comes first on the record", "Every plot starts with a named farmer who agreed to share their data. Their consent stays attached to everything that follows."],
  ["Built for the field, not the office", "Cheap Android phones, weak signal, bright sun. If it doesn't work on a farm road in Ondo, it doesn't ship."],
  ["Proof, not paperwork", "A walked boundary and a satellite check say more than a stamped form. We'd rather show the evidence than claim compliance."],
  ["Open where it counts", "Screening runs on Whisp, the open-source tool from FAO and the Forest Data Partnership, so anyone can check how a result was reached."],
];

export default function About() {
  return (
    <SiteShell>
      <PageIntro
        kicker="About Ala Trace"
        title="Ala is the Igbo word for land."
        aside={
          <PlotPhoto
            src="/photos/cocoa-farmer-woman.jpg"
            alt="A cocoa farmer seated among her trees, with ripe pods hanging beside her"
            walked
            priority
            className="aspect-[4/3] w-full"
          />
        }
      >
        <p>
          Nigeria&apos;s farm exports grow on hundreds of thousands of small plots. Buyers in Europe now need to know exactly which ones. We build the record
          that connects each bag back to its land and the farmer who works it.
        </p>
      </PageIntro>

      <section className="mx-auto grid max-w-7xl grid-cols-1 gap-12 px-5 py-20 sm:px-8 lg:grid-cols-[1fr_1.4fr] lg:gap-20">
        <h2 className="max-w-[18ch] font-display text-[2.1rem] font-semibold leading-[1.1] text-[#0E2F22]">Why we started with cocoa</h2>
        <div className="space-y-5 text-[16px] leading-relaxed text-muted-foreground">
          <p>
            The EU deforestation regulation applies to large and medium operators from 30 December 2026. Cocoa is one of Nigeria&apos;s biggest agricultural
            exports, and most of it reaches the port through buying agents and cooperatives, far from the farms where it grew.
          </p>
          <p>
            Exporters who can&apos;t show plot-level evidence risk losing their EU buyers. Exporters who can are worth more to them. Ala Trace is built so that a
            Nigerian cooperative can produce that evidence itself, without a foreign consultant in the loop.
          </p>
        </div>
      </section>

      <section className="border-y border-border bg-background">
        <div className="mx-auto max-w-7xl px-5 py-20 sm:px-8">
          <h2 className="font-display text-[2.1rem] font-semibold leading-[1.1] text-[#0E2F22]">What we hold to</h2>
          <dl className="mt-10 grid grid-cols-1 gap-x-16 md:grid-cols-2">
            {BELIEFS.map(([t, b]) => (
              <div key={t} className="border-t border-border py-6">
                <dt className="font-semibold">{t}</dt>
                <dd className="mt-1.5 text-[15px] leading-relaxed text-muted-foreground">{b}</dd>
              </div>
            ))}
          </dl>
        </div>
      </section>

      <section className="mx-auto grid max-w-7xl grid-cols-1 gap-12 px-5 py-20 sm:px-8 lg:grid-cols-[1fr_1.4fr] lg:gap-20">
        <h2 className="font-display text-[2.1rem] font-semibold leading-[1.1] text-[#0E2F22]">Talk to us</h2>
        <div className="space-y-4 text-[16px] leading-relaxed text-muted-foreground">
          <p>We work from Lagos with exporters, cooperatives, field teams and the EU companies that buy from them.</p>
          {CONTACT && (
            <p>
              Email{" "}
              <a href={`mailto:${CONTACT}`} className="font-semibold text-primary underline underline-offset-4">
                {CONTACT}
              </a>
              .
            </p>
          )}
        </div>
      </section>

      <CtaBand
        title="Start with one shipment."
        body="We check the plot data behind it for free and show you what an EU buyer's system would reject."
        className="pt-0"
      />
    </SiteShell>
  );
}
