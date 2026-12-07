import Link from "next/link";
import { Contours } from "@/components/site/Contours";
import { CHECK_HREF } from "@/components/site/SiteShell";
import { cn } from "@/lib/utils";

export const BTN_PRIMARY =
  "inline-flex h-12 items-center justify-center rounded-md bg-primary px-6 text-[15px] font-semibold text-primary-foreground transition-colors hover:bg-primary/90";
export const BTN_OUTLINE =
  "inline-flex h-12 items-center justify-center rounded-md border border-input bg-white px-6 text-[15px] font-semibold text-primary transition-colors hover:bg-accent";

/** Opening of an inner page: a title, a line of context and room for a photo. */
export function PageIntro({ kicker, title, children, aside }: { kicker: string; title: string; children: React.ReactNode; aside?: React.ReactNode }) {
  return (
    <section className="relative overflow-hidden border-b border-border bg-background">
      <Contours className="pointer-events-none absolute inset-0 h-full w-full text-primary/[0.09]" />
      <div className="relative mx-auto grid max-w-7xl grid-cols-1 items-center gap-12 px-5 py-16 sm:px-8 lg:grid-cols-[1fr_1fr] lg:py-20">
        <div>
          <p className="inline-flex rounded-full bg-accent px-3.5 py-1.5 text-sm font-medium text-primary">{kicker}</p>
          <h1 className="mt-5 max-w-[16ch] font-display text-[2.6rem] font-semibold leading-[1.05] tracking-[-0.01em] text-[#0E2F22] sm:text-[3.4rem]">{title}</h1>
          <div className="mt-6 max-w-[52ch] text-[17px] leading-relaxed text-muted-foreground">{children}</div>
        </div>
        {aside}
      </div>
    </section>
  );
}

/** The forest-green close at the end of every page. */
export function CtaBand({ title, body, className }: { title: string; body: string; className?: string }) {
  return (
    <section className={cn("px-5 py-20 sm:px-8", className)}>
      <div className="relative mx-auto flex max-w-7xl flex-col gap-8 overflow-hidden rounded-2xl bg-primary px-8 py-14 text-white sm:px-12 lg:flex-row lg:items-end lg:justify-between">
        <Contours className="pointer-events-none absolute inset-0 h-full w-full text-white/[0.11]" />
        <div className="relative">
          <h2 className="max-w-[24ch] font-display text-[2rem] font-semibold leading-[1.12] sm:text-[2.3rem]">{title}</h2>
          <p className="mt-4 max-w-[52ch] leading-relaxed text-white/80">{body}</p>
        </div>
        <div className="relative flex flex-wrap gap-3">
          <a href={CHECK_HREF} data-track="generate_lead" className="inline-flex h-12 items-center rounded-md bg-white px-6 text-[15px] font-semibold text-primary hover:bg-accent">
            Request a free check
          </a>
          <Link href="/register" className="inline-flex h-12 items-center rounded-md border border-white/40 px-6 text-[15px] font-semibold text-white hover:bg-white/10">
            Try it yourself
          </Link>
        </div>
      </div>
    </section>
  );
}
