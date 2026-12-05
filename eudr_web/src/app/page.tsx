import type { Metadata } from "next";
import Link from "next/link";
import { Logo } from "@/components/brand/Logo";
import { DeadlineClock, Seal, WalkCompare } from "@/components/landing/ControlRoom";
import { HeroScope } from "@/components/landing/HeroScope";
import { CropField } from "@/components/landing/CropField";
import { HeroField } from "@/components/landing/HeroField";
import { FaqItem } from "@/components/landing/Interactive";
import { LandingNav } from "@/components/landing/LandingNav";

const APP = process.env.NEXT_PUBLIC_APP_NAME || "Ala Trace";
const CONTACT = process.env.NEXT_PUBLIC_CONTACT_EMAIL;
const checkHref = CONTACT ? `mailto:${CONTACT}?subject=${encodeURIComponent(`${APP}: free readiness check`)}` : "/register";

/** Sample rows from an evidence pack: what a buyer actually receives. */
const PLOTS = [
  { producer: "Adebayo Ogunleye", place: "Idanre, Ondo", ha: "1.52", kg: "580" },
  { producer: "Funmilayo Akinola", place: "Idanre, Ondo", ha: "1.02", kg: "640" },
  { producer: "Emeka Okafor", place: "Ile-Oluji, Ondo", ha: "1.26", kg: "700" },
];

const STEPS = [
  ["Map every plot", "Field agents draw each farm's boundary from a phone browser, then walk it with GPS."],
  ["Check the shipment", "Every plot is screened against satellite data for forest loss after 31 December 2020, and 22 checks follow each kilogram from farm to container."],
  ["Assess and declare", "A reviewer signs the risk assessment the regulation asks for. Declaring freezes the evidence for good."],
  ["Hand it to your buyer", "Your EU importer opens a private link, takes the plot file for the EU Information System and sends back their reference number."],
];

const FEATURES = [
  ["A history nobody can edit", "Every change is logged with who made it and when. Declarations and risk assessments can't be altered or deleted, even in the database."],
  ["Roles for the whole team", "Field agents collect, reviewers sign off, admins declare. Each person sees and does only what their role allows."],
  ["Works where the farms are", "Light pages for weak rural connections and nothing to install. GPS tracks from common phone apps upload directly."],
  ["Your records stay yours", "Each company's data is kept apart. Buyers see a declared shipment only through a link you send, and you can revoke it."],
  ["Cocoa, rubber and palm oil", "Yield limits per commodity flag any plot claiming more than land can grow, before it reaches a shipment."],
  ["Exceptions on the record", "When a check fails for a good reason, a reviewer can waive it with a written justification that stays in the audit trail."],
];

const PANEL = "rounded-xl border border-white/10 bg-[#12241D]";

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
    <div className="landing-dark min-h-screen bg-background text-foreground">
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(JSON_LD) }} />
      <a href="#main" className="sr-only z-[60] rounded-md bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground focus:not-sr-only focus:fixed focus:left-4 focus:top-4">Skip to content</a>
      <LandingNav />

      <main id="main" tabIndex={-1} className="outline-none">
        {/* hero */}
        <section className="relative overflow-hidden">
          <HeroField />
          <div className="relative mx-auto grid max-w-7xl grid-cols-1 items-center gap-14 px-5 pb-16 pt-12 sm:px-8 lg:grid-cols-[0.8fr_1.2fr] lg:gap-14 lg:pb-24 lg:pt-16">
            <div data-hf-cover>
              <p className="text-sm text-[#E3B04B]">Farm-to-export traceability, starting with EUDR-ready cocoa</p>
              <h1 className="mt-5 max-w-[13ch] font-display text-[2.9rem] font-semibold leading-[1.02] tracking-[-0.015em] sm:text-[4.2rem]">
                Proof your cocoa never cost a forest.
              </h1>
              <p className="mt-7 max-w-[50ch] text-[17px] leading-relaxed text-muted-foreground">
                {APP} maps and walks every plot behind a shipment, screens it against satellite data, and hands your EU buyer a locked evidence pack with a
                plot file their system accepts first time.
              </p>
              <div className="mt-10 flex flex-wrap gap-3">
                <a href={checkHref} className="inline-flex h-12 items-center rounded-md bg-primary px-6 text-[15px] font-semibold text-primary-foreground hover:bg-primary/90">
                  Check one shipment free
                </a>
                <Link href="/register" className="inline-flex h-12 items-center rounded-md border border-white/20 px-6 text-[15px] font-medium hover:bg-white/5">
                  Create an account
                </Link>
              </div>
            </div>
            <div data-hf-cover className="lg:mr-6">
              <HeroScope />
            </div>
          </div>
        </section>

        {/* deadline */}
        <section className="border-y border-white/10 bg-[#0A1611]">
          <div className="mx-auto flex max-w-6xl flex-col gap-8 px-5 py-12 sm:px-8 lg:flex-row lg:items-center lg:justify-between">
            <div className="max-w-[38ch]">
              <p className="font-display text-2xl font-semibold leading-snug">Large and medium EU operators must comply from 30 December 2026.</p>
              <p className="mt-2 text-sm text-muted-foreground">Micro and small operators follow on 30 June 2027. Their buyers are asking exporters for plot evidence now.</p>
            </div>
            <DeadlineClock />
          </div>
        </section>

        {/* the evidence pack */}
        <section className="mx-auto grid max-w-6xl grid-cols-1 items-center gap-14 px-5 py-24 sm:px-8 lg:grid-cols-[1fr_1.35fr]">
          <div>
            <h2 className="font-display text-[2.3rem] font-semibold leading-[1.1]">A record that holds up when the authority asks.</h2>
            <p className="mt-5 max-w-[46ch] leading-relaxed text-muted-foreground">
              Not a dashboard screenshot. A signed, dated record of where every kilogram came from, frozen the moment you declare it, ready to print or hand to
              an auditor.
            </p>
            <ul className="mt-8 divide-y divide-white/10 border-y border-white/10">
              {[
                ["22", "checks run on every shipment before it can be declared"],
                ["11", "risk criteria, each with a written finding"],
                ["6", "decimal places on every coordinate, as the EU system requires"],
                ["1", "private link for the buyer, which you can revoke"],
              ].map(([n, l]) => (
                <li key={l} className="flex items-baseline gap-5 py-3.5">
                  <span className="w-8 flex-none text-right font-display text-xl font-semibold tabular-nums text-foreground">{n}</span>
                  <span className="text-[15px] text-muted-foreground">{l}</span>
                </li>
              ))}
            </ul>
          </div>

          <figure className="relative rotate-[0.6deg] rounded-md bg-[#FBFBF8] p-7 text-[#1B1C19] shadow-[0_40px_90px_-30px_rgba(0,0,0,0.85)] sm:p-9">
            <Seal className="absolute -right-2 -top-7 h-24 w-24 sm:-right-5 rotate-[-12deg] opacity-90 sm:h-32 sm:w-32" />
            <p className="text-xs text-[#5B5D57]">Evidence pack, version 1</p>
            <p className="mt-1 font-display text-2xl font-semibold">Shipment ALA-2026-0001</p>
            <p className="mt-1 text-sm text-[#5B5D57]">1,920 kg cocoa beans, HS 1801, Nigeria to Rotterdam</p>
            <div className="mt-6 overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-[#1B1C19] text-left">
                    <th className="py-2 pr-3 font-semibold">Producer</th>
                    <th className="hidden px-3 py-2 font-semibold sm:table-cell">Place</th>
                    <th className="px-3 py-2 text-right font-semibold">Area (ha)</th>
                    <th className="py-2 pl-3 text-right font-semibold">Kg</th>
                  </tr>
                </thead>
                <tbody>
                  {PLOTS.map((p) => (
                    <tr key={p.producer} className="border-b border-[#E3E3DE]">
                      <td className="py-2.5 pr-3">{p.producer}</td>
                      <td className="hidden px-3 py-2.5 text-[#5B5D57] sm:table-cell">{p.place}</td>
                      <td className="px-3 py-2.5 text-right tabular-nums">{p.ha}</td>
                      <td className="py-2.5 pl-3 text-right tabular-nums">{p.kg}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="mt-6 grid grid-cols-1 gap-3 text-sm sm:grid-cols-3">
              {[
                ["Satellite screening", "Low risk, all plots"],
                ["GPS walks", "3 of 3 verified"],
                ["EU plot file", "Passes, 0 errors"],
              ].map(([t, v]) => (
                <div key={t} className="border-l-2 border-[#1E4A3A] pl-3">
                  <p className="text-[#5B5D57]">{t}</p>
                  <p className="font-semibold text-[#1E4A3A]">{v}</p>
                </div>
              ))}
            </div>
            <figcaption className="mt-6 border-t border-[#E3E3DE] pt-4 text-xs text-[#5B5D57]">
              Risk assessment signed 25 Nov 2026, conclusion negligible. Sample data.
            </figcaption>
          </figure>
        </section>

        {/* WalkProof */}
        <section className="border-y border-white/10 bg-[#0A1611]">
          <div className="mx-auto grid max-w-6xl grid-cols-1 items-center gap-14 px-5 py-24 sm:px-8 lg:grid-cols-[1.1fr_1fr]">
            <div className={`${PANEL} p-6`}>
              <WalkCompare />
              <div className="mt-4 grid grid-cols-3 gap-4 border-t border-white/10 pt-4 text-sm">
                {[
                  ["98.6%", "boundary overlap"],
                  ["3.1 m", "average GPS accuracy"],
                  ["14 min", "walking time"],
                ].map(([v, l]) => (
                  <div key={l}>
                    <p className="font-display text-2xl font-semibold tabular-nums">{v}</p>
                    <p className="text-xs text-muted-foreground">{l}</p>
                  </div>
                ))}
              </div>
              <p className="mt-3 text-xs text-muted-foreground">Sample walk</p>
            </div>
            <div>
              <p className="text-sm text-[#E3B04B]">WalkProof</p>
              <h2 className="mt-3 font-display text-[2.3rem] font-semibold leading-[1.1]">A boundary someone actually walked.</h2>
              <p className="mt-5 max-w-[48ch] leading-relaxed text-muted-foreground">
                Anyone can draw a shape on a map. A field agent walks each plot with GPS, and {APP} checks the track against the drawing for overlap, walking
                speed, timing and signal accuracy. Faked or copied tracks don&apos;t pass.
              </p>
              <p className="mt-4 max-w-[48ch] leading-relaxed text-muted-foreground">
                It closes the gap buyers worry about most: cocoa arriving through buying agents from plots nobody can vouch for.
              </p>
            </div>
          </div>
        </section>

        {/* crops */}
        <section id="crops" className="mx-auto max-w-6xl scroll-mt-20 px-5 pt-24 sm:px-8">
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-[1fr_1fr] lg:items-end lg:gap-16">
            <h2 className="max-w-[18ch] font-display text-[2.3rem] font-semibold leading-[1.1]">Cocoa first. Every crop that grows on a plot, next.</h2>
            <p className="max-w-[52ch] leading-relaxed text-muted-foreground">
              The work is the same for any farm produce: know the farmer, map the plot, and prove where each bag came from. We start with cocoa because the EU
              rule reaches it first. The same record carries over to rubber, palm oil and the rest of what Nigeria exports.
            </p>
          </div>
          <div className="mt-12">
            <CropField contactHref={checkHref} />
          </div>
        </section>

        {/* how it works */}
        <section id="how" className="mx-auto max-w-6xl scroll-mt-20 px-5 py-24 sm:px-8">
          <h2 className="max-w-[22ch] font-display text-[2.3rem] font-semibold leading-[1.1]">From farm records to a declared shipment</h2>
          <ol className="relative mt-14 grid grid-cols-1 gap-10 sm:grid-cols-2 lg:grid-cols-4 lg:gap-8">
            <div aria-hidden className="absolute left-[7px] right-0 top-[7px] hidden h-px bg-gradient-to-r from-[#E3B04B] via-[#E3B04B]/50 to-transparent lg:block" />
            {STEPS.map(([t, b], i) => (
              <li key={t} className="relative">
                <span aria-hidden className="relative block h-[15px] w-[15px] rounded-full border-2 border-[#E3B04B] bg-background" />
                <p className="mt-5 text-sm tabular-nums text-muted-foreground">Step {i + 1}</p>
                <p className="mt-1 font-display text-xl font-semibold">{t}</p>
                <p className="mt-3 text-[15px] leading-relaxed text-muted-foreground">{b}</p>
              </li>
            ))}
          </ol>
        </section>

        {/* buyers */}
        <section id="buyers" className="scroll-mt-20 px-5 sm:px-8">
          <div className={`mx-auto grid max-w-6xl grid-cols-1 gap-12 ${PANEL} p-8 sm:p-12 lg:grid-cols-2 lg:gap-16`}>
            <div>
              <h2 className="font-display text-[2.1rem] font-semibold leading-[1.1]">Your buyer sees a link, not another login.</h2>
              <p className="mt-5 max-w-[48ch] leading-relaxed text-muted-foreground">
                Under the EUDR, the company placing the product on the EU market files the due diligence statement, and they can only do it with farm-level
                evidence from you. {APP} hands it over in the form they need.
              </p>
            </div>
            <dl className="divide-y divide-white/10 border-y border-white/10">
              {[
                ["No account needed", "A private link you can revoke at any time."],
                ["The file for the EU system", "A plot GeoJSON already checked against the EU Information System's rules."],
                ["The full evidence pack", "Readable on screen, printable as PDF, downloadable as data."],
                ["Their reference comes back", "Once filed, they send the DDS reference number through the same page."],
              ].map(([t, b]) => (
                <div key={t} className="grid grid-cols-1 gap-1 py-4 sm:grid-cols-[12rem_1fr] sm:gap-6">
                  <dt className="font-medium">{t}</dt>
                  <dd className="text-[15px] text-muted-foreground">{b}</dd>
                </div>
              ))}
            </dl>
          </div>
        </section>

        {/* features */}
        <section className="mx-auto max-w-6xl px-5 py-24 sm:px-8">
          <h2 className="max-w-[26ch] font-display text-[2.3rem] font-semibold leading-[1.1]">Built for smallholder supply chains, held to an auditor&apos;s standard</h2>
          <dl className="mt-12 grid grid-cols-1 gap-x-16 md:grid-cols-2">
            {FEATURES.map(([t, b]) => (
              <div key={t} className="grid grid-cols-1 gap-1 border-t border-white/10 py-6 sm:grid-cols-[13rem_1fr] sm:gap-6">
                <dt className="font-semibold">{t}</dt>
                <dd className="text-[15px] leading-relaxed text-muted-foreground">{b}</dd>
              </div>
            ))}
          </dl>
        </section>

        {/* pilot */}
        <section id="pilot" className="scroll-mt-20 px-5 pb-24 sm:px-8">
          <div className="mx-auto flex max-w-6xl flex-col gap-8 rounded-xl border border-[#E3B04B]/30 bg-[radial-gradient(120%_140%_at_100%_0%,rgba(227,176,75,0.16),transparent_55%),#12241D] px-8 py-14 sm:px-12 lg:flex-row lg:items-end lg:justify-between">
            <div>
              <h2 className="max-w-[24ch] font-display text-[2.3rem] font-semibold leading-[1.1]">Send us one shipment. We&apos;ll show you what the EU system would reject.</h2>
              <p className="mt-4 max-w-[52ch] leading-relaxed text-muted-foreground">
                We check the plot data behind one shipment, fix what&apos;s wrong and walk you through its evidence pack. Free, no contract, no card.
              </p>
            </div>
            <div className="flex flex-wrap gap-3">
              <a href={checkHref} className="inline-flex h-12 items-center rounded-md bg-primary px-6 text-[15px] font-semibold text-primary-foreground hover:bg-primary/90">
                Request a free check
              </a>
              <Link href="/register" className="inline-flex h-12 items-center rounded-md border border-white/20 px-6 text-[15px] font-medium hover:bg-white/5">
                Try it yourself
              </Link>
            </div>
          </div>
        </section>

        <section id="faq" className="scroll-mt-20 border-t border-white/10">
          <div className="mx-auto grid max-w-6xl grid-cols-1 gap-10 px-5 py-20 sm:px-8 lg:grid-cols-[1fr_1.7fr]">
            <div>
              <h2 className="font-display text-[2rem] font-semibold leading-tight">Questions exporters ask</h2>
              <p className="mt-4 max-w-[36ch] text-sm leading-relaxed text-muted-foreground">
                Not legal advice. Confirm your obligations with your buyer and a qualified adviser.
              </p>
            </div>
            <div className="border-t border-white/10">
              <FaqItem dark q="When does the EUDR start to apply?">
                From 30 December 2026 for large and medium operators, and from 30 June 2027 for micro and small operators, under Regulation (EU) 2025/2650. The
                Commission&apos;s 2026 review left these dates in place. Check the latest position with your buyer.
              </FaqItem>
              <FaqItem dark q="I export from Nigeria. Is this my legal obligation?">
                The legal duty sits with the company placing the product on the EU market, usually your importer. They can only meet it with farm-level data
                from you, so buyers are asking exporters for plot locations and evidence before they buy.
              </FaqItem>
              <FaqItem dark q="What exactly does the buyer need from me?">
                The location of every plot the product came from, the quantity and HS code, the country of production, and enough supporting information to show
                the risk of deforestation after 31 December 2020 is negligible. The evidence pack is built around exactly that.
              </FaqItem>
              <FaqItem dark q="How does deforestation screening work?">
                Each plot&apos;s boundary goes to Whisp, an open-source tool from FAO and the Forest Data Partnership, which checks it against public satellite data
                for tree cover and farmland in 2020 and clearing since. It returns low risk, needs evidence, or high risk. It is a risk indication, not a
                certificate.
              </FaqItem>
              <FaqItem dark q="Do my field agents need a special app?">
                No. They open the {APP} field kit in any phone browser to register farmers, map boundaries and walk them with GPS. It works without signal and
                sends everything when the phone is back online. If a team already records tracks in another GPS app, they can upload the file instead.
              </FaqItem>
              <FaqItem dark q="Who can see my data?">
                Only people you invite to your company account, each with their own role. A buyer sees a declared shipment only through a link you send, and the
                link stops working when you revoke it.
              </FaqItem>
            </div>
          </div>
        </section>
            </main>

      <footer className="border-t border-white/10">
        <div className="mx-auto flex max-w-6xl flex-col gap-6 px-5 py-10 text-sm text-muted-foreground sm:px-8 md:flex-row md:items-center md:justify-between">
          <Logo size={24} />
          <nav className="flex flex-wrap gap-x-6 gap-y-2">
            <a href="#how" className="hover:text-foreground">How it works</a>
            <a href="#crops" className="hover:text-foreground">Crops</a>
            <a href="#buyers" className="hover:text-foreground">For buyers</a>
            <a href="#faq" className="hover:text-foreground">Questions</a>
            <Link href="/login" className="hover:text-foreground">Sign in</Link>
            <Link href="/privacy" className="hover:text-foreground">Privacy</Link>
            <Link href="/terms" className="hover:text-foreground">Terms</Link>
          </nav>
          <p className="max-w-[44ch] text-xs">Deforestation screening by Whisp (FAO and the Forest Data Partnership, MIT licence).</p>
        </div>
      </footer>
    </div>
  );
}
