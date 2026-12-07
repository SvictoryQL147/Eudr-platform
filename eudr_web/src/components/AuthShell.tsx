import Link from "next/link";
import { Logo } from "@/components/brand/Logo";
import { PlotPhoto } from "@/components/site/PlotPhoto";

export default function AuthShell({ title, subtitle, children, footer }: { title: string; subtitle: React.ReactNode; children: React.ReactNode; footer?: React.ReactNode }) {
  return (
    <div className="grid min-h-screen bg-background lg:grid-cols-[1.1fr_1fr]">
      <aside className="hidden border-r border-border bg-background px-12 py-10 lg:flex lg:flex-col">
        <Link href="/" className="self-start">
          <Logo size={30} />
        </Link>
        <div className="my-auto max-w-[36rem] py-10 pr-6">
          <PlotPhoto src="/photos/cocoa-farmer-woman.jpg" alt="A cocoa farmer seated among her trees, with ripe pods hanging beside her" walked priority sizes="40vw" className="aspect-[4/3] w-full" />
          <p className="mt-10 font-display text-[1.65rem] font-medium leading-snug text-foreground">
            Each bag in a shipment leads back to a plot like this one: mapped, walked, screened and on record.
          </p>
          <p className="mt-3 max-w-md text-[15px] leading-relaxed text-muted-foreground">
            Ala Trace keeps the farm-to-port record EU buyers need for their due diligence statement.
          </p>
        </div>
        <p className="text-xs text-muted-foreground">For cocoa, rubber and palm oil exporters selling into the EU.</p>
      </aside>

      <main className="flex items-center justify-center bg-white px-4 py-10 sm:px-8">
        <div className="w-full max-w-[400px]">
          <Link href="/" className="mb-10 inline-block lg:hidden">
            <Logo size={30} />
          </Link>
          <h1 className="font-display text-[1.9rem] font-semibold leading-tight text-foreground">{title}</h1>
          <div className="mt-1.5 text-sm text-muted-foreground">{subtitle}</div>
          <div className="mt-8">{children}</div>
          {footer && <div className="mt-8 border-t pt-6 text-center text-sm text-muted-foreground">{footer}</div>}
        </div>
      </main>
    </div>
  );
}
