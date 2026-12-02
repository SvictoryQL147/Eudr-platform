"use client";

import Link from "next/link";
import { cn } from "@/lib/utils";

/* The trace line: the route a sack of cocoa takes from plot to port, drawn
   as stations on one path. The same picture appears on the landing page
   (the walked boundary) and runs through the app: the path is solid gold as
   far as the record is complete and dashed from the first gap onwards. */

export type Tone = "ok" | "warn" | "bad" | "empty";

export interface Station {
  label: string;
  value: React.ReactNode;
  sub?: React.ReactNode;
  tone: Tone;
  href?: string;
}

const NODE: Record<Tone, string> = {
  ok: "border-[#7CC49A] bg-[#7CC49A]",
  warn: "border-[#E3B04B] bg-[#E3B04B]",
  bad: "border-[#E07A66] bg-[#E07A66]",
  empty: "border-muted-foreground/50 bg-background",
};
const VALUE: Record<Tone, string> = {
  ok: "text-foreground",
  warn: "text-[#E3B04B]",
  bad: "text-[#E07A66]",
  empty: "text-muted-foreground",
};

export function TraceLine({ stations, className }: { stations: Station[]; className?: string }) {
  // the path stays solid up to the last station before the first gap
  const firstGap = stations.findIndex((s) => s.tone !== "ok");
  const solidUntil = firstGap === -1 ? stations.length - 1 : Math.max(0, firstGap);

  return (
    <ol className={cn("relative grid grid-cols-1 gap-0 md:grid-flow-col md:auto-cols-fr", className)}>
      {stations.map((s, i) => {
        const inner = (
          <>
            {/* connector to the next station */}
            {i < stations.length - 1 && (
              <span
                aria-hidden
                className={cn(
                  "absolute left-[7px] top-[18px] h-[calc(100%-4px)] w-0 border-l-2 md:left-[18px] md:top-[7px] md:h-0 md:w-[calc(100%-4px)] md:border-l-0 md:border-t-2",
                  i < solidUntil ? "border-[#E3B04B]" : "border-dashed border-muted-foreground/35",
                )}
              />
            )}
            <span aria-hidden className={cn("relative z-10 block h-4 w-4 flex-none rounded-full border-2", NODE[s.tone], s.tone === "warn" && i === firstGap && "lp-pulse")} />
            <span className="min-w-0 md:mt-4 md:block">
              <span className="block text-xs text-muted-foreground">{s.label}</span>
              <span className={cn("mt-0.5 block font-display text-[1.65rem] font-medium leading-none tabular-nums", VALUE[s.tone])}>{s.value}</span>
              {s.sub && <span className="mt-1 block text-xs text-muted-foreground">{s.sub}</span>}
            </span>
          </>
        );
        const cls = "relative flex gap-4 pb-6 pr-3 md:block md:pb-0";
        return (
          <li key={s.label}>
            {s.href ? (
              <Link href={s.href} className={cn(cls, "group rounded-md outline-none focus-visible:ring-2 focus-visible:ring-ring")}>
                {inner}
              </Link>
            ) : (
              <div className={cls}>{inner}</div>
            )}
          </li>
        );
      })}
    </ol>
  );
}
