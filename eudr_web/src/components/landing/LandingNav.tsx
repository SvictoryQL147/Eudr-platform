"use client";

import { Menu, X } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Logo } from "@/components/brand/Logo";
import { useAuth } from "@/lib/auth";
import { cn } from "@/lib/utils";

const LINKS = [
  ["How it works", "#how"],
  ["Crops", "#crops"],
  ["For buyers", "#buyers"],
  ["Pilot", "#pilot"],
  ["Questions", "#faq"],
];

export function LandingNav() {
  const { user, loading } = useAuth();
  const [scrolled, setScrolled] = useState(false);
  const [open, setOpen] = useState(false);
  useEffect(() => {
    const on = () => setScrolled(window.scrollY > 8);
    on();
    window.addEventListener("scroll", on, { passive: true });
    return () => window.removeEventListener("scroll", on);
  }, []);
  return (
    <header className={cn("sticky top-0 z-50 bg-background/95 transition-colors", scrolled ? "border-b border-border" : "border-b border-transparent")}>
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-5 sm:px-8">
        <Link href="/" aria-label="Ala Trace home">
          <Logo size={28} />
        </Link>
        <nav className="hidden items-center gap-8 text-sm text-muted-foreground md:flex">
          {LINKS.map(([l, h]) => (
            <a key={h} href={h} className="hover:text-foreground">
              {l}
            </a>
          ))}
        </nav>
        <div className="hidden items-center gap-2 md:flex">
          {!loading && user ? (
            <Link href="/dashboard" className="inline-flex h-9 items-center rounded-md bg-primary px-4 text-sm font-medium text-primary-foreground hover:bg-primary/90">
              Open your workspace
            </Link>
          ) : (
            <>
              <Link href="/login" className="inline-flex h-9 items-center rounded-md px-3 text-sm text-foreground hover:bg-secondary">
                Sign in
              </Link>
              <Link href="/register" className="inline-flex h-9 items-center rounded-md bg-primary px-4 text-sm font-medium text-primary-foreground hover:bg-primary/90">
                Create an account
              </Link>
            </>
          )}
        </div>
        <button className="rounded-md p-2 md:hidden" onClick={() => setOpen(!open)} aria-label={open ? "Close menu" : "Open menu"} aria-expanded={open}>
          {open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </div>
      {open && (
        <div className="border-t border-border bg-background px-5 pb-5 md:hidden">
          {LINKS.map(([l, h]) => (
            <a key={h} href={h} onClick={() => setOpen(false)} className="block border-b border-border py-3 text-sm">
              {l}
            </a>
          ))}
          <div className="mt-4 grid grid-cols-2 gap-2">
            <Link href={user ? "/dashboard" : "/login"} className="inline-flex h-10 items-center justify-center rounded-md border border-input text-sm">
              {user ? "Your workspace" : "Sign in"}
            </Link>
            <Link href="/register" className="inline-flex h-10 items-center justify-center rounded-md bg-primary text-sm font-medium text-primary-foreground">
              Create an account
            </Link>
          </div>
        </div>
      )}
    </header>
  );
}
