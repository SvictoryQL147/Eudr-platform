import Link from "next/link";
import { SurveyPlot } from "@/components/brand/SurveyPlot";
import { Logo } from "@/components/brand/Logo";
import { FaqItem } from "@/components/landing/Interactive";
import { LandingNav } from "@/components/landing/LandingNav";

const APP = process.env.NEXT_PUBLIC_APP_NAME || "Ala Trace";
const CONTACT = process.env.NEXT_PUBLIC_CONTACT_EMAIL;
const checkHref = CONTACT ? `mailto:${CONTACT}?subject=${encodeURIComponent(`${APP}: free readiness check`)}` : "/register";

/** Sample rows from an evidence pack: what a buyer actually receives. */
const PLOTS = [
  { producer: "Adebayo Ogunleye", place: "Idanre, Ondo", ha: "1.52", kg: "580", screen: "Low risk", walk: "Verified" },
  { producer: "Funmilayo Akinola", place: "Idanre, Ondo", ha: "1.02", kg: "640", screen: "Low risk", walk: "Verified" },
  { producer: "Emeka Okafor", place: "Ile-Oluji, Ondo", ha: "1.26", kg: "700", screen: "Low risk", walk: "Verified" },
];

const STEPS = [
  {
    t: "Map every plot",
    b: "Field agents draw each farm's boundary from a phone browser, then walk it with GPS. Ala Trace checks that the walk matches the drawing and wasn't faked.",
  },
  {
    t: "Check the shipment",
    b: "Each plot is screened against satellite data for forest loss after 31 December 2020. 22 checks follow every kilogram from farm to batch to container.",
  },
  {
    t: "Assess the risk and declare",
    b: "A reviewer records the risk assessment the regulation asks for, then declares the shipment. The evidence is frozen and can't be changed afterwards.",
  },
  {
    t: "Share it with your buyer",
    b: "Your EU importer opens a private link, downloads the plot file for the EU Information System, and sends back their DDS reference number.",
  },
];

const FEATURES = [
  ["Plot files the EU system accepts", "The GeoJSON is checked against the EU Information System's own rules before your buyer uploads it: closed shapes, no holes, six decimals, the right field names."],
  ["Boundaries proven on foot", "A GPS walk around each plot, checked for speed, timing and accuracy. Physical proof a drawn boundary is real."],
  ["A history nobody can edit", "Every change is logged with who made it and when. Declarations and risk assessments can't be altered or deleted, even in the database."],
  ["Roles for the whole team", "Field agents collect, reviewers sign off, admins declare. Each person sees and does only what their role allows."],
  ["Works where the farms are", "Light pages for weak rural connections, and nothing to install. GPS tracks from common phone apps upload directly."],
  ["Your records stay yours", "Each company's data is kept apart. Buyers see a declared shipment only when you send them a link, and you can revoke it."],
];

export default function Landing() {
  return (
    <div className="min-h-screen bg-background text-foreground">
      <LandingNav />

      <main>
        <section className="mx-auto grid max-w-6xl grid-cols-1 items-center gap-12 px-5 pb-20 pt-14 sm:px-8 lg:grid-cols-[1.05fr_1fr] lg:gap-16 lg:pt-20">
          <div>
            <p className="text-sm text-muted-foreground">EUDR applies to large and medium EU operators from 30 December 2026.</p>
            <h1 className="mt-5 max-w-[15ch] font-display text-[2.75rem] font-semibold leading-[1.06] sm:text-[3.6rem]">
              The farm-to-port record your EU buyer needs.
            </h1>
            <p className="mt-6 max-w-[54ch] text-[17px] leading-relaxed text-muted-foreground">
              {APP} maps every plot behind a shipment of cocoa, rubber or palm oil, screens it for deforestation, and gives your buyer a locked evidence pack
              and the plot file for their due diligence statement.
            </p>
            <div className="mt-9 flex flex-wrap gap-3">
              <Link href="/register" className="inline-flex h-11 items-center rounded-md bg-primary px-5 text-[15px] font-medium text-primary-foreground hover:bg-primary/90">
                Create a free account
              </Link>
              <a href={checkHref} className="inline-flex h-11 items-center rounded-md border border-input bg-card px-5 text-[15px] font-medium hover:bg-secondary">
                Book a readiness check
              </a>
            </div>
          </div>
          <SurveyPlot className="mx-auto w-full max-w-[560px]" />
        </section>

        <section className="border-y border-border bg-card">
          <div className="mx-auto grid max-w-6xl grid-cols-1 gap-12 px-5 py-20 sm:px-8 lg:grid-cols-[1fr_1.5fr] lg:gap-16">
            <div>
              <h2 className="font-display text-[2rem] font-semibold leading-tight">What your buyer receives</h2>
              <p className="mt-4 max-w-[46ch] leading-relaxed text-muted-foreground">
                Not a dashboard screenshot: a signed, dated record of where every kilogram came from, frozen at the moment you declared it. This is an excerpt
                from a sample pack.
              </p>
              <ul className="mt-6 space-y-2 text-[15px]">
                <li>Plot boundaries for the EU Information System</li>
                <li>Satellite screening against the 2020 cut-off</li>
                <li>Chain of custody from farm to container</li>
                <li>The signed risk assessment and its conclusion</li>
              </ul>
            </div>
            <figure className="overflow-hidden rounded-lg border border-border">
              <div className="flex flex-wrap items-baseline justify-between gap-2 border-b border-border bg-background px-5 py-4">
                <p className="font-display text-lg font-semibold">Shipment ALA-2026-0001</p>
                <p className="text-sm text-muted-foreground">1,920 kg cocoa beans, HS 1801, to Rotterdam</p>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full min-w-[560px] text-sm">
                  <thead>
                    <tr className="border-b border-border text-left text-muted-foreground">
                      <th className="px-5 py-2.5 font-medium">Producer</th>
                      <th className="px-3 py-2.5 font-medium">Place</th>
                      <th className="px-3 py-2.5 text-right font-medium">Area (ha)</th>
                      <th className="px-3 py-2.5 text-right font-medium">Kg</th>
                      <th className="px-3 py-2.5 font-medium">Screening</th>
                      <th className="px-5 py-2.5 font-medium">GPS walk</th>
                    </tr>
                  </thead>
                  <tbody>
                    {PLOTS.map((p) => (
                      <tr key={p.producer} className="border-b border-border last:border-0">
                        <td className="px-5 py-3">{p.producer}</td>
                        <td className="px-3 py-3 text-muted-foreground">{p.place}</td>
                        <td className="px-3 py-3 text-right tabular-nums">{p.ha}</td>
                        <td className="px-3 py-3 text-right tabular-nums">{p.kg}</td>
                        <td className="px-3 py-3 text-emerald-700">{p.screen}</td>
                        <td className="px-5 py-3 text-emerald-700">{p.walk}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <figcaption className="border-t border-border bg-background px-5 py-3 text-sm text-muted-foreground">
                Risk assessment signed 25 Nov 2026: negligible risk. Declared and locked, version 1.
              </figcaption>
            </figure>
          </div>
        </section>

        <section id="how" className="mx-auto max-w-6xl scroll-mt-20 px-5 py-20 sm:px-8">
          <h2 className="max-w-[24ch] font-display text-[2rem] font-semibold leading-tight">How a shipment gets from farm records to a declaration</h2>
          <ol className="mt-12 grid grid-cols-1 gap-10 sm:grid-cols-2 lg:grid-cols-4 lg:gap-8">
            {STEPS.map((s, i) => (
              <li key={s.t} className="border-t-2 border-foreground pt-5">
                <p className="font-display text-xl font-semibold">
                  <span className="mr-2 text-muted-foreground">{i + 1}.</span>
                  {s.t}
                </p>
                <p className="mt-3 text-[15px] leading-relaxed text-muted-foreground">{s.b}</p>
              </li>
            ))}
          </ol>
        </section>

        <section id="buyers" className="scroll-mt-20 border-y border-border bg-card">
          <div className="mx-auto grid max-w-6xl grid-cols-1 gap-12 px-5 py-20 sm:px-8 lg:grid-cols-2 lg:gap-16">
            <div>
              <h2 className="font-display text-[2rem] font-semibold leading-tight">For the importer who files the statement</h2>
              <p className="mt-4 max-w-[50ch] leading-relaxed text-muted-foreground">
                Under the EUDR, the company placing the product on the EU market files the due diligence statement. They can only do it with farm-level evidence
                from you. {APP} hands it over in the form they need, without asking them to learn another system.
              </p>
            </div>
            <dl className="divide-y divide-border border-y border-border">
              {[
                ["No account needed", "They open a private link that you can revoke at any time."],
                ["The file for TRACES", "A plot GeoJSON already checked against the EU Information System's rules."],
                ["The full evidence pack", "Readable on screen, printable as PDF, and downloadable as data."],
                ["Their reference comes back to you", "Once filed, they send the DDS reference number through the same page."],
              ].map(([t, b]) => (
                <div key={t} className="grid grid-cols-1 gap-1 py-4 sm:grid-cols-[13rem_1fr] sm:gap-6">
                  <dt className="font-medium">{t}</dt>
                  <dd className="text-[15px] text-muted-foreground">{b}</dd>
                </div>
              ))}
            </dl>
          </div>
        </section>

        <section className="mx-auto max-w-6xl px-5 py-20 sm:px-8">
          <h2 className="max-w-[26ch] font-display text-[2rem] font-semibold leading-tight">Built for smallholder supply chains, held to an auditor&apos;s standard</h2>
          <div className="mt-12 grid grid-cols-1 gap-x-12 gap-y-10 md:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map(([t, b]) => (
              <div key={t}>
                <h3 className="font-semibold">{t}</h3>
                <p className="mt-2 text-[15px] leading-relaxed text-muted-foreground">{b}</p>
              </div>
            ))}
          </div>
        </section>

        <section id="pilot" className="scroll-mt-20 px-5 pb-20 sm:px-8">
          <div className="mx-auto flex max-w-6xl flex-col gap-8 rounded-lg bg-primary px-8 py-12 text-primary-foreground sm:px-12 lg:flex-row lg:items-end lg:justify-between">
            <div>
              <h2 className="max-w-[22ch] font-display text-[2rem] font-semibold leading-tight">Check one shipment with us, free.</h2>
              <p className="mt-4 max-w-[52ch] leading-relaxed text-primary-foreground/80">
                We&apos;ll help you map the farms behind one shipment, screen them, and walk you through its evidence pack. No contract and no card.
              </p>
            </div>
            <div className="flex flex-wrap gap-3">
              <a href={checkHref} className="inline-flex h-11 items-center rounded-md bg-background px-5 text-[15px] font-medium text-foreground hover:bg-white">
                Request a free check
              </a>
              <Link href="/register" className="inline-flex h-11 items-center rounded-md border border-primary-foreground/30 px-5 text-[15px] font-medium hover:bg-white/10">
                Try it yourself
              </Link>
            </div>
          </div>
        </section>

        <section id="faq" className="scroll-mt-20 border-t border-border">
          <div className="mx-auto grid max-w-6xl grid-cols-1 gap-10 px-5 py-20 sm:px-8 lg:grid-cols-[1fr_1.7fr]">
            <div>
              <h2 className="font-display text-[2rem] font-semibold leading-tight">Questions exporters ask</h2>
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
                No. They use {APP} in any phone browser to register farmers and draw boundaries. For the GPS walk, any app that records a GPX track works, such as
                GPS Logger or OsmAnd on Android.
              </FaqItem>
              <FaqItem q="Who can see my data?">
                Only people you invite to your company account, each with their own role. A buyer sees a declared shipment only through a link you send, and the
                link stops working when you revoke it.
              </FaqItem>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-border">
        <div className="mx-auto flex max-w-6xl flex-col gap-6 px-5 py-10 text-sm text-muted-foreground sm:px-8 md:flex-row md:items-center md:justify-between">
          <Logo size={24} />
          <nav className="flex flex-wrap gap-x-6 gap-y-2">
            <a href="#how" className="hover:text-foreground">How it works</a>
            <a href="#buyers" className="hover:text-foreground">For buyers</a>
            <a href="#faq" className="hover:text-foreground">Questions</a>
            <Link href="/login" className="hover:text-foreground">Sign in</Link>
          </nav>
          <p className="max-w-[44ch] text-xs">Deforestation screening by Whisp (FAO and the Forest Data Partnership, MIT licence).</p>
        </div>
      </footer>
    </div>
  );
}
