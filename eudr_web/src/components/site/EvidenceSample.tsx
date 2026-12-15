import { Stamp } from "@/components/brand/Logo";

/** Sample rows from an evidence pack: what a buyer actually receives. */
const PLOTS = [
  { producer: "Adebayo Ogunleye", place: "Idanre, Ondo", ha: "1.52", kg: "580" },
  { producer: "Funmilayo Akinola", place: "Idanre, Ondo", ha: "1.02", kg: "640" },
  { producer: "Emeka Okafor", place: "Ile-Oluji, Ondo", ha: "1.26", kg: "700" },
];

/** A printed page from a sample evidence pack: what a buyer actually receives. */
export function EvidenceSample() {
  return (
    <figure className="relative rounded-[24px] border border-border bg-white p-7 text-foreground shadow-[0_30px_70px_-34px_rgba(1,75,23,0.35)] sm:p-9">
      <Stamp className="absolute -right-2 -top-8 h-24 w-24 rotate-[-10deg] sm:-right-6 sm:h-28 sm:w-28" />
      <p className="text-xs text-muted-foreground">Evidence pack, version 1</p>
      <p className="mt-1 text-2xl font-medium tracking-[-0.02em] text-primary">Shipment ALA-2026-0001</p>
      <p className="mt-1 text-sm text-muted-foreground">1,920 kg cocoa beans, HS 1801, Nigeria to Rotterdam</p>
      <div className="mt-6 overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-foreground text-left">
              <th className="py-2 pr-3 font-semibold">Producer</th>
              <th className="hidden px-3 py-2 font-semibold sm:table-cell">Place</th>
              <th className="px-3 py-2 text-right font-semibold">Area (ha)</th>
              <th className="py-2 pl-3 text-right font-semibold">Kg</th>
            </tr>
          </thead>
          <tbody>
            {PLOTS.map((p) => (
              <tr key={p.producer} className="border-b border-border">
                <td className="py-2.5 pr-3">{p.producer}</td>
                <td className="hidden px-3 py-2.5 text-muted-foreground sm:table-cell">{p.place}</td>
                <td className="px-3 py-2.5 text-right tabular-nums">{p.ha}</td>
                <td className="py-2.5 pl-3 text-right tabular-nums">{p.kg}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="mt-6 grid grid-cols-1 gap-3 text-sm sm:grid-cols-3">
        {[
          ["Satellite screening", "Low risk, all plots"],
          ["GPS walks", "3 of 3 verified"],
          ["EU plot file", "Passes, 0 errors"],
        ].map(([t, v]) => (
          <div key={t} className="rounded-xl bg-background px-3 py-2.5">
            <p className="text-muted-foreground">{t}</p>
            <p className="font-semibold text-primary">{v}</p>
          </div>
        ))}
      </div>
      <figcaption className="mt-6 border-t border-border pt-4 text-xs text-muted-foreground">
        Risk assessment signed 25 Nov 2026, conclusion negligible. Sample data.
      </figcaption>
    </figure>
  );
}
