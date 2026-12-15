import { InnerSite } from "@/components/landing/SiteMarkup";

export const SITE_LINKS = [
  ["How it works", "/how-it-works"],
  ["For EU buyers", "/buyers"],
  ["Crops", "/crops"],
  ["About", "/about"],
] as const;

/** The free shipment check: a form on its own page that emails the team. */
export const CHECK_HREF = "/check";

/** Wisdom's header, the page body, and the closing call to action + footer. */
export function SiteShell({ children }: { children: React.ReactNode }) {
  return <InnerSite>{children}</InnerSite>;
}
