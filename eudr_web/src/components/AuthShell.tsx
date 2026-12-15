import Image from "next/image";
import Link from "next/link";
import { Logo } from "@/components/brand/Logo";

/** Sign in, sign up and password pages: the same two-panel layout as the free check page. */
export default function AuthShell({ title, subtitle, children, footer }: { title: string; subtitle: React.ReactNode; children: React.ReactNode; footer?: React.ReactNode }) {
  return (
    <div className="grid min-h-screen gap-4 bg-background p-0 sm:p-4 lg:grid-cols-[1fr_1.1fr]">
      <aside className="relative hidden overflow-hidden rounded-[28px] bg-primary lg:flex lg:flex-col lg:justify-between lg:p-10">
        <Image
          src="/images/farmer-pods-canopy.jpg"
          alt="A cocoa farmer seated with freshly harvested pods under the canopy"
          fill
          unoptimized
          priority
          sizes="45vw"
          className="object-cover"
        />
        <div aria-hidden className="absolute inset-0 bg-[linear-gradient(180deg,rgba(1,40,13,.55)_0%,rgba(1,40,13,.05)_35%,rgba(1,40,13,.2)_55%,rgba(1,40,13,.92)_100%)]" />
        <Link href="/" className="relative self-start" aria-label="Ala Trace home">
          <Logo size={30} tone="light" />
        </Link>
        <div className="relative max-w-[30rem]">
          <p className="text-[2.1rem] font-medium leading-[1.08] tracking-[-0.03em] text-[#F6FBE9]">
            Proof of origin,
            <span className="block text-[#F6FBE9]/60">from the soil up.</span>
          </p>
          <p className="mt-4 text-[15px] leading-relaxed text-[#F6FBE9]/80">
            Each bag in a shipment leads back to a plot like this one: mapped, walked, screened and on record.
          </p>
        </div>
      </aside>

      <main className="flex items-center justify-center bg-white px-4 py-10 sm:rounded-[28px] sm:px-8">
        <div className="w-full max-w-[400px]">
          <Link href="/" className="mb-10 inline-block lg:hidden" aria-label="Ala Trace home">
            <Logo size={30} />
          </Link>
          <h1 className="text-[2rem] font-medium leading-tight tracking-[-0.03em] text-primary">{title}</h1>
          <div className="mt-1.5 text-sm text-muted-foreground">{subtitle}</div>
          <div className="mt-8">{children}</div>
          {footer && <div className="mt-8 border-t pt-6 text-center text-sm text-muted-foreground">{footer}</div>}
        </div>
      </main>
    </div>
  );
}
