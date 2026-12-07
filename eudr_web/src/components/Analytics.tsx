"use client";

import Link from "next/link";
import Script from "next/script";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { GA_ID, getChoice, isTrackedPath, setChoice, track, type Choice } from "@/lib/analytics";

/* Loads Google Analytics on the public pages only, after the visitor
   accepts, and shows the cookie choice there. Elements marked
   data-track="<event>" send that event when clicked (the landing page's
   "Check one shipment free" buttons use generate_lead). */
export function Analytics() {
  const path = usePathname() || "/";
  const tracked = isTrackedPath(path);
  const [choice, setLocal] = useState<Choice | null | "unknown">("unknown");

  useEffect(() => {
    setLocal(getChoice());
    const on = (e: Event) => setLocal((e as CustomEvent<Choice>).detail);
    window.addEventListener("ala-cookie-choice", on);
    return () => window.removeEventListener("ala-cookie-choice", on);
  }, []);

  // Google's own off switch: once someone signs in and the app opens in the same tab,
  // gtag stays in memory, so turn it off on every page that isn't public.
  useEffect(() => {
    if (GA_ID) (window as unknown as Record<string, boolean>)[`ga-disable-${GA_ID}`] = !tracked;
  }, [tracked]);

  // page views on client-side navigation between public pages
  useEffect(() => {
    if (tracked && choice === "accepted") track("page_view", { page_path: path, page_location: window.location.href });
  }, [path, tracked, choice]);

  // clicks on anything marked data-track
  useEffect(() => {
    if (!tracked) return;
    const onClick = (e: MouseEvent) => {
      const el = (e.target as HTMLElement | null)?.closest<HTMLElement>("[data-track]");
      if (el) track(el.dataset.track!, { location: el.dataset.trackLocation || path });
    };
    document.addEventListener("click", onClick);
    return () => document.removeEventListener("click", onClick);
  }, [tracked, path]);

  if (!GA_ID || !tracked) return null;

  return (
    <>
      {choice === "accepted" && (
        <>
          <Script src={`https://www.googletagmanager.com/gtag/js?id=${GA_ID}`} strategy="afterInteractive" />
          <Script id="ga-init" strategy="afterInteractive">
            {`window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}window.gtag=gtag;gtag('js',new Date());gtag('consent','default',{ad_storage:'granted',ad_user_data:'granted',ad_personalization:'denied',analytics_storage:'granted'});gtag('config','${GA_ID}',{send_page_view:false});gtag('event','page_view',{page_path:location.pathname,page_location:location.href});`}
          </Script>
        </>
      )}
      {choice === null && (
        <div
          role="region"
          aria-label="Cookie choice"
          className="fixed inset-x-3 bottom-3 z-[70] mx-auto max-w-xl rounded-lg border border-border bg-card/95 p-4 text-sm text-foreground shadow-[0_24px_60px_-20px_rgba(0,0,0,0.7)] backdrop-blur sm:inset-x-6 sm:bottom-6"
        >
          <p className="leading-relaxed text-muted-foreground">
            We&apos;d like to use Google Analytics on these public pages to see which visits lead to sign-ups. It&apos;s never used inside the app or on farm
            data.{" "}
            <Link href="/privacy#cookies" className="text-gold-ink underline underline-offset-2">
              Privacy
            </Link>
          </p>
          <div className="mt-3 flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => setChoice("accepted")}
              className="inline-flex h-10 items-center rounded-md bg-primary px-4 font-semibold text-primary-foreground hover:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E3B04B] focus-visible:ring-offset-2 focus-visible:ring-offset-[#12241D]"
            >
              Allow analytics
            </button>
            <button
              type="button"
              onClick={() => setChoice("declined")}
              className="inline-flex h-10 items-center rounded-md border border-input px-4 font-medium hover:bg-secondary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E3B04B]"
            >
              No thanks
            </button>
          </div>
        </div>
      )}
    </>
  );
}
