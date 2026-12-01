"use client";

import { useEffect, useRef } from "react";
import { cn } from "@/lib/utils";

/* The landing hero's background: a night survey of a cocoa district. Field
   outlines tile the land between forest patches and a river; gold GPS walks
   keep tracing plots, and each finished walk lights its plot moss green. A
   few plots fail screening and flicker brick red. The pointer works like a
   torch and reads out the nearest plot's coordinates.

   One canvas, no libraries. Static layers are cached off-screen; each frame
   only draws the lit plots, the walks in progress and the torch. Paused when
   off-screen or the tab is hidden; still and fully lit for reduced motion. */

type Pt = [number, number];
type Plot = {
  pts: Pt[];
  c: Pt;
  state: 0 | 1 | 2; // 0 waiting, 1 verified, 2 blocked
  litAt: number;
  phase: number;
};
type Walk = { plot: Plot; path: Pt[]; cum: number[]; len: number; start: number; dur: number };

const GOLD = "227,176,75";
const MOSS = "124,196,154";
const BRICK = "224,122,102";
const INK = "233,239,235";

function rng(seed: number) {
  let s = seed >>> 0;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function build(w: number, h: number, mobile: boolean) {
  const r = rng(1801); // HS code for cocoa beans
  const cs = mobile ? 54 : 46;
  const angle = -0.21;
  const cx = w / 2;
  const cy = h / 2;
  const cos = Math.cos(angle);
  const sin = Math.sin(angle);
  const span = Math.hypot(w, h);
  const n = Math.ceil(span / cs) + 2;
  const off = -span / 2 - cs;

  // forest patches and a river, in screen space
  const forests = Array.from({ length: mobile ? 3 : 5 }, () => ({ x: r() * w, y: r() * h, rad: 70 + r() * 120 }));
  const river: Pt[] = [];
  for (let i = 0; i <= 40; i++) {
    const t = i / 40;
    river.push([t * w, h * 0.78 - t * h * 0.5 + Math.sin(t * 9) * 34 + Math.sin(t * 3.1) * 50]);
  }
  const nearRiver = (x: number, y: number) => river.some(([rx, ry]) => (rx - x) ** 2 + (ry - y) ** 2 < 30 * 30);
  const inForest = (x: number, y: number) => forests.some((f) => (f.x - x) ** 2 + (f.y - y) ** 2 < f.rad * f.rad);

  const grid: Pt[][] = [];
  for (let i = 0; i <= n; i++) {
    grid[i] = [];
    for (let j = 0; j <= n; j++) {
      const gx = off + i * cs + (r() - 0.5) * cs * 0.55;
      const gy = off + j * cs + (r() - 0.5) * cs * 0.55;
      grid[i][j] = [cx + gx * cos - gy * sin, cy + gx * sin + gy * cos];
    }
  }

  const plots: Plot[] = [];
  for (let i = 0; i < n; i++) {
    for (let j = 0; j < n; j++) {
      const pts: Pt[] = [grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]];
      const c: Pt = [(pts[0][0] + pts[2][0]) / 2, (pts[0][1] + pts[2][1]) / 2];
      if (c[0] < -cs || c[0] > w + cs || c[1] < -cs || c[1] > h + cs) continue;
      if (inForest(c[0], c[1]) || nearRiver(c[0], c[1])) continue;
      if (r() < 0.12) continue; // fallow land between farms
      // shrink slightly so neighbouring farms read as separate parcels
      const s = 0.9;
      const shrunk = pts.map(([x, y]) => [c[0] + (x - c[0]) * s, c[1] + (y - c[1]) * s] as Pt);
      // farms that touch a forest edge are the ones that fail screening
      const edge = forests.some((f) => Math.abs(Math.hypot(f.x - c[0], f.y - c[1]) - f.rad) < cs * 0.8);
      plots.push({ pts: shrunk, c, state: edge && r() < 0.45 ? 2 : 0, litAt: 0, phase: r() * 6.28 });
    }
  }
  return { plots, forests, river, rand: r };
}

function walkFor(plot: Plot, now: number, rand: () => number): Walk {
  const path: Pt[] = [];
  const steps = 7;
  for (let k = 0; k < 4; k++) {
    const [ax, ay] = plot.pts[k];
    const [bx, by] = plot.pts[(k + 1) % 4];
    for (let s = 0; s < steps; s++) {
      const t = s / steps;
      path.push([ax + (bx - ax) * t + (rand() - 0.5) * 3.2, ay + (by - ay) * t + (rand() - 0.5) * 3.2]);
    }
  }
  path.push(path[0]);
  const cum = [0];
  for (let k = 1; k < path.length; k++) cum.push(cum[k - 1] + Math.hypot(path[k][0] - path[k - 1][0], path[k][1] - path[k - 1][1]));
  return { plot, path, cum, len: cum[cum.length - 1], start: now, dur: 2600 + rand() * 1600 };
}

function poly(ctx: CanvasRenderingContext2D, pts: Pt[]) {
  ctx.beginPath();
  ctx.moveTo(pts[0][0], pts[0][1]);
  for (let k = 1; k < pts.length; k++) ctx.lineTo(pts[k][0], pts[k][1]);
  ctx.closePath();
}

export function HeroField({ className }: { className?: string }) {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    let w = 0;
    let h = 0;
    let dpr = 1;
    let mobile = false;
    let world = build(1, 1, false);
    let base: HTMLCanvasElement | null = null;
    let lit: HTMLCanvasElement | null = null;
    let walks: Walk[] = [];
    let raf = 0;
    let visible = true;
    let mouse: Pt | null = null;
    let lastSpawn = 0;
    const rings: { c: Pt; t: number }[] = [];

    const layer = () => {
      const c = document.createElement("canvas");
      c.width = Math.round(w * dpr);
      c.height = Math.round(h * dpr);
      const x = c.getContext("2d")!;
      x.scale(dpr, dpr);
      return [c, x] as const;
    };

    const paintBase = () => {
      const [c, x] = layer();
      // contours
      x.strokeStyle = `rgba(${INK},0.035)`;
      x.lineWidth = 1;
      for (let k = 0; k < 9; k++) {
        x.beginPath();
        for (let px = -20; px <= w + 20; px += 16) {
          const py = (h / 9) * k + Math.sin(px / 140 + k) * 26 + Math.sin(px / 53 + k * 2) * 8;
          if (px === -20) x.moveTo(px, py);
          else x.lineTo(px, py);
        }
        x.stroke();
      }
      // forest: dense canopy dots
      const r = rng(7);
      for (const f of world.forests) {
        const count = Math.round((f.rad * f.rad) / 90);
        for (let k = 0; k < count; k++) {
          const a = r() * Math.PI * 2;
          const d = Math.sqrt(r()) * f.rad;
          x.fillStyle = `rgba(${MOSS},${0.08 + r() * 0.12})`;
          x.beginPath();
          x.arc(f.x + Math.cos(a) * d, f.y + Math.sin(a) * d, 0.8 + r() * 1.6, 0, 6.29);
          x.fill();
        }
      }
      // river
      x.strokeStyle = "rgba(120,170,200,0.16)";
      x.lineWidth = 7;
      x.lineCap = "round";
      x.lineJoin = "round";
      x.beginPath();
      world.river.forEach(([rx, ry], i) => (i ? x.lineTo(rx, ry) : x.moveTo(rx, ry)));
      x.stroke();
      // every farm outline
      x.lineWidth = 1;
      x.strokeStyle = `rgba(${INK},0.075)`;
      for (const p of world.plots) {
        if (p.state === 2) continue;
        poly(x, p.pts);
        x.stroke();
      }
      base = c;
    };

    const paintLit = () => {
      const [c, x] = layer();
      x.lineWidth = 1.2;
      for (const p of world.plots) {
        if (p.state !== 1) continue;
        poly(x, p.pts);
        x.fillStyle = `rgba(${MOSS},0.1)`;
        x.fill();
        x.strokeStyle = `rgba(${MOSS},0.6)`;
        x.stroke();
      }
      lit = c;
    };

    const resize = () => {
      const rect = canvas.getBoundingClientRect();
      w = Math.max(1, rect.width);
      h = Math.max(1, rect.height);
      mobile = w < 768;
      dpr = Math.min(window.devicePixelRatio || 1, mobile ? 1 : 1.5);
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
      world = build(w, h, mobile);
      // start with a third of the district already verified
      for (const p of world.plots) if (p.state === 0 && world.rand() < (reduced ? 0.72 : 0.33)) p.state = 1;
      walks = [];
      paintBase();
      paintLit();
      if (reduced) frame(performance.now());
    };

    // Walks under the headline or the hero map would be wasted: skip plots
    // behind any element marked data-hf-cover.
    let covers: DOMRect[] = [];
    let coversAt = 0;
    const covered = (p: Plot) => covers.some((r) => p.c[0] > r.left - 20 && p.c[0] < r.right + 20 && p.c[1] > r.top - 20 && p.c[1] < r.bottom + 20);

    const spawn = (now: number) => {
      if (now - coversAt > 1000) {
        const box = canvas.getBoundingClientRect();
        covers = Array.from(canvas.parentElement?.querySelectorAll("[data-hf-cover]") ?? []).map((el) => {
          const r = el.getBoundingClientRect();
          return new DOMRect(r.left - box.left, r.top - box.top, r.width, r.height);
        });
        coversAt = now;
      }
      const open = world.plots.filter((p) => p.state === 0 && !walks.some((wk) => wk.plot === p));
      const waiting = open.filter((p) => !covered(p) && p.c[0] > 0 && p.c[0] < w && p.c[1] > 0 && p.c[1] < h * 0.92);
      if (open.length && !waiting.length) return;
      if (open.length === 0) {
        // the season turns over: clear the map and start again
        for (const p of world.plots) if (p.state === 1 && world.rand() < 0.7) p.state = 0;
        paintLit();
        return;
      }
      walks.push(walkFor(waiting[Math.floor(world.rand() * waiting.length)], now, world.rand));
    };

    const coords = (p: Plot) => {
      const lat = 7.1 + (h / 2 - p.c[1]) * 0.000021;
      const lon = 5.11 + (p.c[0] - w / 2) * 0.000021;
      return `${lat.toFixed(5)} N  ${lon.toFixed(5)} E`;
    };

    const frame = (now: number) => {
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, w, h);
      if (base) ctx.drawImage(base, 0, 0, w, h);
      if (lit) ctx.drawImage(lit, 0, 0, w, h);

      // plots that failed screening
      ctx.lineWidth = 1.2;
      for (const p of world.plots) {
        if (p.state !== 2) continue;
        const a = reduced ? 0.5 : 0.3 + 0.3 * (0.5 + 0.5 * Math.sin(now / 700 + p.phase));
        poly(ctx, p.pts);
        ctx.fillStyle = `rgba(${BRICK},${a * 0.14})`;
        ctx.fill();
        ctx.strokeStyle = `rgba(${BRICK},${a})`;
        ctx.stroke();
      }

      // torch
      if (mouse && !mobile) {
        const [mx, my] = mouse;
        let nearest: Plot | null = null;
        let best = 1e9;
        ctx.lineWidth = 1.2;
        for (const p of world.plots) {
          const d = Math.hypot(p.c[0] - mx, p.c[1] - my);
          if (d > 170) continue;
          if (d < best) {
            best = d;
            nearest = p;
          }
          poly(ctx, p.pts);
          const col = p.state === 1 ? MOSS : p.state === 2 ? BRICK : INK;
          ctx.strokeStyle = `rgba(${col},${0.5 * (1 - d / 170)})`;
          ctx.stroke();
        }
        const g = ctx.createRadialGradient(mx, my, 0, mx, my, 170);
        g.addColorStop(0, `rgba(${GOLD},0.07)`);
        g.addColorStop(1, `rgba(${GOLD},0)`);
        ctx.fillStyle = g;
        ctx.fillRect(mx - 170, my - 170, 340, 340);
        if (nearest && best < 60) {
          poly(ctx, nearest.pts);
          ctx.strokeStyle = `rgba(${GOLD},0.9)`;
          ctx.lineWidth = 1.6;
          ctx.stroke();
          for (const [vx, vy] of nearest.pts) {
            ctx.fillStyle = `rgb(${GOLD})`;
            ctx.beginPath();
            ctx.arc(vx, vy, 2.4, 0, 6.29);
            ctx.fill();
          }
          const label = coords(nearest);
          const status = nearest.state === 1 ? "Walked and verified" : nearest.state === 2 ? "Fails screening" : "Not walked yet";
          ctx.font = "500 11px 'IBM Plex Mono', ui-monospace, monospace";
          const tw = Math.max(ctx.measureText(label).width, ctx.measureText(status).width) + 16;
          const lx = Math.min(nearest.c[0] + 26, w - tw - 8);
          const ly = Math.max(nearest.c[1] - 40, 8);
          ctx.fillStyle = "rgba(13,26,21,0.88)";
          ctx.strokeStyle = `rgba(${INK},0.14)`;
          ctx.lineWidth = 1;
          ctx.beginPath();
          ctx.roundRect(lx, ly, tw, 38, 5);
          ctx.fill();
          ctx.stroke();
          ctx.fillStyle = `rgba(${INK},0.85)`;
          ctx.fillText(label, lx + 8, ly + 15);
          ctx.fillStyle = nearest.state === 1 ? `rgb(${MOSS})` : nearest.state === 2 ? `rgb(${BRICK})` : `rgba(${INK},0.55)`;
          ctx.font = "500 11px 'IBM Plex Sans', system-ui, sans-serif";
          ctx.fillText(status, lx + 8, ly + 30);
        }
      }

      if (!reduced) {
        // GPS walks in progress
        const maxWalks = mobile ? 2 : 7;
        if (walks.length < maxWalks && now - lastSpawn > (mobile ? 900 : 380)) {
          spawn(now);
          lastSpawn = now;
        }
        ctx.lineCap = "round";
        ctx.lineJoin = "round";
        walks = walks.filter((wk) => {
          const raw = Math.min(1, (now - wk.start) / wk.dur);
          const t = raw < 0.5 ? 2 * raw * raw : 1 - (-2 * raw + 2) ** 2 / 2;
          const target = t * wk.len;
          ctx.beginPath();
          ctx.moveTo(wk.path[0][0], wk.path[0][1]);
          let head: Pt = wk.path[0];
          for (let k = 1; k < wk.path.length; k++) {
            if (wk.cum[k] <= target) {
              ctx.lineTo(wk.path[k][0], wk.path[k][1]);
              head = wk.path[k];
            } else {
              const seg = wk.cum[k] - wk.cum[k - 1];
              const f = seg ? (target - wk.cum[k - 1]) / seg : 0;
              head = [wk.path[k - 1][0] + (wk.path[k][0] - wk.path[k - 1][0]) * f, wk.path[k - 1][1] + (wk.path[k][1] - wk.path[k - 1][1]) * f];
              ctx.lineTo(head[0], head[1]);
              break;
            }
          }
          ctx.strokeStyle = `rgba(${GOLD},0.85)`;
          ctx.lineWidth = 1.8;
          ctx.stroke();
          const glow = ctx.createRadialGradient(head[0], head[1], 0, head[0], head[1], 12);
          glow.addColorStop(0, `rgba(${GOLD},0.55)`);
          glow.addColorStop(1, `rgba(${GOLD},0)`);
          ctx.fillStyle = glow;
          ctx.fillRect(head[0] - 12, head[1] - 12, 24, 24);
          ctx.fillStyle = `rgb(${GOLD})`;
          ctx.beginPath();
          ctx.arc(head[0], head[1], 2.6, 0, 6.29);
          ctx.fill();
          if (raw >= 1) {
            wk.plot.state = 1;
            wk.plot.litAt = now;
            rings.push({ c: wk.plot.c, t: now });
            paintLit();
            return false;
          }
          return true;
        });
        // a short pulse where a plot has just been verified
        for (let k = rings.length - 1; k >= 0; k--) {
          const age = (now - rings[k].t) / 900;
          if (age >= 1) {
            rings.splice(k, 1);
            continue;
          }
          ctx.strokeStyle = `rgba(${MOSS},${0.6 * (1 - age)})`;
          ctx.lineWidth = 1.4;
          ctx.beginPath();
          ctx.arc(rings[k].c[0], rings[k].c[1], 6 + age * 30, 0, 6.29);
          ctx.stroke();
        }
      }
    };

    const loop = (now: number) => {
      if (visible && !document.hidden) frame(now);
      raf = requestAnimationFrame(loop);
    };

    resize();
    const ro = new ResizeObserver(() => resize());
    ro.observe(canvas);
    const io = new IntersectionObserver(([e]) => {
      visible = e.isIntersecting;
    });
    io.observe(canvas);
    const section = canvas.parentElement;
    const onMove = (e: PointerEvent) => {
      const rect = canvas.getBoundingClientRect();
      mouse = [e.clientX - rect.left, e.clientY - rect.top];
      if (reduced) frame(performance.now());
    };
    const onLeave = () => {
      mouse = null;
      if (reduced) frame(performance.now());
    };
    section?.addEventListener("pointermove", onMove);
    section?.addEventListener("pointerleave", onLeave);
    if (!reduced) raf = requestAnimationFrame(loop);

    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
      io.disconnect();
      section?.removeEventListener("pointermove", onMove);
      section?.removeEventListener("pointerleave", onLeave);
    };
  }, []);

  return (
    <canvas
      ref={ref}
      aria-hidden
      className={cn(
        "pointer-events-none absolute inset-0 h-full w-full",
        "[mask-image:linear-gradient(90deg,rgba(0,0,0,0.28)_0%,rgba(0,0,0,0.5)_35%,#000_62%),linear-gradient(180deg,#000_70%,transparent_100%)] [mask-composite:intersect] [-webkit-mask-composite:source-in]",
        className,
      )}
    />
  );
}
