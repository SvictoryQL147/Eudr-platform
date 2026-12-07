import type { Metadata } from "next";
import { CtaBand, PageIntro } from "@/components/site/Blocks";
import { EvidenceSample } from "@/components/site/EvidenceSample";
import { PlotPhoto } from "@/components/site/PlotPhoto";
import { SiteShell } from "@/components/site/SiteShell";

const TITLE = "For EU buyers | Ala Trace";
const DESCRIPTION =
  "What EU cocoa importers receive from Nigerian suppliers on Ala Trace: plot GeoJSON checked against the EU Information System's rules, a locked evidence pack and a private link with no account to create.";

export const metadata: Metadata = {
  title: "For EU buyers",
  description: DESCRIPTION,
  alternates: { canonical: "/buyers" },
  openGraph: { title: TITLE, description: DESCRIPTION, url: "/buyers", siteName: "Ala Trace", type: "website", locale: "en_NG" },
  twitter: { card: "summary_large_image", title: TITLE, description: DESCRIPTION },
};

const RECEIVE = [
  ["No account needed", "A private link from your supplier, which they can revoke at any time."],
  ["The file for the EU system", "A plot GeoJSON already checked against the EU Information System's rules, with six-decimal coordinates."],
  ["The full evidence pack", "Readable on screen, printable as PDF and downloadable as data."],
  ["Your reference goes back", "Once you've filed the due diligence statement, send its reference number through the same page."],
];

const NEEDS = [
  ["Where it grew", "The location of every plot the product came from, as points or boundaries."],
  ["What and how much", "The quantity, the HS code and the country of production."],
  ["Why the risk is negligible", "Enough supporting information to show no forest was cleared on those plots after 31 December 2020."],
  ["That it was legal", "Evidence the product was produced under the laws of the country it came from."],
];

export default function Buyers() {
  return (
    <SiteShell>
      <PageIntro
        kicker="For EU importers and traders"
        title="Plot-level evidence from Nigeria, in the form you file."
        aside={
          <PlotPhoto
            src="/photos/cocoa-warehouse.jpg"
            alt="Workers loading jute sacks of cocoa onto a pallet in a warehouse"
            walked
            priority
            className="aspect-[4/3] w-full"
          />
        }
      >
        <p>
          Under the EUDR, the company placing cocoa on the EU market files the due diligence statement, and can only do it with farm-level evidence from its
          suppliers. Ala Trace is how your Nigerian exporters hand that evidence over.
        </p>
      </PageIntro>

      <section className="mx-auto grid max-w-7xl grid-cols-1 gap-14 px-5 py-20 sm:px-8 lg:grid-cols-[1fr_1.2fr] lg:gap-20">
        <div>
          <h2 className="font-display text-[2.1rem] font-semibold leading-[1.1] text-[#0E2F22]">What you receive</h2>
          <p className="mt-4 max-w-[44ch] leading-relaxed text-muted-foreground">Your supplier declares the shipment and sends you one link.</p>
        </div>
        <dl className="divide-y divide-border border-y border-border">
          {RECEIVE.map(([t, b]) => (
            <div key={t} className="grid grid-cols-1 gap-1 py-5 sm:grid-cols-[13rem_1fr] sm:gap-6">
              <dt className="font-semibold">{t}</dt>
              <dd className="text-[15px] leading-relaxed text-muted-foreground">{b}</dd>
            </div>
          ))}
        </dl>
      </section>

      <section className="border-y border-border bg-background">
        <div className="mx-auto grid max-w-7xl grid-cols-1 items-center gap-14 px-5 py-20 sm:px-8 lg:grid-cols-[1fr_1.3fr]">
          <div>
            <h2 className="font-display text-[2.1rem] font-semibold leading-[1.1] text-[#0E2F22]">Frozen the moment it&apos;s declared.</h2>
            <p className="mt-5 max-w-[46ch] leading-relaxed text-muted-foreground">
              Every plot behind the shipment, its walk, its satellite screening and the signed risk assessment, in one dated record. After declaration nobody can
              edit it, your supplier included, so what you filed is what an authority will see.
            </p>
          </div>
          <EvidenceSample />
        </div>
      </section>

      <section className="mx-auto max-w-7xl px-5 py-20 sm:px-8">
        <h2 className="max-w-[24ch] font-display text-[2.1rem] font-semibold leading-[1.1] text-[#0E2F22]">What the regulation asks you to hold</h2>
        <p className="mt-4 max-w-[60ch] text-sm text-muted-foreground">
          A summary, not legal advice. Check your obligations under Regulation (EU) 2023/1115 as amended with a qualified adviser.
        </p>
        <dl className="mt-10 grid grid-cols-1 gap-x-16 md:grid-cols-2">
          {NEEDS.map(([t, b]) => (
            <div key={t} className="border-t border-border py-6">
              <dt className="font-semibold">{t}</dt>
              <dd className="mt-1.5 text-[15px] leading-relaxed text-muted-foreground">{b}</dd>
            </div>
          ))}
        </dl>
      </section>

      <CtaBand
        title="Buying from Nigerian exporters who aren't ready yet?"
        body="Introduce us. We'll check one of their shipments for free and show both of you what the EU system would reject."
        className="pt-0"
      />
    </SiteShell>
  );
}
