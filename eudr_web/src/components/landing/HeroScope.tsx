"use client";

import { RotateCcw } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { cn } from "@/lib/utils";

/* The landing hero: a survey scope over cocoa farmland in Idanre.
   One orchestrated moment, about eight seconds long:
     1. the satellite ground fades in under a slight tilt
     2. a field agent walks the plot's boundary; the GPS trail draws live
        and the readout counts metres and coordinates
     3. the loop closes and a satellite scan sweeps the plot: it turns moss
        (low risk), while the plot cut into the forest reserve flashes brick
     4. the shipment card ticks its four checks
   Then it rests. "Replay survey" runs it again. With reduced motion the
   final state is shown straight away and nothing moves.
   The ground is drawn procedurally (no imagery is loaded), so it is
   seeded, identical on every visit and costs no network. */

const GOLD = "#E3B04B";
const MOSS = "#7CC49A";
const BRICK = "#E07A66";
const W = 640;
const H = 480;

type Pt = [number, number];
const P = (s: string): Pt[] => s.split(" ").map((p) => p.split(",").map(Number) as Pt);

const PLOTS: { pts: Pt[]; kind: "cocoa" | "field" | "young"; status: "ready" | "risk" | "blocked" }[] = [
  { pts: P("70,92 208,72 228,190 90,210"), kind: "cocoa", status: "ready" },
  { pts: P("230,70 360,60 380,170 245,188"), kind: "young", status: "ready" },
  { pts: P("90,226 240,206 258,350 110,370"), kind: "field", status: "risk" },
  { pts: P("385,60 518,76 528,188 398,168"), kind: "cocoa", status: "ready" },
  { pts: P("410,186 540,206 560,330 436,318"), kind: "cocoa", status: "blocked" },
  { pts: P("120,386 262,363 280,452 140,466"), kind: "young", status: "ready" },
  { pts: P("286,358 430,336 450,448 300,462"), kind: "field", status: "ready" },
];
const FOCUS: Pt[] = P("250,206 395,186 420,320 270,345");
const RESERVE: Pt[] = P("532,18 640,8 640,480 584,480 566,346 552,212 542,92");
// the GPS track: close to the drawn boundary but not on it, as a real walk is
const WALK: Pt[] = P(
  "252,208 272,205 291,201 311,199 331,196 350,193 368,190 383,189 394,188 398,205 402,221 405,239 408,256 411,273 413,290 416,305 418,318 399,322 380,326 361,330 341,333 321,336 301,339 286,341 272,343 269,326 266,309 263,292 261,275 258,258 256,241 254,224 252,208",
);

// map pixels to the sample coordinates printed on the plot corners
const lon = (x: number) => 5.11372 + ((x - 250) * 0.00175) / 170;
const lat = (y: number) => 7.10241 - ((y - 206) * 0.00164) / 139;
const METRES_PER_PX = 1.25; // the 100 m scale bar is 80 px

const CHECKS = [
  ["GPS walk matches the boundary", "98.6% overlap"],
  ["Satellite screening, 2020 cut-off", "Low risk"],
  ["EU plot file", "0 errors"],
  ["Declaration", "Locked, v1"],
] as const;

// timeline, in ms from the start
const T = { ground: 0, walkStart: 700, walkEnd: 5200, scanEnd: 6600, checks: [5300, 6700, 7300, 7900] };

/* ---------- the ground ---------- */

function mulberry(seed: number) {
  return () => {
    seed |= 0;
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function makeNoise(rand: () => number) {
  const N = 64;
  const g = Array.from({ length: N * N }, rand);
  const at = (x: number, y: number) => g[((y % N) + N) % N * N + (((x % N) + N) % N)];
  const smooth = (t: number) => t * t * (3 - 2 * t);
  const v = (x: number, y: number) => {
    const xi = Math.floor(x);
    const yi = Math.floor(y);
    const xf = smooth(x - xi);
    const yf = smooth(y - yi);
    const a = at(xi, yi) + (at(xi + 1, yi) - at(xi, yi)) * xf;
    const b = at(xi, yi + 1) + (at(xi + 1, yi + 1) - at(xi, yi + 1)) * xf;
    return a + (b - a) * yf;
  };
  return (x: number, y: number) => 0.55 * v(x, y) + 0.27 * v(x * 2.1, y * 2.1) + 0.13 * v(x * 4.3, y * 4.3) + 0.05 * v(x * 9, y * 9);
}

function polyPath(ctx: CanvasRenderingContext2D, pts: Pt[]) {
  ctx.beginPath();
  pts.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
  ctx.closePath();
}

function inPoly([x, y]: Pt, pts: Pt[]) {
  let inside = false;
  for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
    const [xi, yi] = pts[i];
    const [xj, yj] = pts[j];
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

function crowns(ctx: CanvasRenderingContext2D, rand: () => number, area: Pt[], count: number, r: [number, number], tone: [number, number, number]) {
  const xs = area.map((p) => p[0]);
  const ys = area.map((p) => p[1]);
  const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  for (let i = 0; i < count; i++) {
    const p: Pt = [x0 + rand() * (x1 - x0), y0 + rand() * (y1 - y0)];
    if (!inPoly(p, area)) continue;
    const rad = r[0] + rand() * (r[1] - r[0]);
    const k = 0.75 + rand() * 0.5;
    // shadow to the lower right, sunlit crown, small highlight: reads as canopy from above
    ctx.fillStyle = "rgba(4,10,6,0.45)";
    ctx.beginPath();
    ctx.arc(p[0] + rad * 0.35, p[1] + rad * 0.4, rad, 0, Math.PI * 2);
    ctx.fill();
    const g = ctx.createRadialGradient(p[0] - rad * 0.3, p[1] - rad * 0.35, rad * 0.1, p[0], p[1], rad);
    g.addColorStop(0, `rgba(${tone[0] * k + 30},${tone[1] * k + 34},${tone[2] * k + 18},0.95)`);
    g.addColorStop(1, `rgba(${tone[0] * k * 0.55},${tone[1] * k * 0.6},${tone[2] * k * 0.5},0.9)`);
    ctx.fillStyle = g;
    ctx.beginPath();
    ctx.arc(p[0], p[1], rad, 0, Math.PI * 2);
    ctx.fill();
  }
}

function rows(ctx: CanvasRenderingContext2D, area: Pt[], angle: number, gap: number, color: string) {
  ctx.save();
  polyPath(ctx, area);
  ctx.clip();
  ctx.translate(W / 2, H / 2);
  ctx.rotate(angle);
  ctx.strokeStyle = color;
  ctx.lineWidth = 1;
  for (let y = -H; y < H; y += gap) {
    ctx.beginPath();
    ctx.moveTo(-W, y);
    ctx.lineTo(W, y);
    ctx.stroke();
  }
  ctx.restore();
}

function paintGround(canvas: HTMLCanvasElement) {
  const scale = Math.min(2, window.devicePixelRatio || 1);
  canvas.width = W * scale;
  canvas.height = H * scale;
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  const rand = mulberry(20201231);
  const noise = makeNoise(rand);

  // 1. soil and undergrowth: low-frequency patches with fine grain
  const img = ctx.createImageData(canvas.width, canvas.height);
  for (let y = 0; y < canvas.height; y++) {
    for (let x = 0; x < canvas.width; x++) {
      const n = noise(x / (95 * scale), y / (95 * scale));
      const grain = (rand() - 0.5) * 10;
      const i = (y * canvas.width + x) * 4;
      img.data[i] = 30 + n * 26 + grain; // olive to laterite brown
      img.data[i + 1] = 40 + n * 24 + grain;
      img.data[i + 2] = 24 + n * 10 + grain * 0.6;
      img.data[i + 3] = 255;
    }
  }
  ctx.putImageData(img, 0, 0);
  ctx.scale(scale, scale);

  // 2. river, with a lighter sheen down the middle
  const river = () => {
    ctx.beginPath();
    ctx.moveTo(-10, 300);
    ctx.bezierCurveTo(60, 285, 70, 380, 40, 480);
  };
  ctx.lineCap = "round";
  river();
  ctx.strokeStyle = "rgba(12,32,34,0.95)";
  ctx.lineWidth = 16;
  ctx.stroke();
  river();
  ctx.strokeStyle = "rgba(70,120,118,0.35)";
  ctx.lineWidth = 4;
  ctx.stroke();

  // 3. laterite road between the plots
  ctx.beginPath();
  ctx.moveTo(0, 222);
  ctx.bezierCurveTo(160, 214, 300, 360, 640, 348);
  ctx.strokeStyle = "rgba(120,78,48,0.55)";
  ctx.lineWidth = 5;
  ctx.stroke();
  ctx.strokeStyle = "rgba(170,120,80,0.25)";
  ctx.lineWidth = 1.5;
  ctx.stroke();

  // 4. forest reserve: dense, dark, large crowns
  ctx.save();
  polyPath(ctx, RESERVE);
  ctx.clip();
  ctx.fillStyle = "rgba(10,26,14,0.65)";
  ctx.fillRect(0, 0, W, H);
  crowns(ctx, rand, RESERVE, 900, [5, 10], [34, 70, 34]);
  ctx.restore();

  // 5. farms: cocoa under shade trees, young cocoa, cleared fields with rows
  for (const plot of [...PLOTS.map((p) => ({ pts: p.pts, kind: p.kind })), { pts: FOCUS, kind: "cocoa" as const }]) {
    ctx.save();
    polyPath(ctx, plot.pts);
    ctx.clip();
    if (plot.kind === "field") {
      ctx.fillStyle = "rgba(92,78,44,0.45)";
      ctx.fillRect(0, 0, W, H);
      rows(ctx, plot.pts, -0.12, 5, "rgba(150,130,80,0.22)");
      crowns(ctx, rand, plot.pts, 18, [2.5, 4.5], [52, 80, 38]);
    } else if (plot.kind === "young") {
      ctx.fillStyle = "rgba(64,82,40,0.4)";
      ctx.fillRect(0, 0, W, H);
      rows(ctx, plot.pts, 0.08, 7, "rgba(40,60,28,0.35)");
      crowns(ctx, rand, plot.pts, 420, [1.6, 2.8], [58, 92, 40]);
    } else {
      crowns(ctx, rand, plot.pts, 520, [3, 6], [46, 84, 38]);
      crowns(ctx, rand, plot.pts, 14, [8, 12], [38, 76, 34]); // shade trees
    }
    ctx.restore();
  }

  // 6. scattered bush outside the farms
  for (let i = 0; i < 420; i++) {
    const p: Pt = [rand() * W, rand() * H];
    if ([...PLOTS.map((x) => x.pts), FOCUS, RESERVE].some((a) => inPoly(p, a))) continue;
    crowns(ctx, rand, [[p[0] - 6, p[1] - 6], [p[0] + 6, p[1] - 6], [p[0] + 6, p[1] + 6], [p[0] - 6, p[1] + 6]], 2, [2, 4.5], [44, 74, 36]);
  }

  // 7. grade it into the brand: cool the greens, deepen the edges
  ctx.fillStyle = "rgba(8,22,17,0.38)";
  ctx.fillRect(0, 0, W, H);
  const v = ctx.createRadialGradient(W * 0.55, H * 0.55, 80, W * 0.5, H * 0.5, 420);
  v.addColorStop(0, "rgba(0,0,0,0)");
  v.addColorStop(1, "rgba(4,12,9,0.75)");
  ctx.fillStyle = v;
  ctx.fillRect(0, 0, W, H);
}

/* ---------- the walk ---------- */

function useWalkGeometry() {
  return useMemo(() => {
    const seg: number[] = [0];
    for (let i = 1; i < WALK.length; i++) seg.push(seg[i - 1] + Math.hypot(WALK[i][0] - WALK[i - 1][0], WALK[i][1] - WALK[i - 1][1]));
    const total = seg[seg.length - 1];
    const at = (f: number) => {
      const d = f * total;
      let i = 1;
      while (i < seg.length - 1 && seg[i] < d) i++;
      const k = (d - seg[i - 1]) / (seg[i] - seg[i - 1] || 1);
      const p: Pt = [WALK[i - 1][0] + (WALK[i][0] - WALK[i - 1][0]) * k, WALK[i - 1][1] + (WALK[i][1] - WALK[i - 1][1]) * k];
      return { p, upto: [...WALK.slice(0, i), p] as Pt[], metres: d * METRES_PER_PX };
    };
    return { at, totalMetres: total * METRES_PER_PX };
  }, []);
}

const ease = (t: number) => (t < 0.5 ? 2 * t * t : 1 - (-2 * t + 2) ** 2 / 2);
const path = (pts: Pt[]) => pts.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`).join(" ");
const pts = (a: Pt[]) => a.map((p) => p.join(",")).join(" ");

export function HeroScope({ className }: { className?: string }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const frame = useRef<HTMLDivElement>(null);
  const [t, setT] = useState(0); // ms into the sequence
  const [reduced, setReduced] = useState(false);
  const [run, setRun] = useState(0);
  const geo = useWalkGeometry();

  useEffect(() => {
    setReduced(window.matchMedia("(prefers-reduced-motion: reduce)").matches);
    if (canvas.current) paintGround(canvas.current);
  }, []);

  // the timeline
  useEffect(() => {
    if (reduced) return setT(99999);
    let raf = 0;
    const start = performance.now();
    const tick = (now: number) => {
      const e = now - start;
      setT(e);
      if (e < T.checks[3] + 400) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [reduced, run]);

  // a little parallax: the scope leans towards the pointer
  const onMove = useCallback(
    (e: React.PointerEvent) => {
      if (reduced || e.pointerType !== "mouse" || !frame.current) return;
      const r = frame.current.getBoundingClientRect();
      const x = (e.clientX - r.left) / r.width - 0.5;
      const y = (e.clientY - r.top) / r.height - 0.5;
      frame.current.style.setProperty("--ry", `${x * 6}deg`);
      frame.current.style.setProperty("--rx", `${14 - y * 6}deg`);
    },
    [reduced],
  );
  const onLeave = () => {
    frame.current?.style.setProperty("--ry", "0deg");
    frame.current?.style.setProperty("--rx", "14deg");
  };

  const walkF = ease(Math.max(0, Math.min(1, (t - T.walkStart) / (T.walkEnd - T.walkStart))));
  const walk = geo.at(walkF);
  const walking = t >= T.walkStart && t < T.walkEnd;
  const closed = t >= T.walkEnd;
  const scanF = Math.max(0, Math.min(1, (t - T.walkEnd) / (T.scanEnd - T.walkEnd)));
  const screened = t >= T.scanEnd;
  const done = T.checks.filter((c) => t >= c).length;
  const groundIn = Math.min(1, t / 700);

  return (
    <figure className={cn("relative", className)}>
      <div className="relative [perspective:1400px]" onPointerMove={onMove} onPointerLeave={onLeave}>
        <div
          ref={frame}
          className="relative overflow-hidden rounded-xl border border-white/12 bg-[#081410] shadow-[0_50px_120px_-40px_rgba(0,0,0,0.9),0_0_0_1px_rgba(227,176,75,0.05)] transition-transform duration-700 ease-out [transform-style:preserve-3d] motion-reduce:transition-none"
          style={{ transform: reduced ? "none" : "rotateX(var(--rx,14deg)) rotateY(var(--ry,0deg)) rotateZ(-1.5deg) scale(0.97)" }}
        >
          <canvas ref={canvas} aria-hidden className="block aspect-[4/3] w-full" style={{ opacity: reduced ? 1 : groundIn, transition: "opacity 0.2s linear" }} />

          <svg
            viewBox={`0 0 ${W} ${H}`}
            className="absolute inset-0 h-full w-full"
            role="img"
            aria-label="Satellite view of cocoa farms in Idanre, Ondo. A field agent walks one plot's boundary with GPS, the plot is screened and passes as low risk, and a plot cut into the forest reserve is blocked."
          >
            <defs>
              <linearGradient id="hs-scan" x1="0" x2="1" y1="0" y2="0">
                <stop offset="0" stopColor={MOSS} stopOpacity="0" />
                <stop offset="0.8" stopColor={MOSS} stopOpacity="0.35" />
                <stop offset="1" stopColor="#E9EFEB" stopOpacity="0.9" />
              </linearGradient>
              <clipPath id="hs-focus">
                <polygon points={pts(FOCUS)} />
              </clipPath>
              <filter id="hs-glow" x="-50%" y="-50%" width="200%" height="200%">
                <feGaussianBlur stdDeviation="3" />
              </filter>
            </defs>

            {/* survey grid */}
            {Array.from({ length: 7 }, (_, i) => (
              <line key={`v${i}`} x1={(i + 1) * 80} y1="0" x2={(i + 1) * 80} y2={H} stroke="rgba(233,239,235,0.06)" />
            ))}
            {Array.from({ length: 5 }, (_, i) => (
              <line key={`h${i}`} x1="0" y1={(i + 1) * 80} x2={W} y2={(i + 1) * 80} stroke="rgba(233,239,235,0.06)" />
            ))}

            <polygon points={pts(RESERVE)} fill="none" stroke="rgba(124,196,154,0.55)" strokeDasharray="4 4" />
            <text x="606" y="250" fill="rgba(170,220,190,0.85)" fontSize="11" fontFamily="IBM Plex Sans, sans-serif" transform="rotate(-90 606 250)" textAnchor="middle">
              Forest reserve, 2020 baseline
            </text>

            {PLOTS.map((p, i) => {
              const blocked = p.status === "blocked";
              const flash = blocked && screened;
              const stroke = blocked ? (flash ? BRICK : "rgba(233,239,235,0.45)") : p.status === "risk" ? "rgba(227,176,75,0.7)" : "rgba(124,196,154,0.6)";
              return (
                <polygon
                  key={i}
                  points={pts(p.pts)}
                  fill={flash ? "rgba(224,122,102,0.22)" : "rgba(8,20,16,0.08)"}
                  stroke={stroke}
                  strokeWidth={flash ? 2 : 1.2}
                  strokeLinejoin="round"
                  style={{ transition: "fill .5s, stroke .5s" }}
                />
              );
            })}
            <g style={{ opacity: screened ? 1 : 0, transition: "opacity .5s" }}>
              <rect x="446" y="250" width="84" height="36" rx="4" fill="rgba(8,20,16,0.82)" />
              <text x="488" y="265" fill={BRICK} fontSize="12.5" fontWeight="600" fontFamily="IBM Plex Sans, sans-serif" textAnchor="middle">Blocked</text>
              <text x="488" y="279" fill="rgba(240,170,155,0.95)" fontSize="10.5" fontFamily="IBM Plex Sans, sans-serif" textAnchor="middle">cut into reserve</text>
            </g>
            <rect x="128" y="279" width="92" height="20" rx="4" fill="rgba(8,20,16,0.78)" />
            <text x="174" y="293" fill={GOLD} fontSize="12" fontWeight="600" fontFamily="IBM Plex Sans, sans-serif" textAnchor="middle">Needs evidence</text>

            {/* the plot: drawn boundary, then the walk, then the scan */}
            <polygon
              points={pts(FOCUS)}
              fill={screened ? "rgba(124,196,154,0.2)" : "rgba(227,176,75,0.06)"}
              stroke={screened ? MOSS : "rgba(233,239,235,0.9)"}
              strokeWidth={screened ? 2 : 1.6}
              strokeDasharray={screened ? undefined : "5 4"}
              strokeLinejoin="round"
              style={{ transition: "fill .6s, stroke .6s" }}
            />
            {closed && !screened && (
              <g clipPath="url(#hs-focus)">
                <rect x={240 + scanF * 200 - 80} y="170" width="80" height="190" fill="url(#hs-scan)" />
              </g>
            )}
            {walkF > 0 && (
              <>
                <path d={path(walk.upto)} fill="none" stroke={GOLD} strokeWidth="6" strokeOpacity="0.35" filter="url(#hs-glow)" strokeLinejoin="round" strokeLinecap="round" />
                <path d={path(walk.upto)} fill="none" stroke={GOLD} strokeWidth="2.4" strokeLinejoin="round" strokeLinecap="round" />
              </>
            )}
            {walking && (
              <g transform={`translate(${walk.p[0]} ${walk.p[1]})`}>
                <circle r="14" fill={GOLD} fillOpacity="0.16" />
                <circle r="6" fill={GOLD} stroke="#081410" strokeWidth="2" />
              </g>
            )}
            {FOCUS.map(([x, y]) => (
              <circle key={`${x}-${y}`} cx={x} cy={y} r="3.6" fill="#081410" stroke={screened ? MOSS : GOLD} strokeWidth="2" style={{ transition: "stroke .6s" }} />
            ))}
            <g style={{ opacity: screened ? 1 : 0, transition: "opacity .6s .2s" }}>
              <rect x="274" y="252" width="120" height="36" rx="4" fill="rgba(8,20,16,0.82)" />
              <text x="334" y="267" fill={MOSS} fontSize="12.5" fontWeight="600" fontFamily="IBM Plex Sans, sans-serif" textAnchor="middle">Low risk</text>
              <text x="334" y="281" fill="rgba(200,235,215,0.9)" fontSize="10.5" fontFamily="IBM Plex Sans, sans-serif" textAnchor="middle">no clearing since 2020</text>
            </g>

            {/* map furniture */}
            <g transform="translate(16 452)">
              <line x1="0" y1="0" x2="80" y2="0" stroke="rgba(233,239,235,0.6)" />
              <line x1="0" y1="-4" x2="0" y2="4" stroke="rgba(233,239,235,0.6)" />
              <line x1="80" y1="-4" x2="80" y2="4" stroke="rgba(233,239,235,0.6)" />
              <text x="40" y="-8" fill="rgba(233,239,235,0.65)" fontSize="10" fontFamily="IBM Plex Mono, monospace" textAnchor="middle">100 m</text>
            </g>
          </svg>

          {/* readout: what the phone in the field is reporting */}
          <div className="pointer-events-none absolute left-3 top-3 rounded-md border border-white/10 bg-[#081410]/80 px-2.5 py-1.5 font-mono text-[10px] leading-relaxed sm:px-3 sm:py-2 sm:text-[11px] text-[#C9D6CF] backdrop-blur-sm sm:left-4 sm:top-4">
            <p className="hidden text-[#9AAEA3] sm:block">Idanre, Ondo State</p>
            <p className="tabular-nums">
              {lat(walk.p[1]).toFixed(5)} N {lon(walk.p[0]).toFixed(5)} E
            </p>
            <p className="tabular-nums">
              {!walkF ? (
                "GPS ±3 m, ready"
              ) : !closed ? (
                <span className="text-[#E3B04B]">Walking {Math.round(walk.metres)} m</span>
              ) : !screened ? (
                <span className="text-[#E3B04B]">Loop closed, screening…</span>
              ) : (
                <span className="text-[#7CC49A]">{Math.round(geo.totalMetres)} m walked, 98.6% match</span>
              )}
            </p>
          </div>

          {!reduced && t > T.checks[3] && (
            <button
              type="button"
              onClick={() => setRun((r) => r + 1)}
              className="absolute bottom-3 right-3 inline-flex items-center gap-1.5 rounded-md border border-white/15 bg-[#081410]/80 px-2.5 py-1.5 text-xs text-[#C9D6CF] backdrop-blur-sm hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E3B04B]"
            >
              <RotateCcw className="h-3.5 w-3.5" /> Replay survey
            </button>
          )}
        </div>
      </div>

      {/* the shipment this plot clears */}
      <div className="relative z-10 -mt-6 ml-auto mr-3 w-[min(330px,92%)] rounded-lg border border-white/12 bg-[#12241D]/95 p-4 shadow-[0_24px_60px_-20px_rgba(0,0,0,0.7)] backdrop-blur sm:-mt-20 sm:mr-[-24px]">
        <div className="flex items-baseline justify-between gap-3">
          <p className="font-display text-[17px] font-semibold text-[#E9EFEB]">ALA-2026-0001</p>
          <p className="text-xs text-[#9AAEA3]">1,920 kg cocoa, Rotterdam</p>
        </div>
        <ul className="mt-3 space-y-2">
          {CHECKS.map(([label, value], i) => {
            const ok = i < done;
            return (
              <li key={label} className="flex items-center gap-2.5 text-[13px]">
                <span
                  aria-hidden
                  className={cn("flex h-4 w-4 flex-none items-center justify-center rounded-full border transition-colors duration-300", ok ? "border-[#7CC49A] bg-[#7CC49A]" : "border-white/25")}
                >
                  {ok && (
                    <svg viewBox="0 0 12 12" className="h-2.5 w-2.5">
                      <path d="M2.5 6.2 5 8.5l4.5-5" fill="none" stroke="#0D1A15" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
                    </svg>
                  )}
                </span>
                <span className={cn("flex-1 transition-colors", ok ? "text-[#E9EFEB]" : "text-[#9AAEA3]")}>{label}</span>
                <span className={cn("tabular-nums transition-opacity duration-300", ok ? "text-[#7CC49A] opacity-100" : "opacity-0")}>{value}</span>
              </li>
            );
          })}
        </ul>
        <span className="sr-only">{done === CHECKS.length ? "All checks passed; shipment declared and locked." : "Checks running."}</span>
      </div>
      <figcaption className="mt-4 flex flex-wrap gap-x-5 gap-y-2 text-xs text-[#9AAEA3]">
        <Key color={MOSS}>Low risk</Key>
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
