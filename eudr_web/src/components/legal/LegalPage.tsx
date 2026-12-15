import Link from "next/link";
import { Logo } from "@/components/brand/Logo";
import { COMPANY, LEGAL_UPDATED } from "@/lib/company";

export function Contact() {
  return COMPANY.email ? (
    <a href={`mailto:${COMPANY.email}`} className="underline">
      {COMPANY.email}
    </a>
  ) : (
    <>the contact details on alatrace.app</>
  );
}

export function LegalPage({ title, intro, children }: { title: string; intro: React.ReactNode; children: React.ReactNode }) {
  return (
    <div className="min-h-screen bg-background text-foreground">
      <header className="border-b border-border">
        <div className="mx-auto flex h-16 max-w-3xl items-center justify-between px-5">
          <Link href="/" aria-label="Ala Trace home">
            <Logo size={26} />
          </Link>
          <nav className="flex gap-5 text-sm text-muted-foreground">
            <Link href="/privacy" className="hover:text-foreground">
              Privacy
            </Link>
            <Link href="/terms" className="hover:text-foreground">
              Terms
            </Link>
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-3xl px-5 py-14">
        <h1 className="font-display tracking-[-0.02em] text-4xl font-medium">{title}</h1>
        <p className="mt-3 text-sm text-muted-foreground">Last updated {LEGAL_UPDATED}</p>
        <div className="mt-8 text-[17px] leading-relaxed text-muted-foreground">{intro}</div>
        <div className="legal mt-10 space-y-10 text-[16px] leading-[1.7] text-foreground/90 [&_h2]:font-display tracking-[-0.02em] [&_h2]:text-2xl [&_h2]:font-medium [&_h2]:text-foreground [&_li]:mt-2 [&_p]:mt-3 [&_ul]:mt-3 [&_ul]:list-disc [&_ul]:pl-5">
          {children}
        </div>
        <p className="mt-16 border-t border-border pt-6 text-sm text-muted-foreground">
          {COMPANY.name}
          {COMPANY.rc ? `, RC ${COMPANY.rc}` : ""}
          {COMPANY.address ? `, ${COMPANY.address}` : ""}. Questions: <Contact />.
        </p>
      </main>
    </div>
  );
}
