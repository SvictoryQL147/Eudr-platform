import type { Metadata } from "next";
import Link from "next/link";
import { DeadlineClock, WalkCompare } from "@/components/landing/ControlRoom";
import { FaqItem } from "@/components/landing/Interactive";
import { EvidenceSample } from "@/components/site/EvidenceSample";
import { BTN_OUTLINE, BTN_PRIMARY, CtaBand } from "@/components/site/Blocks";
import { Contours } from "@/components/site/Contours";
import { PlotPhoto } from "@/components/site/PlotPhoto";
import { CHECK_HREF, SiteShell } from "@/components/site/SiteShell";

const APP = process.env.NEXT_PUBLIC_APP_NAME || "Ala Trace";
const CONTACT = process.env.NEXT_PUBLIC_CONTACT_EMAIL;

/** Farm to port, in four photographs. */
const JOURNEY = [
  { src: "/photos/cocoa-farmer-harvest.jpg", alt: "A farmer checking ripe cocoa pods on his trees", t: "Know the farmer", b: "Register each farmer with their consent, on a phone, even with no signal." },
  { src: "/photos/farm-plot-boundary.jpg", alt: "A cleared farm plot staked out at the edge of the forest", t: "Walk the plot", b: "Map the boundary, walk it with GPS and screen it for forest loss since 2020." },
  { src: "/photos/cocoa-beans-drying.jpg", alt: "A hand turning dried cocoa beans on the floor", t: "Weigh every bag", b: "Each kilogram bought is linked to the plot it grew on, with yield limits checked." },
  { src: "/photos/cocoa-warehouse.jpg", alt: "Workers loading jute sacks of cocoa onto a pallet in a warehouse", t: "Ship with proof", b: "Declare the shipment and send your EU buyer a locked evidence pack." },
];

const CROPS = [
  { src: "/photos/cocoa-beans-sack.jpg", alt: "Dried cocoa beans in an open jute sack", name: "Cocoa", status: "Live now", live: true },
  { src: "/photos/palm-oil-fruit.jpg", alt: "A heap of freshly harvested oil palm fruit bunches", name: "Palm oil and rubber", status: "Ready to switch on", live: false },
  { src: "/photos/cashew.jpg", alt: "Two cashew apples with their nuts hanging from a branch", name: "Cashew, sesame, ginger, shea", status: "On the roadmap", live: false },
];

const SITE = process.env.NEXT_PUBLIC_SITE_URL || "https://alatrace.app";

export const metadata: Metadata = { alternates: { canonical: "/" } };

/** Tells Google who we are and which logo to show next to the site. */
const JSON_LD = {
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "Organization",
      "@id": `${SITE}/#organization`,
      name: APP,
      url: SITE,
      logo: { "@type": "ImageObject", url: `${SITE}/logo-512.png`, width: 512, height: 512 },
      ...(CONTACT ? { email: CONTACT } : {}),
      areaServed: "NG",
    },
    {
      "@type": "WebSite",
      "@id": `${SITE}/#website`,
      url: SITE,
      name: APP,
      publisher: { "@id": `${SITE}/#organization` },
    },
    {
      "@type": "SoftwareApplication",
      name: APP,
      applicationCategory: "BusinessApplication",
      operatingSystem: "Web, Android, iOS",
      url: SITE,
      description:
        "Farm-to-export traceability for African agricultural exports, starting with EUDR compliance for cocoa: farm mapping, GPS boundary walks, deforestation screening, risk assessments and buyer-ready evidence packs. Rubber and palm oil supported; coffee, cashew, sesame, ginger and shea planned.",
      publisher: { "@id": `${SITE}/#organization` },
    },
  ],
};

export default function Landing() {
  return (
    <SiteShell>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(JSON_LD) }} />

      {/* hero */}
      <section className="relative overflow-hidden">
        <Contours className="pointer-events-none absolute inset-0 h-full w-full text-primary/[0.07]" />
        <div className="relative mx-auto grid max-w-7xl grid-cols-1 items-center gap-12 px-5 pb-16 pt-10 sm:px-8 lg:grid-cols-[0.9fr_1.1fr] lg:gap-16 lg:pb-24 lg:pt-16">
          <div>
            <p className="inline-flex rounded-full bg-accent px-3.5 py-1.5 text-sm font-medium text-primary">Built in Lagos, starting with EUDR-ready cocoa</p>
            <h1 className="mt-6 max-w-[14ch] font-display text-[2.8rem] font-semibold leading-[1.03] tracking-[-0.015em] text-[#0E2F22] sm:text-[4rem]">
              Every bag of cocoa, traced to the farm it grew on.
            </h1>
            <p className="mt-6 max-w-[50ch] text-[17px] leading-relaxed text-muted-foreground">
              {APP} maps and walks every plot behind a shipment, screens it for forest loss since 2020, and hands your EU buyer an evidence pack they can file
              first time.
            </p>
            <div className="mt-9 flex flex-wrap gap-3">
              <a href={CHECK_HREF} data-track="generate_lead" className={BTN_PRIMARY}>
                Check one shipment free
              </a>
              <Link href="/how-it-works" className={BTN_OUTLINE}>
                See how it works
              </Link>
            </div>
            <p className="mt-6 text-sm text-muted-foreground">Works offline in the field. Nothing to install.</p>
          </div>

          <div className="relative pb-10 pl-0 sm:pl-8">
            <PlotPhoto
              src="/photos/cocoa-farmer-woman.jpg"
              alt="A cocoa farmer seated among her trees, with ripe pods hanging beside her"
              walked
              priority
              sizes="(min-width: 1024px) 55vw, 100vw"
              className="aspect-[4/3.2] w-full"
            />
            <div className="absolute bottom-0 left-0 w-[min(300px,82%)] rounded-xl border border-border bg-white p-4 shadow-pop sm:left-0">
              <div className="flex items-baseline justify-between gap-3">
                <p className="font-display text-[17px] font-semibold">Adebayo&apos;s farm</p>
                <p className="font-mono text-[11px] text-muted-foreground">7.1024 N 5.1137 E</p>
              </div>
              <dl className="mt-3 space-y-2 text-sm">
                {[
                  ["Boundary walked", "98.6% match"],
                  ["Forest check, 2020", "Low risk"],
                  ["Farmer consent", "Signed"],
                ].map(([t, v]) => (
                  <div key={t} className="flex justify-between gap-3">
                    <dt className="text-muted-foreground">{t}</dt>
                    <dd className="font-semibold text-primary">{v}</dd>
                  </div>
                ))}
              </dl>
              <p className="mt-3 text-xs text-muted-foreground">Sample data</p>
            </div>
          </div>
        </div>
      </section>

      {/* deadline */}
      <section className="border-y border-border bg-accent">
        <div className="mx-auto flex max-w-7xl flex-col gap-8 px-5 py-10 sm:px-8 lg:flex-row lg:items-center lg:justify-between">
          <div className="max-w-[40ch]">
            <p className="font-display text-2xl font-semibold leading-snug text-[#0E2F22]">Large and medium EU operators must comply from 30 December 2026.</p>
            <p className="mt-2 text-sm text-muted-foreground">Micro and small operators follow on 30 June 2027. Their buyers are asking exporters for plot evidence now.</p>
          </div>
          <DeadlineClock />
        </div>
      </section>

      {/* journey */}
      <section className="mx-auto max-w-7xl px-5 py-20 sm:px-8 lg:py-24">
        <div className="flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
          <h2 className="max-w-[20ch] font-display text-[2.3rem] font-semibold leading-[1.1] text-[#0E2F22]">From the farm in Ondo to the port in Apapa.</h2>
          <Link href="/how-it-works" className="text-[15px] font-semibold text-primary underline-offset-4 hover:underline">
            How each step works
          </Link>
        </div>
        <ol className="mt-12 grid grid-cols-1 gap-x-6 gap-y-10 sm:grid-cols-2 lg:grid-cols-4">
          {JOURNEY.map((j, i) => (
            <li key={j.t}>
              <PlotPhoto src={j.src} alt={j.alt} shape={i + 1} sizes="(min-width: 1024px) 25vw, (min-width: 640px) 50vw, 100vw" className="aspect-[4/3] w-full" />
              <p className="mt-5 text-sm font-semibold text-primary">Step {i + 1}</p>
              <p className="mt-1 font-display text-xl font-semibold">{j.t}</p>
              <p className="mt-2 text-[15px] leading-relaxed text-muted-foreground">{j.b}</p>
            </li>
          ))}
        </ol>
      </section>

      {/* the evidence pack */}
      <section className="border-y border-border bg-background">
        <div className="mx-auto grid max-w-7xl grid-cols-1 items-center gap-14 px-5 py-20 sm:px-8 lg:grid-cols-[1fr_1.3fr] lg:py-24">
          <div>
            <h2 className="font-display text-[2.3rem] font-semibold leading-[1.1] text-[#0E2F22]">A record that holds up when the authority asks.</h2>
            <p className="mt-5 max-w-[46ch] leading-relaxed text-muted-foreground">
              Not a dashboard screenshot. A signed, dated record of where every kilogram came from, frozen the moment you declare it, ready to print or hand to
              an auditor.
            </p>
            <ul className="mt-8 divide-y divide-border border-y border-border">
              {[
                ["22", "checks run on every shipment before it can be declared"],
                ["11", "risk criteria, each with a written finding"],
                ["6", "decimal places on every coordinate, as the EU system requires"],
                ["1", "private link for the buyer, which you can revoke"],
              ].map(([n, l]) => (
                <li key={l} className="flex items-baseline gap-5 py-3.5">
                  <span className="w-8 flex-none text-right font-display text-xl font-semibold tabular-nums text-primary">{n}</span>
                  <span className="text-[15px] text-muted-foreground">{l}</span>
                </li>
              ))}
            </ul>
            <Link href="/buyers" className="mt-8 inline-block text-[15px] font-semibold text-primary underline-offset-4 hover:underline">
              What your EU buyer receives
            </Link>
          </div>

          <EvidenceSample />
        </div>
      </section>

      {/* WalkProof: the page's one dark moment */}
      <section className="relative overflow-hidden bg-[#0E2F22] text-white">
        <Contours className="pointer-events-none absolute inset-0 h-full w-full text-white/[0.06]" />
        <div className="relative mx-auto grid max-w-7xl grid-cols-1 items-center gap-14 px-5 py-20 sm:px-8 lg:grid-cols-[1.1fr_1fr] lg:py-28">
          <div className="rounded-xl border border-white/10 bg-white/[0.03] p-6">
            <WalkCompare tone="dark" />
            <div className="mt-4 grid grid-cols-3 gap-4 border-t border-white/10 pt-4 text-sm">
              {[
                ["98.6%", "boundary overlap"],
                ["3.1 m", "average GPS accuracy"],
                ["14 min", "walking time"],
              ].map(([v, l]) => (
                <div key={l}>
                  <p className="font-display text-2xl font-semibold tabular-nums text-white">{v}</p>
                  <p className="text-xs text-white/65">{l}</p>
                </div>
              ))}
            </div>
            <p className="mt-3 text-xs text-white/65">Sample walk</p>
          </div>
          <div>
            <p className="text-sm font-semibold text-[#E3B04B]">WalkProof</p>
            <h2 className="mt-3 font-display text-[2.3rem] font-semibold leading-[1.1] sm:text-[2.6rem]">A boundary someone actually walked.</h2>
            <p className="mt-5 max-w-[48ch] leading-relaxed text-white/75">
              Anyone can draw a shape on a map. A field agent walks each plot with GPS, and {APP} checks the track against the drawing for overlap, walking
              speed, timing and signal accuracy. Faked or copied tracks don&apos;t pass.
            </p>
            <p className="mt-4 max-w-[48ch] leading-relaxed text-white/75">
              It closes the gap buyers worry about most: cocoa arriving through buying agents from plots nobody can vouch for.
            </p>
          </div>
        </div>
      </section>

      {/* crops */}
      <section id="crops" className="scroll-mt-20 bg-background">
        <div className="mx-auto max-w-7xl px-5 py-20 sm:px-8 lg:py-24">
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-[1fr_1fr] lg:items-end lg:gap-16">
            <h2 className="max-w-[18ch] font-display text-[2.3rem] font-semibold leading-[1.1] text-[#0E2F22]">Cocoa first. Every crop that grows on a plot, next.</h2>
            <p className="max-w-[52ch] leading-relaxed text-muted-foreground">
              The work is the same for any farm produce: know the farmer, map the plot, and prove where each bag came from. We start with cocoa because the EU
              rule reaches it first.
            </p>
          </div>
          <div className="mt-12 grid grid-cols-1 gap-6 md:grid-cols-4">
            {CROPS.map((c, i) => (
              <div key={c.name} className={i === 0 ? "md:col-span-2" : ""}>
                <PlotPhoto src={c.src} alt={c.alt} shape={i + 3} walked={c.live} muted={!c.live} sizes="(min-width: 768px) 50vw, 100vw" className="aspect-[4/3] w-full md:aspect-auto md:h-72" />
                <p className="mt-4 text-[15px]">
                  <span className="font-semibold">{c.name}</span>{" "}
                  <span className={c.live ? "font-medium text-primary" : "text-muted-foreground"}>{c.status}</span>
                </p>
              </div>
            ))}
          </div>
          <Link href="/crops" className="mt-10 inline-block text-[15px] font-semibold text-primary underline-offset-4 hover:underline">
            Every crop and when it arrives
          </Link>
        </div>
      </section>

      <CtaBand
        title="Send us one shipment. We'll show you what the EU system would reject."
        body="We check the plot data behind one shipment, fix what's wrong and walk you through its evidence pack. Free, no contract, no card."
      />

      <section id="faq" className="scroll-mt-20 border-t border-border">
        <div className="mx-auto grid max-w-7xl grid-cols-1 gap-10 px-5 py-20 sm:px-8 lg:grid-cols-[1fr_1.7fr]">
          <div>
            <h2 className="font-display text-[2rem] font-semibold leading-tight text-[#0E2F22]">Questions exporters ask</h2>
            <p className="mt-4 max-w-[36ch] text-sm leading-relaxed text-muted-foreground">
              Not legal advice. Confirm your obligations with your buyer and a qualified adviser.
            </p>
          </div>
          <div className="border-t border-border">
              <FaqItem q="When does the EUDR start to apply?">
                From 30 December 2026 for large and medium operators, and from 30 June 2027 for micro and small operators, under Regulation (EU) 2025/2650. The
                Commission&apos;s 2026 review left these dates in place. Check the latest position with your buyer.
              </FaqItem>
              <FaqItem q="I export from Nigeria. Is this my legal obligation?">
                The legal duty sits with the company placing the product on the EU market, usually your importer. They can only meet it with farm-level data
                from you, so buyers are asking exporters for plot locations and evidence before they buy.
              </FaqItem>
              <FaqItem q="What exactly does the buyer need from me?">
                The location of every plot the product came from, the quantity and HS code, the country of production, and enough supporting information to show
                the risk of deforestation after 31 December 2020 is negligible. The evidence pack is built around exactly that.
              </FaqItem>
              <FaqItem q="How does deforestation screening work?">
                Each plot&apos;s boundary goes to Whisp, an open-source tool from FAO and the Forest Data Partnership, which checks it against public satellite data
                for tree cover and farmland in 2020 and clearing since. It returns low risk, needs evidence, or high risk. It is a risk indication, not a
                certificate.
              </FaqItem>
              <FaqItem q="Do my field agents need a special app?">
                No. They open the {APP} field kit in any phone browser to register farmers, map boundaries and walk them with GPS. It works without signal and
                sends everything when the phone is back online. If a team already records tracks in another GPS app, they can upload the file instead.
              </FaqItem>
              <FaqItem q="Who can see my data?">
                Only people you invite to your company account, each with their own role. A buyer sees a declared shipment only through a link you send, and the
                link stops working when you revoke it.
              </FaqItem>
          </div>
        </div>
      </section>
    </SiteShell>
  );
}
