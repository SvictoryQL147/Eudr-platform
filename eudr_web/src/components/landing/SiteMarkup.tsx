"use client";

import { useEffect, useRef } from "react";
import { CHECK_HTML, CLOSING_HTML, HOME_HTML, INNER_HEADER_HTML } from "./markup";
import { mountSite } from "./siteFx";
import "./site.css";

/** The landing page, exactly as Wisdom designed it. */
export function HomeSite() {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => (ref.current ? mountSite(ref.current, "home") : undefined), []);
  return <div ref={ref} className="ds" dangerouslySetInnerHTML={{ __html: HOME_HTML }} />;
}

/** The free shipment check page. */
export function CheckSite() {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => (ref.current ? mountSite(ref.current, "check") : undefined), []);
  return <div ref={ref} className="ds ck" dangerouslySetInnerHTML={{ __html: CHECK_HTML }} />;
}

/** Header, page body and the closing call to action + footer for the inner pages. */
export function InnerSite({ children }: { children: React.ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => (ref.current ? mountSite(ref.current, "inner") : undefined), []);
  return (
    <div ref={ref} className="ds">
      <a href="#main" className="sr-only z-[60] rounded-full bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground focus:not-sr-only focus:fixed focus:left-4 focus:top-4">
        Skip to content
      </a>
      <div dangerouslySetInnerHTML={{ __html: INNER_HEADER_HTML }} />
      <main id="main" tabIndex={-1} className="pt-[84px] outline-none">
        {children}
      </main>
      <div className="closing" dangerouslySetInnerHTML={{ __html: CLOSING_HTML }} />
    </div>
  );
}
