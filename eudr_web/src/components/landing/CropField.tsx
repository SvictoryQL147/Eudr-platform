/* "Cocoa first, every crop next": the produce Ala Trace covers, laid out as
   plots in one field. Cocoa is the walked plot (gold boundary); crops that
   already have their rules are mapped; the rest are surveyed outlines still
   to be walked. Same drawing language as the hero field and WalkProof. */

type Tier = "now" | "ready" | "next" | "later";

const CROPS: { name: string; tier: Tier; note: string; wide?: boolean }[] = [
  { name: "Cocoa", tier: "now", note: "Every plot mapped, walked and screened, every bag traced to a farm, and an evidence pack your EU buyer can file.", wide: true },
  { name: "Rubber", tier: "ready", note: "EUDR rules and yield limits built in" },
  { name: "Palm oil", tier: "ready", note: "EUDR rules and yield limits built in" },
  { name: "Coffee", tier: "next", note: "EUDR crop" },
  { name: "Soy", tier: "next", note: "EUDR crop" },
  { name: "Timber", tier: "next", note: "EUDR crop" },
  { name: "Cashew", tier: "later", note: "Origin for any buyer" },
  { name: "Sesame", tier: "later", note: "Origin for any buyer" },
  { name: "Ginger", tier: "later", note: "Origin for any buyer" },
  { name: "Shea", tier: "later", note: "Origin for any buyer" },
  { name: "Hibiscus", tier: "later", note: "Origin for any buyer" },
];

const TIER_LABEL: Record<Tier, string> = {
  now: "Live now",
  ready: "Ready to switch on",
  next: "Next",
  later: "On the roadmap",
};

// slightly irregular field shapes, in a 100 x 100 box
/** Card look per tier, in the brand's rounded cards: live is pale lime. */
const TIER_CARD: Record<Tier, string> = {
  now: "bg-[#D9F0A3]",
  ready: "border border-border bg-white",
  next: "border border-dashed border-input bg-white/60",
  later: "border border-dashed border-border",
};

export function CropField({ contactHref }: { contactHref: string }) {
  return (
    <div>
      <ul className="grid grid-flow-row-dense auto-rows-[7.75rem] grid-cols-2 gap-2.5 sm:auto-rows-[8.75rem] sm:gap-3 md:grid-cols-4">
        {CROPS.map((c) => (
          <li
            key={c.name}
            className={
              (c.wide ? "relative col-span-2 row-span-2 rounded-[24px] p-6 sm:p-8 " : "relative rounded-[18px] p-4 sm:p-5 ") + TIER_CARD[c.tier]
            }
          >
            <div className="relative flex h-full flex-col justify-between gap-3">
              <p className={c.tier === "now" ? "text-sm font-medium text-primary" : c.tier === "ready" ? "text-xs font-medium text-primary" : "text-xs text-muted-foreground"}>
                {TIER_LABEL[c.tier]}
              </p>
              <div>
                <p
                  className={
                    c.wide
                      ? "text-[2.6rem] font-medium leading-none tracking-[-0.03em] text-primary sm:text-[3.4rem]"
                      : c.tier === "later"
                        ? "text-xl font-medium tracking-[-0.02em] text-foreground/70"
                        : "text-xl font-medium tracking-[-0.02em] sm:text-2xl"
                  }
                >
                  {c.name}
                </p>
                <p className={c.wide ? "mt-3 max-w-[34ch] text-[15px] leading-relaxed text-muted-foreground" : "mt-1 text-xs text-muted-foreground"}>{c.note}</p>
              </div>
            </div>
          </li>
        ))}
        <li className={"relative col-span-2 rounded-[18px] p-4 sm:p-5 " + TIER_CARD.later}>
          <a href={contactHref} data-track="generate_lead" data-track-location="crops" className="relative flex h-full flex-col justify-between gap-3 rounded-sm outline-none focus-visible:ring-2 focus-visible:ring-ring">
            <p className="text-xs text-muted-foreground">Exporting something else?</p>
            <p className="text-xl font-medium tracking-[-0.02em]">
              Tell us your crop <span aria-hidden className="text-primary">+</span>
            </p>
          </a>
        </li>
      </ul>
    </div>
  );
}
