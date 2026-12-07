import type { Metadata } from "next";
import { CropField } from "@/components/landing/CropField";
import { CtaBand, PageIntro } from "@/components/site/Blocks";
import { PlotPhoto } from "@/components/site/PlotPhoto";
import { CHECK_HREF, SiteShell } from "@/components/site/SiteShell";

const TITLE = "Crops | Ala Trace";
const DESCRIPTION =
  "Ala Trace traces cocoa today, with rubber and palm oil ready to switch on, and coffee, cashew, sesame, ginger, shea and hibiscus on the roadmap for Nigerian farm exports.";

export const metadata: Metadata = {
  title: "Crops",
  description: DESCRIPTION,
  alternates: { canonical: "/crops" },
  openGraph: { title: TITLE, description: DESCRIPTION, url: "/crops", siteName: "Ala Trace", type: "website", locale: "en_NG" },
  twitter: { card: "summary_large_image", title: TITLE, description: DESCRIPTION },
};

const ROWS = [
  {
    src: "/photos/cocoa-beans-sack.jpg",
    alt: "Dried cocoa beans in an open jute sack",
    name: "Cocoa",
    status: "Live now",
    live: true,
    b: "The full path: farmers, plots, GPS walks, satellite screening, collections, batches, shipments, risk assessment and the buyer's evidence pack. Built around the EU deforestation regulation, which reaches cocoa first.",
  },
  {
    src: "/photos/palm-oil-fruit.jpg",
    alt: "A heap of freshly harvested oil palm fruit bunches",
    name: "Palm oil and rubber",
    status: "Ready to switch on",
    live: false,
    b: "Both are EUDR commodities. Their rules and yield limits are already in Ala Trace, so an exporter can start the same day a cooperative signs up.",
  },
  {
    src: "/photos/cashew.jpg",
    alt: "Two cashew apples with their nuts hanging from a branch",
    name: "Cashew, sesame, ginger and shea",
    status: "On the roadmap",
    live: false,
    b: "Not covered by the EUDR, but buyers increasingly ask where they come from. The same farmer, plot and collection record proves origin for any market.",
  },
];

export default function Crops() {
  return (
    <SiteShell>
      <PageIntro
        kicker="Crops"
        title="Cocoa first. Every crop that grows on a plot, next."
        aside={
          <PlotPhoto
            src="/photos/cocoa-farmer-harvest.jpg"
            alt="A farmer checking ripe cocoa pods on his trees"
            walked
            priority
            className="aspect-[4/3] w-full"
          />
        }
      >
        <p>
          Knowing the farmer, mapping the plot and proving where each bag came from is the same work for any farm produce. We started where the deadline is.
        </p>
      </PageIntro>

      <section className="mx-auto max-w-7xl px-5 py-20 sm:px-8">
        <ul className="space-y-16">
          {ROWS.map((r, i) => (
            <li key={r.name} className="grid grid-cols-1 items-center gap-8 md:grid-cols-[0.9fr_1.1fr] md:gap-14">
              <PlotPhoto src={r.src} alt={r.alt} shape={i + 1} walked={r.live} muted={!r.live} sizes="(min-width: 768px) 45vw, 100vw" className="aspect-[4/3] w-full" />
              <div>
                <p className={r.live ? "text-sm font-semibold text-primary" : "text-sm font-medium text-muted-foreground"}>{r.status}</p>
                <h2 className="mt-2 font-display text-[2rem] font-semibold leading-[1.12] text-[#0E2F22]">{r.name}</h2>
                <p className="mt-4 max-w-[52ch] text-[16px] leading-relaxed text-muted-foreground">{r.b}</p>
              </div>
            </li>
          ))}
        </ul>
      </section>

      <section className="border-y border-border bg-background">
        <div className="mx-auto max-w-7xl px-5 py-20 sm:px-8">
          <h2 className="max-w-[24ch] font-display text-[2.1rem] font-semibold leading-[1.1] text-[#0E2F22]">Every crop, and where it stands</h2>
          <div className="mt-10">
            <CropField contactHref={CHECK_HREF} />
          </div>
        </div>
      </section>

      <CtaBand title="Export a crop we haven't listed?" body="Tell us what you grow and where it goes. The crops our exporters ask for come next." />
    </SiteShell>
  );
}
