import type { Metadata } from "next";
import { HomeSite } from "@/components/landing/SiteMarkup";

const APP = process.env.NEXT_PUBLIC_APP_NAME || "Ala Trace";
const CONTACT = process.env.NEXT_PUBLIC_CONTACT_EMAIL;
const SITE = process.env.NEXT_PUBLIC_SITE_URL || "https://alatrace.app";

export const metadata: Metadata = { alternates: { canonical: "/" } };

/** Tells Google who we are and which logo to show next to the site. */
const JSON_LD = {
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "Organization",
      "@id": `${SITE}/#organization`,
      name: APP,
      url: SITE,
      logo: { "@type": "ImageObject", url: `${SITE}/logo-512.png`, width: 512, height: 512 },
      ...(CONTACT ? { email: CONTACT } : {}),
      areaServed: "NG",
    },
    {
      "@type": "WebSite",
      "@id": `${SITE}/#website`,
      url: SITE,
      name: APP,
      publisher: { "@id": `${SITE}/#organization` },
    },
    {
      "@type": "SoftwareApplication",
      name: APP,
      applicationCategory: "BusinessApplication",
      operatingSystem: "Web, Android, iOS",
      url: SITE,
      description:
        "Farm-to-export traceability for African agricultural exports, starting with EUDR compliance for cocoa: farm mapping, GPS boundary walks, deforestation screening, risk assessments and buyer-ready evidence packs. Rubber and palm oil supported; coffee, cashew, sesame, ginger and shea planned.",
      publisher: { "@id": `${SITE}/#organization` },
    },
  ],
};

export default function Landing() {
  return (
    <>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(JSON_LD) }} />
      <HomeSite />
    </>
  );
}
