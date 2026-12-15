import type { Metadata, Viewport } from "next";
import { GeistSans } from "geist/font/sans";
import { GeistMono } from "geist/font/mono";
import "./globals.css";
import Providers from "./providers";
import { Analytics } from "@/components/Analytics";

const APP = process.env.NEXT_PUBLIC_APP_NAME || "Ala Trace";

const SITE = process.env.NEXT_PUBLIC_SITE_URL || "https://alatrace.app";
const TITLE = `${APP}: farm traceability for Nigerian agricultural exports, EUDR-ready for cocoa`;
const DESCRIPTION =
  "Ala Trace maps and GPS-walks every farm behind a shipment, screens plots for deforestation, and gives your buyer a locked evidence pack and EUDR-ready GeoJSON. Built in Nigeria, starting with cocoa, for every crop grown on a plot.";

export const metadata: Metadata = {
  metadataBase: new URL(SITE),
  title: { default: TITLE, template: `%s | ${APP}` },
  description: DESCRIPTION,
  applicationName: APP,
  keywords: [
    "EUDR",
    "EUDR compliance",
    "EU Deforestation Regulation",
    "cocoa traceability",
    "Nigeria cocoa export",
    "farm mapping",
    "geolocation",
    "due diligence statement",
    "TRACES",
    "deforestation-free",
    "rubber",
    "palm oil",
    "agricultural traceability",
    "farm traceability Nigeria",
    "agritech",
    "cashew traceability",
    "sesame export",
  ],
  openGraph: {
    title: TITLE,
    description: DESCRIPTION,
    url: SITE,
    siteName: APP,
    type: "website",
    locale: "en_NG",
  },
  twitter: { card: "summary_large_image", title: TITLE, description: DESCRIPTION },
  robots: { index: true, follow: true },
  // Google Search Console: paste the content of its HTML tag into NEXT_PUBLIC_GOOGLE_SITE_VERIFICATION
  verification: process.env.NEXT_PUBLIC_GOOGLE_SITE_VERIFICATION ? { google: process.env.NEXT_PUBLIC_GOOGLE_SITE_VERIFICATION } : undefined,
};

export const viewport: Viewport = { themeColor: "#014B17" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${GeistSans.variable} ${GeistMono.variable}`}>
      <body className="min-h-screen font-sans antialiased">
        <Providers>{children}</Providers>
        <Analytics />
      </body>
    </html>
  );
}
