import type { Metadata } from "next";
import { HeroScope } from "@/components/landing/HeroScope";
import { CtaBand, PageIntro } from "@/components/site/Blocks";
import { PlotPhoto } from "@/components/site/PlotPhoto";
import { SiteShell } from "@/components/site/SiteShell";

const TITLE = "How it works | Ala Trace";
const DESCRIPTION =
  "How Ala Trace takes a Nigerian cocoa shipment from farmer registration to a declared EUDR evidence pack: consent, GPS boundary walks, satellite screening, collections and the buyer hand-over.";

export const metadata: Metadata = {
  title: "How it works",
  description: DESCRIPTION,
  alternates: { canonical: "/how-it-works" },
  openGraph: { title: TITLE, description: DESCRIPTION, url: "/how-it-works", siteName: "Ala Trace", type: "website", locale: "en_NG" },
  twitter: { card: "summary_large_image", title: TITLE, description: DESCRIPTION },
};

const STEPS = [
  {
    src: "/photos/cocoa-farmer-harvest.jpg",
    alt: "A farmer checking ripe cocoa pods on his trees",
    t: "Register the farmer",
    b: "A field agent adds each farmer from a phone browser: name, community, phone number and the farmer's consent to share their farm data. The consent is a tap on screen or a photo of a signed form, and it stays on the record.",
    points: ["Works with no signal; it sends when the phone is back online", "Consent recorded with its date and method"],
  },
  {
    src: "/photos/farm-plot-boundary.jpg",
    alt: "A cleared farm plot staked out at the edge of the forest",
    t: "Map and walk the plot",
    b: "The agent draws the farm's boundary on the map, then walks it with the phone's GPS. Ala Trace compares the walk with the drawing for overlap, speed, timing and signal accuracy, so a shape copied from somewhere else doesn't pass.",
    points: ["Every coordinate kept to six decimal places", "GPS files from common tracking apps upload directly"],
  },
  {
    src: "/photos/cocoa-beans-drying.jpg",
    alt: "A hand turning dried cocoa beans on the floor",
    t: "Weigh and batch",
    b: "When cocoa is bought, the collection is weighed and linked to the plot it came from. Yield limits for each crop flag any plot claiming more than its land can grow, before that cocoa reaches a shipment.",
    points: ["Collections roll up into batches and shipments", "A failed check can only be waived with a written reason"],
  },
  {
    src: "/photos/cocoa-warehouse.jpg",
    alt: "Workers loading jute sacks of cocoa onto a pallet in a warehouse",
    t: "Assess, declare and hand over",
    b: "A reviewer signs the risk assessment the regulation asks for. Declaring the shipment freezes its evidence for good, and your EU importer opens it through a private link, takes the plot file and sends back their reference number.",
    points: ["22 checks run before a shipment can be declared", "The buyer needs no account; you can revoke the link"],
  },
];

const FEATURES = [
  ["A history nobody can edit", "Every change is logged with who made it and when. Declarations and risk assessments can't be altered or deleted, even in the database."],
  ["Roles for the whole team", "Field agents collect, reviewers sign off, admins declare. Each person sees and does only what their role allows."],
  ["Works where the farms are", "Light pages for weak rural connections and nothing to install."],
  ["Your records stay yours", "Each company's data is kept apart. Buyers see a declared shipment only through a link you send."],
];

export default function HowItWorks() {
  return (
    <SiteShell>
      <PageIntro
        kicker="How it works"
        title="Four steps from a farmer's name to a declared shipment."
        aside={
          <PlotPhoto
            src="/photos/cocoa-beans-sack.jpg"
            alt="Dried cocoa beans in an open jute sack"
            walked
            priority
            className="aspect-[4/3] w-full"
          />
        }
      >
        <p>
          The EU deforestation regulation asks where every bag was grown and whether that land was forest after 2020. Ala Trace builds the answer as the cocoa
          moves: on the farm, at the scale and at the port.
        </p>
      </PageIntro>

      <section className="mx-auto max-w-7xl px-5 py-20 sm:px-8">
        <ol className="space-y-20 lg:space-y-24">
          {STEPS.map((s, i) => (
            <li key={s.t} className="grid grid-cols-1 items-center gap-10 lg:grid-cols-2 lg:gap-16">
              <PlotPhoto
                src={s.src}
                alt={s.alt}
                shape={i + 2}
                sizes="(min-width: 1024px) 50vw, 100vw"
                className={`aspect-[4/3] w-full ${i % 2 ? "lg:order-2" : ""}`}
              />
              <div>
                <p className="text-sm font-semibold text-primary">Step {i + 1}</p>
                <h2 className="mt-2 font-display text-[2rem] font-semibold leading-[1.12] text-[#0E2F22]">{s.t}</h2>
                <p className="mt-4 max-w-[52ch] text-[16px] leading-relaxed text-muted-foreground">{s.b}</p>
                <ul className="mt-6 space-y-2.5">
                  {s.points.map((p) => (
                    <li key={p} className="flex gap-3 text-[15px]">
                      <span aria-hidden className="mt-[7px] h-2 w-2 flex-none rounded-full bg-gold" />
                      {p}
                    </li>
                  ))}
                </ul>
              </div>
            </li>
          ))}
        </ol>
      </section>

      <section className="border-y border-border bg-background">
        <div className="mx-auto grid max-w-7xl grid-cols-1 items-center gap-14 px-5 py-20 sm:px-8 lg:grid-cols-[0.8fr_1.2fr]">
          <div>
            <h2 className="font-display text-[2.1rem] font-semibold leading-[1.1] text-[#0E2F22]">Watch one plot get checked.</h2>
            <p className="mt-5 max-w-[46ch] leading-relaxed text-muted-foreground">
              The agent walks the boundary, the loop closes, and the plot is screened against public satellite data with Whisp, an open-source tool from FAO
              and the Forest Data Partnership. The answer is low risk, needs evidence, or high risk. It is a risk indication, not a certificate.
            </p>
          </div>
          <HeroScope />
        </div>
      </section>

      <section className="mx-auto max-w-7xl px-5 py-20 sm:px-8">
        <h2 className="max-w-[26ch] font-display text-[2.1rem] font-semibold leading-[1.1] text-[#0E2F22]">Held to an auditor&apos;s standard</h2>
        <dl className="mt-10 grid grid-cols-1 gap-x-16 md:grid-cols-2">
          {FEATURES.map(([t, b]) => (
            <div key={t} className="border-t border-border py-6">
              <dt className="font-semibold">{t}</dt>
              <dd className="mt-1.5 text-[15px] leading-relaxed text-muted-foreground">{b}</dd>
            </div>
          ))}
        </dl>
      </section>

      <CtaBand
        title="See it on one of your own shipments."
        body="Send us the farmer and plot data behind one shipment. We'll run every check and walk you through what an EU buyer would see."
        className="pt-0"
      />
    </SiteShell>
  );
}
