"use client";

import { useEffect, useState } from "react";
import { cn } from "@/lib/utils";

/* Pieces for the dark landing page. Colours are the control-room palette
   from globals.css (.landing-dark): gold #C8962E, moss #3F7A55, brick #B5492F. */

const GOLD = "#C8962E";
const MOSS = "#3F7A55";
const BRICK = "#B5492F";

type Plot = { id: string; pts: string; status: "ready" | "risk" | "blocked" };

const PLOTS: Plot[] = [
  { id: "A", pts: "70,92 208,72 228,190 90,210", status: "ready" },
  { id: "B", pts: "230,70 360,60 380,170 245,188", status: "ready" },
  { id: "D", pts: "90,226 240,206 258,350 110,370", status: "risk" },
  { id: "E", pts: "385,60 518,76 528,188 398,168", status: "ready" },
  { id: "F", pts: "410,186 540,206 560,330 436,318", status: "blocked" },
  { id: "G", pts: "120,386 262,363 280,452 140,466", status: "ready" },
  { id: "H", pts: "286,358 430,336 450,448 300,462", status: "ready" },
];

/** The plot being walked in the hero, with its corner coordinates. */
const FOCUS = "250,206 395,186 420,320 270,345";
const CORNERS = [
  { x: 250, y: 206, label: "7.10241 N  5.11372 E", dx: -8, dy: -12, anchor: "end" },
  { x: 395, y: 186, label: "7.10288 N  5.11519 E", dx: 8, dy: -12, anchor: "start" },
  { x: 420, y: 320, label: "7.10109 N  5.11547 E", dx: 10, dy: 18, anchor: "start" },
  { x: 270, y: 345, label: "7.10077 N  5.11391 E", dx: -8, dy: 20, anchor: "end" },
] as const;

/** The GPS track: close to the drawn boundary but not on it, as a real walk is. */
const WALK = "M252 208 L291 201 L331 196 L368 190 L394 188 L402 221 L408 256 L413 290 L418 318 L380 326 L341 333 L301 339 L272 343 L266 309 L261 275 L256 241 Z";

const FILL: Record<Plot["status"], [string, string]> = {
  ready: ["rgba(63,122,85,0.10)", "rgba(63,122,85,0.55)"],
  risk: ["rgba(200,150,46,0.10)", "rgba(200,150,46,0.6)"],
  blocked: ["rgba(181,73,47,0.14)", "rgba(181,73,47,0.75)"],
};

function useReducedMotion() {
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    const m = window.matchMedia("(prefers-reduced-motion: reduce)");
    setReduced(m.matches);
  }, []);
  return reduced;
}

const CHECKS = [
  ["GPS walk matches the boundary", "98.6% overlap"],
  ["Satellite screening, 2020 cut-off", "Low risk"],
  ["EU plot file", "0 errors"],
  ["Declaration", "Locked, v1"],
];

/** Hero: a surveyed cluster of plots, one being walked, and the shipment it clears. */
export function HeroMap({ className }: { className?: string }) {
  const reduced = useReducedMotion();
  const [done, setDone] = useState(0);
  useEffect(() => {
    if (reduced) return setDone(CHECKS.length);
    const timers = CHECKS.map((_, i) => setTimeout(() => setDone(i + 1), 4700 + i * 550));
    return () => timers.forEach(clearTimeout);
  }, [reduced]);

  return (
    <figure className={cn("relative", className)}>
      <div className="relative overflow-hidden rounded-xl border border-border bg-secondary">
        <svg viewBox="0 0 640 480" className="block h-auto w-full" role="img" aria-label="Map of mapped farm plots in Idanre, Ondo. One plot is walked with GPS and passes every check; one plot overlapping a forest reserve is blocked.">
          <defs>
            <pattern id="lp-hatch" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
              <line x1="0" y1="0" x2="0" y2="7" stroke="rgba(63,122,85,0.22)" strokeWidth="2" />
            </pattern>
            <radialGradient id="lp-glow" cx="52%" cy="55%" r="45%">
              <stop offset="0" stopColor="rgba(200,150,46,0.10)" />
              <stop offset="1" stopColor="rgba(200,150,46,0)" />
            </radialGradient>
          </defs>

          <rect width="640" height="480" fill="url(#lp-glow)" />
          {/* survey grid */}
          {Array.from({ length: 7 }, (_, i) => (
            <line key={`v${i}`} x1={(i + 1) * 80} y1="0" x2={(i + 1) * 80} y2="480" stroke="rgba(16,35,27,0.045)" />
          ))}
          {Array.from({ length: 5 }, (_, i) => (
            <line key={`h${i}`} x1="0" y1={(i + 1) * 80} x2="640" y2={(i + 1) * 80} stroke="rgba(16,35,27,0.045)" />
          ))}
          {/* contours */}
          <path d="M0 140 C120 110 200 160 320 130 S520 90 640 120" fill="none" stroke="rgba(16,35,27,0.05)" />
          <path d="M0 300 C140 270 230 330 360 300 S540 260 640 290" fill="none" stroke="rgba(16,35,27,0.05)" />
          <path d="M0 420 C100 400 260 440 380 410 S560 380 640 400" fill="none" stroke="rgba(16,35,27,0.05)" />

          {/* forest reserve, 2020 baseline */}
          <polygon points="532,18 640,8 640,480 584,480 566,346 552,212 542,92" fill="url(#lp-hatch)" stroke="rgba(63,122,85,0.35)" strokeDasharray="4 4" />
          <text x="606" y="250" fill="rgba(63,122,85,0.75)" fontSize="11" fontFamily="IBM Plex Sans, sans-serif" transform="rotate(-90 606 250)" textAnchor="middle">
            Forest reserve, 2020 baseline
          </text>

          {PLOTS.map((p) => (
            <polygon key={p.id} points={p.pts} fill={FILL[p.status][0]} stroke={FILL[p.status][1]} strokeWidth="1.3" strokeLinejoin="round" />
          ))}
          <text x="488" y="266" fill={BRICK} fontSize="12.5" fontWeight="600" fontFamily="IBM Plex Sans, sans-serif" textAnchor="middle">Blocked</text>
          <text x="488" y="281" fill="rgba(181,73,47,0.85)" fontSize="11" fontFamily="IBM Plex Sans, sans-serif" textAnchor="middle">overlaps reserve</text>
          <text x="174" y="292" fill={GOLD} fontSize="12.5" fontWeight="600" fontFamily="IBM Plex Sans, sans-serif" textAnchor="middle">Needs evidence</text>

          {/* the plot being walked */}
          <polygon points={FOCUS} fill="rgba(200,150,46,0.07)" stroke="rgba(16,35,27,0.85)" strokeWidth="1.6" strokeDasharray="5 4" strokeLinejoin="round" />
          <path d={WALK} pathLength={1} className="lp-walk" fill="none" stroke={GOLD} strokeWidth="2.4" strokeLinejoin="round" strokeLinecap="round" />
          {!reduced && (
            <circle r="5" fill={GOLD}>
              <animateMotion dur="4s" begin="0.6s" fill="freeze" path={WALK} keyPoints="0;1" keyTimes="0;1" calcMode="spline" keySplines="0.45 0.05 0.35 1" />
            </circle>
          )}
          {CORNERS.map((c) => (
            <g key={c.label}>
              <circle cx={c.x} cy={c.y} r="9" fill="none" stroke={GOLD} strokeOpacity="0.45" className="lp-pulse" />
              <circle cx={c.x} cy={c.y} r="3.6" fill="#FFFFFF" stroke={GOLD} strokeWidth="2" />
              <text x={c.x + c.dx} y={c.y + c.dy} fill="rgba(16,35,27,0.78)" fontSize="11.5" fontFamily="IBM Plex Mono, monospace" textAnchor={c.anchor}>
                {c.label}
              </text>
            </g>
          ))}

          {/* map furniture */}
          <text x="16" y="28" fill="rgba(16,35,27,0.7)" fontSize="13" fontFamily="IBM Plex Sans, sans-serif">Idanre, Ondo State</text>
          <g transform="translate(16 452)">
            <line x1="0" y1="0" x2="80" y2="0" stroke="rgba(16,35,27,0.5)" />
            <line x1="0" y1="-4" x2="0" y2="4" stroke="rgba(16,35,27,0.5)" />
            <line x1="80" y1="-4" x2="80" y2="4" stroke="rgba(16,35,27,0.5)" />
            <text x="40" y="-8" fill="rgba(16,35,27,0.5)" fontSize="10" fontFamily="IBM Plex Mono, monospace" textAnchor="middle">100 m</text>
          </g>
        </svg>
      </div>

      {/* the shipment this plot clears */}
      <div className="relative z-10 -mt-16 ml-auto mr-3 w-[min(330px,92%)] rounded-lg border border-border bg-card/95 p-4 shadow-[0_24px_60px_-20px_rgba(0,0,0,0.7)] backdrop-blur sm:-mt-24 sm:mr-[-24px]">
        <div className="flex items-baseline justify-between gap-3">
          <p className="font-display text-[17px] font-semibold text-foreground">ALA-2026-0001</p>
          <p className="text-xs text-muted-foreground">1,920 kg cocoa, Rotterdam</p>
        </div>
        <ul className="mt-3 space-y-2">
          {CHECKS.map(([label, value], i) => {
            const ok = i < done;
            return (
              <li key={label} className="flex items-center gap-2.5 text-[13px]">
                <span
                  aria-hidden
                  className={cn("flex h-4 w-4 flex-none items-center justify-center rounded-full border transition-colors duration-300", ok ? "border-emerald-500 bg-emerald-500" : "border-white/25")}
                >
                  {ok && (
                    <svg viewBox="0 0 12 12" className="h-2.5 w-2.5">
                      <path d="M2.5 6.2 5 8.5l4.5-5" fill="none" stroke="#FFFFFF" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
                    </svg>
                  )}
                </span>
                <span className={cn("flex-1 transition-colors", ok ? "text-foreground" : "text-muted-foreground")}>{label}</span>
                <span className={cn("tabular-nums transition-opacity duration-300", ok ? "text-emerald-600 opacity-100" : "opacity-0")}>{value}</span>
              </li>
            );
          })}
        </ul>
        <span className="sr-only">{done === CHECKS.length ? "All checks passed; shipment declared and locked." : "Checks running."}</span>
      </div>
      <figcaption className="mt-4 flex flex-wrap gap-x-5 gap-y-2 text-xs text-muted-foreground">
        <Key color={MOSS}>Ready</Key>
        <Key color={GOLD}>Needs evidence</Key>
        <Key color={BRICK}>Blocked</Key>
        <span>Sample data</span>
      </figcaption>
    </figure>
  );
}

function Key({ color, children }: { color: string; children: React.ReactNode }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <span className="h-2.5 w-2.5 rounded-sm border" style={{ borderColor: color, background: `${color}33` }} />
      {children}
    </span>
  );
}

const DEADLINE = new Date("2026-12-30T00:00:00+01:00").getTime();

/** Large-and-medium-operator application date, counted down. */
export function DeadlineClock() {
  const [now, setNow] = useState<number | null>(null);
  useEffect(() => {
    setNow(Date.now());
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, []);
  const diff = Math.max(0, DEADLINE - (now ?? DEADLINE));
  if (now !== null && diff === 0) {
    return <p className="font-display text-2xl font-semibold text-foreground">In force for large and medium operators</p>;
  }
  const parts: [number, string][] = [
    [Math.floor(diff / 864e5), "days"],
    [Math.floor((diff / 36e5) % 24), "hours"],
    [Math.floor((diff / 6e4) % 60), "minutes"],
    [Math.floor((diff / 1e3) % 60), "seconds"],
  ];
  return (
    <div className="flex items-end gap-5 sm:gap-7" aria-label="Time until 30 December 2026">
      {parts.map(([v, l]) => (
        <div key={l}>
          <p className="font-display text-[2.6rem] font-semibold leading-none tabular-nums text-foreground sm:text-5xl">{now === null ? "--" : String(v).padStart(2, "0")}</p>
          <p className="mt-2 text-xs text-muted-foreground">{l}</p>
        </div>
      ))}
    </div>
  );
}

/** The drawn boundary against the walked track, for the WalkProof section. */
export function WalkCompare({ tone = "light" }: { tone?: "light" | "dark" }) {
  const ink = tone === "dark" ? "233,239,235" : "16,35,27";
  const gold = tone === "dark" ? "#E3B04B" : GOLD;
  return (
    <svg viewBox="0 0 420 320" className="h-auto w-full" role="img" aria-label="A drawn plot boundary with the GPS track of the walk around it laid on top. The track follows the boundary closely.">
      {Array.from({ length: 5 }, (_, i) => (
        <line key={`v${i}`} x1={(i + 1) * 70} y1="0" x2={(i + 1) * 70} y2="320" stroke={`rgba(${ink},0.07)`} />
      ))}
      {Array.from({ length: 4 }, (_, i) => (
        <line key={`h${i}`} x1="0" y1={(i + 1) * 64} x2="420" y2={(i + 1) * 64} stroke={`rgba(${ink},0.07)`} />
      ))}
      <polygon points="60,70 300,40 360,250 90,280" fill={`rgba(${ink},0.04)`} stroke={`rgba(${ink},0.8)`} strokeWidth="1.6" strokeDasharray="6 5" />
      <path
        d="M63 74 L120 66 L182 58 L240 50 L297 44 L310 88 L324 136 L338 186 L356 247 L290 255 L222 263 L156 271 L93 277 L84 224 L76 172 L68 120 Z"
        fill="rgba(200,150,46,0.08)"
        stroke={gold}
        strokeWidth="2.4"
        strokeLinejoin="round"
      />
      {[
        [63, 74],
        [182, 58],
        [297, 44],
        [324, 136],
        [356, 247],
        [222, 263],
        [93, 277],
        [76, 172],
      ].map(([x, y]) => (
        <circle key={`${x}-${y}`} cx={x} cy={y} r="3" fill={gold} />
      ))}
      <text x="64" y="50" fill={`rgba(${ink},0.7)`} fontSize="11" fontFamily="IBM Plex Sans, sans-serif">Drawn boundary</text>
      <text x="300" y="282" fill={gold} fontSize="11" fontFamily="IBM Plex Sans, sans-serif">GPS walk</text>
    </svg>
  );
}

/** Circular stamp shown on the evidence pack once a shipment is declared. */
export function Seal({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 120 120" className={className} role="img" aria-label="Declared and locked">
      <defs>
        <path id="lp-seal-arc" d="M60 60 m-44 0 a44 44 0 1 1 88 0 a44 44 0 1 1 -88 0" />
      </defs>
      <circle cx="60" cy="60" r="56" fill="none" stroke="#1E4A3A" strokeWidth="2" />
      <circle cx="60" cy="60" r="34" fill="none" stroke="#1E4A3A" strokeWidth="1.2" />
      <text fill="#1E4A3A" fontSize="10.5" fontWeight="600" letterSpacing="2.2" fontFamily="IBM Plex Sans, sans-serif">
        <textPath href="#lp-seal-arc">DECLARED · LOCKED · EVIDENCE FROZEN ·</textPath>
      </text>
      <path d="M46 70 60 42 74 70" fill="none" stroke="#1E4A3A" strokeWidth="3" strokeLinejoin="round" strokeLinecap="round" />
      <path d="M51 61h18" stroke="#1E4A3A" strokeWidth="2" strokeDasharray="2.5 2.5" strokeLinecap="round" />
      <circle cx="46" cy="70" r="2.6" fill="#1E4A3A" />
      <circle cx="74" cy="70" r="2.6" fill="#1E4A3A" />
      <circle cx="60" cy="42" r="2.6" fill="#1E4A3A" />
    </svg>
  );
}
