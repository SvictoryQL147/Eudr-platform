import Link from "next/link";
import { Logo } from "@/components/brand/Logo";

export default function NotFound() {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center bg-background px-6 text-center">
      <Logo size={32} />
      <h1 className="mt-10 font-display tracking-[-0.02em] text-4xl font-medium">This page isn&apos;t on the map</h1>
      <p className="mt-3 max-w-md text-muted-foreground">The link may be wrong, or the page has moved.</p>
      <div className="mt-8 flex gap-3">
        <Link href="/dashboard" className="inline-flex h-11 items-center rounded-md bg-primary px-5 text-sm font-semibold text-primary-foreground hover:bg-primary/90">
          Go to your workspace
        </Link>
        <Link href="/" className="inline-flex h-11 items-center rounded-md border border-input px-5 text-sm font-medium hover:bg-secondary">
          Home page
        </Link>
      </div>
    </main>
  );
}
