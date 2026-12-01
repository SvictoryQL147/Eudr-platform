import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Field kit",
  appleWebApp: { capable: true, title: "Ala Trace", statusBarStyle: "black-translucent" },
  icons: { apple: "/icons/apple-touch-icon.png" },
};

export default function FieldLayout({ children }: { children: React.ReactNode }) {
  return children;
}
