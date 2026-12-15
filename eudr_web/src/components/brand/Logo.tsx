import { cn } from "@/lib/utils";

/*
 * Ala Trace brand (Wisdom Asibe, Dec 2026). The mark is a solid A: the land
 * ("Ala" is the Igbo word for land), cut by the route a shipment travels, with
 * a lime dot for the point where it is proven. Paths are Wisdom's own vectors.
 */
export const MARK_PATH =
  "M110.45 481.32 280.1 57.1C304.6 -19.03 451.5 -19.03 476 57.1L592.77 348.97Q578.9 350.34 565.36 351.9Q485.51 361.06 411.55 377.19L378.1 285.6L337.99 395.36Q231.93 424.75 129.69 472.22Q120.09 476.67 110.45 481.32ZM614.84 404.14 737.2 710H533.1L431.29 431.25Q498.96 416.89 571.86 408.52Q592.93 406.1 614.84 404.14ZM19 710 78.32 561.66Q116.42 541.22 153.69 523.92Q232.52 487.32 313.65 461.95L223 710Z";
export const WORD_PATH =
  "M940 710Q881 710 846.5 680.0Q812 650 812 584V0H940V571Q940 611 980 611H1019V710Z M1254 722Q1170 722 1119.0 684.0Q1068 646 1068 576Q1068 507 1111.0 468.0Q1154 429 1242 412L1419 377Q1419 263 1316 263Q1270 263 1243.0 284.5Q1216 306 1207 346L1077 340Q1093 256 1155.0 210.0Q1217 164 1316 164Q1430 164 1488.5 221.5Q1547 279 1547 386V580Q1547 601 1554.5 609.0Q1562 617 1577 617H1594V710Q1577 714 1547 714Q1504 714 1474.0 696.0Q1444 678 1436 629V628Q1416 670 1367.5 696.0Q1319 722 1254 722ZM1280 629Q1344 629 1381.5 592.0Q1419 555 1419 494V464L1281 492Q1238 501 1219.5 518.5Q1201 536 1201 564Q1201 629 1280 629Z  M2052 710V113H1836V0H2397V113H2182V710Z M2469 710V176H2589L2592 280Q2608 226 2639.0 201.0Q2670 176 2720 176H2769V286H2719Q2658 286 2627.5 313.5Q2597 341 2597 402V710Z M3023 722Q2939 722 2888.0 684.0Q2837 646 2837 576Q2837 507 2880.0 468.0Q2923 429 3011 412L3188 377Q3188 263 3085 263Q3039 263 3012.0 284.5Q2985 306 2976 346L2846 340Q2862 256 2924.0 210.0Q2986 164 3085 164Q3199 164 3257.5 221.5Q3316 279 3316 386V580Q3316 601 3323.5 609.0Q3331 617 3346 617H3363V710Q3346 714 3316 714Q3273 714 3243.0 696.0Q3213 678 3205 629V628Q3185 670 3136.5 696.0Q3088 722 3023 722ZM3049 629Q3113 629 3150.5 592.0Q3188 555 3188 494V464L3050 492Q3007 501 2988.5 518.5Q2970 536 2970 564Q2970 629 3049 629Z M3670 722Q3590 722 3531.0 687.5Q3472 653 3439.5 590.0Q3407 527 3407 443Q3407 359 3439.5 296.0Q3472 233 3531.0 198.5Q3590 164 3670 164Q3772 164 3839.5 217.0Q3907 270 3919 365L3787 372Q3779 321 3747.5 294.5Q3716 268 3670 268Q3608 268 3574.0 314.0Q3540 360 3540 443Q3540 526 3574.0 572.0Q3608 618 3670 618Q3717 618 3748.5 591.0Q3780 564 3787 507L3919 513Q3908 609 3840.5 665.5Q3773 722 3670 722Z M4239 722Q4159 722 4100.0 687.5Q4041 653 4009.0 590.0Q3977 527 3977 443Q3977 359 4009.0 296.0Q4041 233 4099.5 198.5Q4158 164 4236 164Q4312 164 4369.0 198.0Q4426 232 4457.5 296.0Q4489 360 4489 450V479H4110Q4113 549 4148.0 584.5Q4183 620 4240 620Q4327 620 4351 546L4482 554Q4460 632 4395.5 677.0Q4331 722 4239 722ZM4110 393H4357Q4352 328 4319.5 296.5Q4287 265 4236 265Q4184 265 4151.0 298.0Q4118 331 4110 393Z";
export const FOREST = "#014B17";
export const LIME = "#98C922";
export const CREAM = "#F6FBE9";

/** The A on its own. `tile` puts it on a forest square, as on the app icon. */
export function LogoMark({ size = 32, tile = false, className }: { size?: number; tile?: boolean; className?: string }) {
  if (tile)
    return (
      <svg viewBox="0 0 32 32" width={size} height={size} className={cn("flex-none", className)} aria-hidden>
        <rect width="32" height="32" rx="8" fill={FOREST} />
        <g transform="translate(6.6 7.0) scale(0.0245)">
          <path d={MARK_PATH} fill={CREAM} />
          <circle cx="688.2" cy="369.7" r="44.9" fill={LIME} />
        </g>
      </svg>
    );
  return (
    <svg viewBox="-17 -40 790 790" width={size} height={size} className={cn("flex-none", className)} aria-hidden>
      <path d={MARK_PATH} fill={FOREST} />
      <circle cx="688.2" cy="369.7" r="44.9" fill={LIME} />
    </svg>
  );
}

/** The wordmark. `size` is roughly the height of a matching icon. */
export function Logo({
  size = 32,
  tone = "dark",
  sub,
  className,
}: {
  size?: number;
  tone?: "dark" | "light";
  sub?: string;
  className?: string;
}) {
  const h = Math.round(size * 0.82);
  const ink = tone === "light" ? CREAM : FOREST;
  return (
    <span className={cn("inline-flex flex-col justify-center", className)}>
      <svg viewBox="0 0 4529 710" height={h} width={Math.round((h * 4529) / 710)} role="img" aria-label="Ala Trace" className="block flex-none">
        <path d={MARK_PATH} fill={ink} />
        <circle cx="688.2" cy="369.7" r="44.9" fill={LIME} />
        <path d={WORD_PATH} fill={ink} />
      </svg>
      {sub && <span className={cn("mt-1.5 block text-[11px] font-medium leading-none", tone === "light" ? "text-white/60" : "text-muted-foreground")}>{sub}</span>}
    </span>
  );
}

/** The round "Origin verified" stamp from the brand book. */
export function Stamp({ className, label = "Origin verified · Ala Trace · Origin verified · Ala Trace · " }: { className?: string; label?: string }) {
  return (
    <svg viewBox="0 0 200 200" className={className} role="img" aria-label="Ala Trace origin verified stamp">
      <defs>
        <path id="stamp-ring" d="M100 100 m-66 0 a66 66 0 1 1 132 0 a66 66 0 1 1 -132 0" />
      </defs>
      <circle cx="100" cy="100" r="92" fill={FOREST} />
      <circle cx="100" cy="100" r="78" fill="none" stroke={LIME} strokeWidth="1.6" />
      <circle cx="100" cy="100" r="52" fill="none" stroke={LIME} strokeWidth="1.6" />
      <text fontSize="11.5" fontWeight="600" fill={CREAM} style={{ fontFamily: "var(--font-geist-sans), sans-serif" }}>
        <textPath href="#stamp-ring" textLength="412" lengthAdjust="spacing">
          {label}
        </textPath>
      </text>
      <g transform="translate(72.03 72.47) scale(0.074)">
        <path d={MARK_PATH} fill={CREAM} />
        <circle cx="688.2" cy="369.7" r="44.9" fill={LIME} />
      </g>
    </svg>
  );
}
