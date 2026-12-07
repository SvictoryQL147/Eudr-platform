"use client";

import { Menu, X } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { Logo } from "@/components/brand/Logo";
import { useAuth } from "@/lib/auth";
import { cn } from "@/lib/utils";

export const SITE_LINKS = [
  ["How it works", "/how-it-works"],
  ["For EU buyers", "/buyers"],
  ["Crops", "/crops"],
  ["About", "/about"],
] as const;

const CONTACT = process.env.NEXT_PUBLIC_CONTACT_EMAIL;
const APP = process.env.NEXT_PUBLIC_APP_NAME || "Ala Trace";
/** The free shipment check: an email when a contact address is set, else sign-up. */
export const CHECK_HREF = CONTACT ? `mailto:${CONTACT}?subject=${encodeURIComponent(`${APP}: free readiness check`)}` : "/register";

export function SiteNav() {
  const { user, loading } = useAuth();
  const path = usePathname();
  const [scrolled, setScrolled] = useState(false);
  const [open, setOpen] = useState(false);
  useEffect(() => {
    const on = () => setScrolled(window.scrollY > 8);
    on();
    window.addEventListener("scroll", on, { passive: true });
    return () => window.removeEventListener("scroll", on);
  }, []);
  useEffect(() => setOpen(false), [path]);

  return (
    <header className={cn("sticky top-0 z-50 bg-white/95 backdrop-blur transition-colors", scrolled ? "border-b border-border" : "border-b border-transparent")}>
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-6 px-5 sm:px-8">
        <Link href="/" aria-label="Ala Trace home">
          <Logo size={30} />
        </Link>
        <nav aria-label="Main" className="hidden items-center gap-7 text-[15px] lg:flex">
          {SITE_LINKS.map(([l, h]) => (
            <Link
              key={h}
              href={h}
              aria-current={path === h ? "page" : undefined}
              className={cn("transition-colors hover:text-primary", path === h ? "font-medium text-primary" : "text-muted-foreground")}
            >
              {l}
            </Link>
          ))}
        </nav>
        <div className="hidden items-center gap-2 lg:flex">
          {!loading && user ? (
            <Link href="/dashboard" className="inline-flex h-10 items-center rounded-md bg-primary px-4 text-sm font-semibold text-primary-foreground hover:bg-primary/90">
              Open your workspace
            </Link>
          ) : (
            <>
              <Link href="/login" className="inline-flex h-10 items-center rounded-md px-3 text-sm font-medium text-foreground hover:bg-secondary">
                Sign in
              </Link>
              <a href={CHECK_HREF} data-track="generate_lead" className="inline-flex h-10 items-center rounded-md bg-primary px-4 text-sm font-semibold text-primary-foreground hover:bg-primary/90">
                Check one shipment free
              </a>
            </>
          )}
        </div>
        <button type="button" className="-mr-2 rounded-md p-2.5 lg:hidden" onClick={() => setOpen(!open)} aria-label={open ? "Close menu" : "Open menu"} aria-expanded={open}>
          {open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </div>
      {open && (
        <div className="border-t border-border bg-white px-5 pb-5 lg:hidden">
          {SITE_LINKS.map(([l, h]) => (
            <Link key={h} href={h} aria-current={path === h ? "page" : undefined} className={cn("block border-b border-border py-3.5 text-[15px]", path === h && "font-medium text-primary")}>
              {l}
            </Link>
          ))}
          <div className="mt-4 grid grid-cols-2 gap-2">
            <Link href={user ? "/dashboard" : "/login"} className="inline-flex h-11 items-center justify-center rounded-md border border-input text-sm font-medium">
              {user ? "Your workspace" : "Sign in"}
            </Link>
            <a href={CHECK_HREF} data-track="generate_lead" className="inline-flex h-11 items-center justify-center rounded-md bg-primary text-sm font-semibold text-primary-foreground">
              Free shipment check
            </a>
          </div>
        </div>
      )}
    </header>
  );
}

export function SiteFooter() {
  return (
    <footer className="border-t border-border bg-white">
      <div className="mx-auto grid max-w-7xl grid-cols-1 gap-10 px-5 py-12 text-sm sm:px-8 md:grid-cols-[1.4fr_1fr_1fr]">
        <div>
          <Logo size={28} sub="Farm to export traceability" />
          <p className="mt-4 max-w-[40ch] leading-relaxed text-muted-foreground">
            Built in Lagos for Nigerian exporters, cooperatives and the EU buyers who need proof of where every bag grew.
          </p>
        </div>
        <nav aria-label="Site" className="flex flex-col gap-2.5">
          <p className="font-medium">Product</p>
          {SITE_LINKS.map(([l, h]) => (
            <Link key={h} href={h} className="text-muted-foreground hover:text-primary">
              {l}
            </Link>
          ))}
          <Link href="/#faq" className="text-muted-foreground hover:text-primary">
            Questions
          </Link>
        </nav>
        <nav aria-label="Account and legal" className="flex flex-col gap-2.5">
          <p className="font-medium">Account</p>
          <Link href="/login" className="text-muted-foreground hover:text-primary">Sign in</Link>
          <Link href="/register" className="text-muted-foreground hover:text-primary">Create an account</Link>
          <Link href="/privacy" className="text-muted-foreground hover:text-primary">Privacy</Link>
          <Link href="/terms" className="text-muted-foreground hover:text-primary">Terms</Link>
        </nav>
      </div>
      <div className="border-t border-border">
        <p className="mx-auto max-w-7xl px-5 py-5 text-xs text-muted-foreground sm:px-8">
          Deforestation screening by Whisp (FAO and the Forest Data Partnership, MIT licence).
        </p>
      </div>
    </footer>
  );
}

/** Nav, skip link, page body and footer for every public page. */
export function SiteShell({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-screen bg-white text-foreground">
      <a href="#main" className="sr-only z-[60] rounded-md bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground focus:not-sr-only focus:fixed focus:left-4 focus:top-4">
        Skip to content
      </a>
      <SiteNav />
      <main id="main" tabIndex={-1} className="outline-none">
        {children}
      </main>
      <SiteFooter />
    </div>
  );
}
