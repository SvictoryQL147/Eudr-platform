"use client";

import { ArrowRight, Check } from "lucide-react";
import Link from "next/link";
import { ScreenButton } from "@/components/Screening";
import { Can } from "@/lib/auth";
import type { Permission } from "@/lib/types";
import { cn } from "@/lib/utils";

/* The route to a first declared shipment, shown on the overview until it's
   done. One step is open at a time, with the action that moves it forward;
   the finished steps stay on the line so people can see how far they've come. */

export interface JourneyStep {
  done: boolean;
  label: string;
  why: string;
  primary: { label: string; href?: string; screen?: boolean };
  secondary?: { label: string; href: string };
  perm?: Permission;
}

export function FirstRun({ steps, organization }: { steps: JourneyStep[]; organization: string }) {
  const current = steps.findIndex((s) => !s.done);
  if (current === -1) return null;
  const step = steps[current];
  const doneCount = steps.filter((s) => s.done).length;
  const fresh = doneCount === 0;

  return (
    <section
      aria-labelledby="firstrun-title"
      className="relative mb-7 overflow-hidden rounded-xl border border-[#E3B04B]/25 bg-[radial-gradient(90%_120%_at_100%_0%,rgba(227,176,75,0.10),transparent_60%),hsl(var(--card))]"
    >
      <div className="grid grid-cols-1 gap-8 p-6 sm:p-8 lg:grid-cols-[1.1fr_1fr] lg:gap-12">
        <div>
          <p className="text-sm text-[#E3B04B]">{fresh ? `Welcome to Ala Trace, ${organization}` : `Step ${current + 1} of ${steps.length}`}</p>
          <h2 id="firstrun-title" className="mt-2 max-w-[22ch] font-display text-[1.9rem] font-semibold leading-[1.1] sm:text-[2.2rem]">
            {fresh ? "Your first shipment, from farm to port." : step.label}
          </h2>
          <p className="mt-3 max-w-[48ch] leading-relaxed text-muted-foreground">
            {fresh
              ? `Six steps turn your farmer list into an evidence pack an EU buyer accepts. Start with step 1: ${step.label.toLowerCase()}. ${step.why}`
              : step.why}
          </p>
          <div className="mt-6 flex flex-wrap items-center gap-3">
            <Can perm={step.perm || "records.write"}>
              {step.primary.screen ? (
                <ScreenButton label={step.primary.label} variant="primary" />
              ) : (
                <Link
                  href={step.primary.href!}
                  className="inline-flex h-11 items-center gap-2 rounded-md bg-primary px-5 text-sm font-semibold text-primary-foreground hover:bg-primary/90"
                >
                  {step.primary.label}
                  <ArrowRight className="h-4 w-4" />
                </Link>
              )}
            </Can>
            {step.secondary && (
              <Link href={step.secondary.href} className="inline-flex h-11 items-center rounded-md border border-input px-4 text-sm font-medium hover:bg-accent">
                {step.secondary.label}
              </Link>
            )}
          </div>
        </div>

        {/* the route: finished steps solid, the open one lit, the rest dashed */}
        <ol className="relative self-center">
          {steps.map((s, i) => {
            const state = s.done ? "done" : i === current ? "now" : "later";
            return (
              <li key={s.label} className="relative flex items-center gap-4 pb-4 last:pb-0">
                {i < steps.length - 1 && (
                  <span
                    aria-hidden
                    className={cn(
                      "absolute left-[11px] top-6 h-[calc(100%-12px)] border-l-2",
                      s.done ? "border-[#E3B04B]" : "border-dashed border-muted-foreground/30",
                    )}
                  />
                )}
                <span
                  aria-hidden
                  className={cn(
                    "relative z-10 flex h-6 w-6 flex-none items-center justify-center rounded-full border-2 text-[11px] font-semibold tabular-nums",
                    state === "done" && "border-[#E3B04B] bg-[#E3B04B] text-[#0D1A15]",
                    state === "now" && "border-[#E3B04B] bg-background text-[#E3B04B]",
                    state === "later" && "border-muted-foreground/40 bg-background text-muted-foreground",
                  )}
                >
                  {state === "done" ? <Check className="h-3.5 w-3.5" strokeWidth={3} /> : i + 1}
                </span>
                <span
                  className={cn(
                    "text-sm",
                    state === "done" && "text-muted-foreground",
                    state === "now" && "font-medium text-foreground",
                    state === "later" && "text-muted-foreground/80",
                  )}
                >
                  {s.label}
                  {state === "now" && <span className="sr-only"> (current step)</span>}
                  {state === "done" && <span className="sr-only"> (done)</span>}
                </span>
              </li>
            );
          })}
        </ol>
      </div>
    </section>
  );
}
