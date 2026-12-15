import { cn } from "@/lib/utils";

/**
 * A surveyor's drawing of one cocoa plot: the mapped boundary with its corner
 * coordinates (WGS84, 6 decimals, as the EU asks for), the dotted GPS walk
 * around it, faint contour lines, a scale bar and north. It is Ala Trace's
 * one decorative element, and it is the product's own evidence, not an
 * abstract shape. The boundary draws itself once on load (skipped when the
 * viewer prefers reduced motion).
 */
const CORNERS: { x: number; y: number; label: string; anchor: "start" | "end"; dx: number; dy: number }[] = [
  { x: 132, y: 318, label: "7.112041, 5.110512", anchor: "end", dx: -12, dy: 18 },
  { x: 386, y: 352, label: "7.111733, 5.112801", anchor: "start", dx: 12, dy: 18 },
  { x: 452, y: 128, label: "7.113702, 5.113392", anchor: "start", dx: 12, dy: -8 },
  { x: 214, y: 92, label: "7.114029, 5.111254", anchor: "end", dx: -12, dy: -8 },
];

// The walk: the same boundary as a GPS track would record it, slightly off.
const WALK = [
  [136, 314], [178, 321], [224, 328], [268, 336], [318, 343], [362, 347], [383, 346],
  [395, 318], [408, 280], [421, 239], [434, 196], [446, 152], [449, 132],
  [420, 127], [372, 118], [322, 109], [270, 101], [222, 95],
  [205, 128], [187, 170], [170, 214], [153, 258], [139, 300], [136, 314],
];

export function SurveyPlot({ className, caption = true }: { className?: string; caption?: boolean }) {
  const poly = CORNERS.map((c) => `${c.x},${c.y}`).join(" ");
  const walk = WALK.map(([x, y]) => `${x},${y}`).join(" ");
  return (
    <figure className={cn("relative", className)}>
      <svg viewBox="-56 0 692 440" className="h-auto w-full" role="img" aria-labelledby="survey-title">
        <title id="survey-title">Survey drawing of a 1.5 hectare cocoa plot near Idanre, with its corner coordinates and the GPS walk around its boundary</title>
        <defs>
          <pattern id="survey-grid" width="29" height="29" patternUnits="userSpaceOnUse">
            <path d="M29 0H0V29" fill="none" stroke="currentColor" strokeOpacity=".06" />
          </pattern>
        </defs>
        <rect x="-56" width="692" height="440" fill="url(#survey-grid)" className="text-foreground" />
        {/* contour lines */}
        <g fill="none" stroke="#1e4a3a" strokeOpacity=".13" strokeWidth="1">
          <path d="M-10 402C80 372 150 396 240 386S420 336 600 360" />
          <path d="M-10 60C70 92 140 40 240 52S430 20 600 46" />
          <path d="M-10 238C40 214 70 176 98 120S140 18 160 -10" />
          <path d="M600 270C548 250 520 214 506 160S500 40 520 -10" />
          <path d="M-10 300C40 280 74 250 96 200" />
        </g>
        {/* plot */}
        <polygon points={poly} fill="#1e4a3a" fillOpacity=".07" />
        <polygon points={poly} fill="none" stroke="#1e4a3a" strokeWidth="2" className="survey-draw" pathLength={1} />
        {/* GPS walk */}
        <polyline points={walk} fill="none" stroke="#a87a22" strokeWidth="1.6" strokeDasharray="1.5 5" strokeLinecap="round" />
        {/* corners */}
        {CORNERS.map((c) => (
          <g key={c.label}>
            <circle cx={c.x} cy={c.y} r="4.5" fill="#f5f5f1" stroke="#1e4a3a" strokeWidth="2" />
            <text x={c.x + c.dx} y={c.y + c.dy} textAnchor={c.anchor} className="fill-[#5b5d57] font-mono" fontSize="11.5">
              {c.label}
            </text>
          </g>
        ))}
        <text x="300" y="232" textAnchor="middle" className="fill-[#1e4a3a] font-display tracking-[-0.02em]" fontSize="17" fontWeight={600}>
          Idanre North Plot
        </text>
        <text x="300" y="252" textAnchor="middle" className="fill-[#5b5d57]" fontSize="12">
          1.52 ha, walked 20 Oct 2026
        </text>
        {/* scale and north */}
        <g transform="translate(36 408)" className="fill-[#5b5d57]" fontSize="11">
          <path d="M0 0h80M0 -4v8M40 -3v6M80 -4v8" stroke="#5b5d57" strokeWidth="1" />
          <text x="0" y="-9">0</text>
          <text x="80" y="-9" textAnchor="middle">50 m</text>
        </g>
        <g transform="translate(540 44)" className="fill-[#5b5d57]">
          <path d="M0 -18 6 4 0 0-6 4Z" fill="#1b1c19" />
          <text y="20" textAnchor="middle" fontSize="11">N</text>
        </g>
      </svg>
      {caption && (
        <figcaption className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-xs text-muted-foreground">
          <span className="inline-flex items-center gap-2">
            <span className="h-0.5 w-5 bg-primary" /> Mapped boundary
          </span>
          <span className="inline-flex items-center gap-2">
            <span className="w-5 border-t-2 border-dotted border-amber-500" /> GPS walk by the field agent
          </span>
        </figcaption>
      )}
      <style>{`
        .survey-draw { stroke-dasharray: 1; stroke-dashoffset: 1; animation: survey-draw 1.6s cubic-bezier(.4,.1,.2,1) .2s forwards; }
        @keyframes survey-draw { to { stroke-dashoffset: 0; } }
        @media (prefers-reduced-motion: reduce) { .survey-draw { animation: none; stroke-dashoffset: 0; } }
      `}</style>
    </figure>
  );
}
