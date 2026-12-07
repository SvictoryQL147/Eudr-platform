/** @type {import('next').NextConfig} */

// Local development: proxy API calls to the FastAPI backend so the browser
// sees one origin (the session cookie is httpOnly and same-site). On
// Vercel, vercel.json routes these paths to the backend service instead.
const API_PROXY_URL = (process.env.API_PROXY_URL || "http://127.0.0.1:8000").replace(/\/$/, "");
const proxied = ["/api/:path*", "/health", "/health/ready", "/docs", "/openapi.json"];

const securityHeaders = [
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(self)" },
  { key: "Strict-Transport-Security", value: "max-age=63072000; includeSubDomains" },
  {
    key: "Content-Security-Policy",
    value: [
      "default-src 'self'",
      // 'unsafe-eval' only for the dev server's hot reload, never in production
      `script-src 'self' 'unsafe-inline' https://accounts.google.com/gsi/client https://www.googletagmanager.com${process.env.NODE_ENV === "development" ? " 'unsafe-eval'" : ""}`,
      "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://unpkg.com https://accounts.google.com/gsi/style",
      "font-src 'self' https://fonts.gstatic.com data:",
      // map tiles (CARTO dark, OpenStreetMap, Esri satellite) and signed document links (S3/R2)
      "img-src 'self' data: blob: https://*.basemaps.cartocdn.com https://*.tile.openstreetmap.org https://server.arcgisonline.com https://unpkg.com https://*.googleusercontent.com https://*.google-analytics.com https://*.googletagmanager.com https://googleads.g.doubleclick.net https://www.google.com https://www.google.com.ng",
      "connect-src 'self' https://*.ingest.sentry.io https://*.ingest.de.sentry.io https://accounts.google.com/gsi/ https://*.google-analytics.com https://*.analytics.google.com https://*.googletagmanager.com https://googleads.g.doubleclick.net https://www.google.com",
      // Google's sign-in button runs in its own frame
      "frame-src https://accounts.google.com/gsi/",
      "frame-ancestors 'none'",
      "base-uri 'self'",
      "form-action 'self'",
    ].join("; "),
  },
];

const nextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  async headers() {
    return [
      { source: "/:path*", headers: securityHeaders },
      // The signed-in app: never in search results
      ...["dashboard", "farmers", "farms", "collections", "batches", "shipments", "documents", "team", "activity", "account", "import", "field"].map((p) => ({
        source: `/${p}/:path*`,
        headers: [{ key: "X-Robots-Tag", value: "noindex, nofollow" }],
      })),
      // Private buyer links: keep the link out of Referer headers and search engines
      {
        source: "/share/:token*",
        headers: [
          { key: "Referrer-Policy", value: "no-referrer" },
          { key: "X-Robots-Tag", value: "noindex, nofollow" },
        ],
      },
    ];
  },
  async rewrites() {
    if (process.env.VERCEL) return [];
    return proxied.map((source) => ({ source, destination: `${API_PROXY_URL}${source}` }));
  },
};
export default nextConfig;
