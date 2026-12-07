import type { MetadataRoute } from "next";

/** Lets field agents install the field kit on their phone's home screen. */
export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Ala Trace field kit",
    short_name: "Ala Trace",
    description: "Register farmers, map farms and walk boundaries, with or without signal.",
    start_url: "/field",
    scope: "/",
    display: "standalone",
    background_color: "#F5F8F6",
    theme_color: "#14523A",
    icons: [
      { src: "/icons/icon-192.png", sizes: "192x192", type: "image/png" },
      { src: "/icons/icon-512.png", sizes: "512x512", type: "image/png" },
      { src: "/icons/maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
  };
}
