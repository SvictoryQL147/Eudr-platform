import type { MetadataRoute } from "next";

const SITE = process.env.NEXT_PUBLIC_SITE_URL || "https://alatrace.app";

/** Public pages are open to search engines; the signed-in app, buyer links and the API are not. */
export default function robots(): MetadataRoute.Robots {
  return {
    rules: [
      {
        userAgent: "*",
        allow: ["/", "/privacy", "/terms", "/register", "/login"],
        disallow: [
          "/api/",
          "/share/",
          "/dashboard",
          "/farmers",
          "/farms",
          "/collections",
          "/batches",
          "/shipments",
          "/statements",
          "/connections",
          "/buying",
          "/invitations",
          "/documents",
          "/team",
          "/activity",
          "/account",
          "/import",
          "/field",
          "/accept-invite",
          "/reset-password",
        ],
      },
    ],
    sitemap: `${SITE}/sitemap.xml`,
    host: SITE,
  };
}
