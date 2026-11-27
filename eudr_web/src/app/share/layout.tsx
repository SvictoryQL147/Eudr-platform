import type { Metadata } from "next";

// Private buyer links: never indexed, never leak the link in a Referer.
export const metadata: Metadata = {
  title: "Shared shipment evidence",
  robots: { index: false, follow: false, nocache: true },
  referrer: "no-referrer",
};

export default function ShareLayout({ children }: { children: React.ReactNode }) {
  return children;
}
