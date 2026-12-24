"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import CommandMenu from "@/components/CommandMenu";
import { PageLoading } from "@/components/kit";
import Sidebar, { BottomNav } from "@/components/Sidebar";
import { useAuth } from "@/lib/auth";

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const router = useRouter();
  const [search, setSearch] = useState(false);
  useEffect(() => {
    // Keep where they were going (an invitation link carries its token in the query).
    if (!loading && !user) router.replace(`/login?next=${encodeURIComponent(window.location.pathname + window.location.search)}`);
  }, [loading, user, router]);
  if (loading || !user)
    return (
      <div className="mx-auto max-w-7xl p-8">
        <PageLoading />
      </div>
    );
  return (
    <div className="min-h-screen">
      <a href="#main" className="sr-only z-[60] rounded-md bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground focus:not-sr-only focus:fixed focus:left-4 focus:top-4">Skip to content</a>
      <div className="no-print">
        <Sidebar onSearch={() => setSearch(true)} />
        <CommandMenu open={search} setOpen={setSearch} />
        <BottomNav />
      </div>
      <main id="main" tabIndex={-1} className="outline-none lg:pl-64">
        <div className="mx-auto max-w-7xl px-4 pb-28 pt-6 sm:px-6 lg:px-8 lg:py-8">{children}</div>
      </main>
    </div>
  );
}
