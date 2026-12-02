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
const SHAPES = [
  "3,6 96,2 98,93 6,97",
  "5,3 97,8 92,96 2,91",
  "2,9 94,3 97,97 8,92",
  "6,2 98,6 95,90 3,96",
  "4,5 93,2 98,95 2,94",
  "7,4 96,3 93,97 3,90",
];

function Plot({ tier, i }: { tier: Tier; i: number }) {
  const pts = SHAPES[i % SHAPES.length];
  const style =
    tier === "now"
      ? { fill: "rgba(124,196,154,0.13)", stroke: "#E3B04B", width: 2, dash: undefined }
      : tier === "ready"
        ? { fill: "rgba(124,196,154,0.07)", stroke: "rgba(124,196,154,0.75)", width: 1.5, dash: undefined }
        : tier === "next"
          ? { fill: "rgba(233,239,235,0.025)", stroke: "rgba(233,239,235,0.38)", width: 1.25, dash: "6 5" }
          : { fill: "transparent", stroke: "rgba(233,239,235,0.2)", width: 1, dash: "3 5" };
  return (
    <svg aria-hidden viewBox="0 0 100 100" preserveAspectRatio="none" className="absolute inset-0 h-full w-full">
      <polygon points={pts} fill={style.fill} stroke={style.stroke} strokeWidth={style.width} strokeDasharray={style.dash} vectorEffect="non-scaling-stroke" strokeLinejoin="round" />
      {tier === "now" &&
        pts.split(" ").map((p) => {
          const [x, y] = p.split(",");
          return <circle key={p} cx={x} cy={y} r="1.1" fill="#E3B04B" />;
        })}
    </svg>
  );
}

export function CropField({ contactHref }: { contactHref: string }) {
  return (
    <div>
      <ul className="grid grid-flow-row-dense grid-cols-2 gap-2.5 sm:gap-3 md:grid-cols-4">
        {CROPS.map((c, i) => (
          <li
            key={c.name}
            className={
              c.wide
                ? "relative col-span-2 row-span-2 min-h-[13rem] p-6 sm:p-8 md:min-h-[17rem]"
                : "relative min-h-[7.5rem] p-4 sm:min-h-[8.5rem] sm:p-5"
            }
          >
            <Plot tier={c.tier} i={i} />
            <div className="relative flex h-full flex-col justify-between gap-3">
              <p className={c.tier === "now" ? "text-sm text-[#E3B04B]" : c.tier === "ready" ? "text-xs text-[#7CC49A]" : "text-xs text-muted-foreground"}>
                {TIER_LABEL[c.tier]}
              </p>
              <div>
                <p
                  className={
                    c.wide
                      ? "font-display text-[2.6rem] font-semibold leading-none sm:text-[3.4rem]"
                      : c.tier === "later"
                        ? "font-display text-xl font-semibold text-foreground/70"
                        : "font-display text-xl font-semibold sm:text-2xl"
                  }
                >
                  {c.name}
                </p>
                <p className={c.wide ? "mt-3 max-w-[34ch] text-[15px] leading-relaxed text-muted-foreground" : "mt-1 text-xs text-muted-foreground"}>{c.note}</p>
              </div>
            </div>
          </li>
        ))}
        <li className="relative col-span-2 min-h-[7.5rem] p-4 sm:min-h-[8.5rem] sm:p-5">
          <Plot tier="later" i={3} />
          <a href={contactHref} className="relative flex h-full flex-col justify-between gap-3 rounded-sm outline-none focus-visible:ring-2 focus-visible:ring-ring">
            <p className="text-xs text-muted-foreground">Exporting something else?</p>
            <p className="font-display text-xl font-semibold">
              Tell us your crop <span aria-hidden className="text-[#E3B04B]">+</span>
            </p>
          </a>
        </li>
      </ul>
    </div>
  );
}
