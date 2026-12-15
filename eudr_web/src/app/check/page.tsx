import type { Metadata } from "next";
import { CheckSite } from "@/components/landing/SiteMarkup";

export const metadata: Metadata = {
  title: "Check one shipment free",
  description:
    "Send us the plots behind one shipment. We run them through the checks an EU buyer's system would, show you what would be rejected and hand you the evidence pack your buyer receives.",
  alternates: { canonical: "/check" },
};

export default function CheckPage() {
  return <CheckSite />;
}
