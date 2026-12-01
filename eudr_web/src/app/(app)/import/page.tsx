"use client";

import { CheckCircle2, Download, FileUp, Map as MapIcon, UsersRound } from "lucide-react";
import Link from "next/link";
import { useRef, useState } from "react";
import { toast } from "sonner";
import { Badge, Button, Card, CardHeader, ErrorBox, PageHeader } from "@/components/kit";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api, downloadFile } from "@/lib/api";
import { Can } from "@/lib/auth";
import { num } from "@/lib/format";
import { cn } from "@/lib/utils";

type Row = { row: number; status: "ok" | "skip" | "error"; messages: string[]; data: Record<string, unknown> };
type Result = {
  summary: { total: number; ok: number; skip: number; error: number; warnings: number };
  rows: Row[];
  imported: number;
  farmers_created?: number;
};
type Kind = "farmers" | "plots";

const plural = (n: number, kind: Kind) => (kind === "farmers" ? (n === 1 ? "farmer" : "farmers") : n === 1 ? "farm boundary" : "farm boundaries");

const COPY: Record<Kind, { title: string; accept: string; what: string; noun: string }> = {
  farmers: {
    title: "Farmers from a spreadsheet",
    accept: ".csv,text/csv",
    what: "A CSV with one farmer per row. Columns: farmer_code, full_name, phone, national_id, community, state, consent_method, consent_date. Only full_name is required.",
    noun: "farmer",
  },
  plots: {
    title: "Farm boundaries from a map file",
    accept: ".geojson,.json,.kml,application/geo+json,application/vnd.google-earth.kml+xml",
    what: "GeoJSON or KML with one polygon per farm, from QGIS, Google Earth or a previous mapping project. Name the farmer with farmer_code or farmer_name, and the plot with plot_code and plot_name.",
    noun: "farm boundary",
  },
};

function Uploader({ kind }: { kind: Kind }) {
  const input = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [done, setDone] = useState<Result | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<"all" | "error" | "warn">("all");
  const c = COPY[kind];

  const send = async (f: File, commit: boolean) => {
    setBusy(true);
    setError(null);
    const form = new FormData();
    form.append("file", f);
    try {
      const r = await api<Result>(`/api/v1/imports/${kind}?commit=${commit}`, { form });
      if (commit) {
        setDone(r);
        setResult(null);
        toast.success(`Imported ${num(r.imported)} ${plural(r.imported, kind)}`);
      } else {
        setResult(r);
        setFilter(r.summary.error ? "error" : "all");
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Couldn't read the file");
    } finally {
      setBusy(false);
    }
  };

  const rows = (result?.rows || []).filter((r) => (filter === "all" ? true : filter === "error" ? r.status === "error" : r.status === "ok" && r.messages.length));
  const label = (d: Record<string, unknown>) =>
    kind === "farmers"
      ? [d.full_name, d.external_ref].filter(Boolean).join(" · ")
      : [d.name || d.external_ref || "Unnamed plot", d.area_hectares != null ? `${Number(d.area_hectares).toFixed(2)} ha` : null, d.farmer_name || d.farmer_ref]
          .filter(Boolean)
          .join(" · ");

  return (
    <Card>
      <CardHeader
        title={c.title}
        subtitle={c.what}
        action={
          kind === "farmers" ? (
            <Button size="sm" variant="secondary" icon={<Download className="h-4 w-4" />} onClick={() => downloadFile("/api/v1/imports/farmers/template.csv", "ala-trace-farmers-template.csv")}>
              Template
            </Button>
          ) : undefined
        }
      />
      <div className="space-y-4 p-5">
        <ErrorBox message={error} />
        {done && (
          <div className="flex items-start gap-3 rounded-lg border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-900">
            <CheckCircle2 className="mt-0.5 h-5 w-5 flex-none" />
            <div>
              <p className="font-medium">
                Imported {num(done.imported)} {plural(done.imported, kind)}
                {done.farmers_created ? ` and created ${num(done.farmers_created)} farmer${done.farmers_created === 1 ? "" : "s"}` : ""}.
              </p>
              <p className="mt-1">
                {done.summary.error ? `${num(done.summary.error)} row(s) with errors were left out. Fix them in the file and upload it again: rows already imported are skipped. ` : ""}
                <Link href={kind === "farmers" ? "/farmers" : "/farms"} className="underline">
                  See {kind === "farmers" ? "farmers" : "farms"}
                </Link>
                {kind === "plots" ? ". Run deforestation screening on the new farms from the Farms page." : ""}
              </p>
            </div>
          </div>
        )}
        <div
          className={cn("flex flex-col items-center justify-center gap-3 rounded-lg border border-dashed border-input px-6 py-10 text-center", busy && "opacity-60")}
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault();
            const f = e.dataTransfer.files?.[0];
            if (f) {
              setFile(f);
              setDone(null);
              send(f, false);
            }
          }}
        >
          {kind === "farmers" ? <UsersRound className="h-6 w-6 text-muted-foreground" /> : <MapIcon className="h-6 w-6 text-muted-foreground" />}
          <p className="text-sm">{file ? file.name : "Drop the file here, or choose it"}</p>
          <input
            ref={input}
            type="file"
            accept={c.accept}
            className="sr-only"
            onChange={(e) => {
              const f = e.target.files?.[0];
              e.target.value = "";
              if (f) {
                setFile(f);
                setDone(null);
                send(f, false);
              }
            }}
          />
          <Button variant="secondary" icon={<FileUp className="h-4 w-4" />} loading={busy && !result} onClick={() => input.current?.click()}>
            Choose file
          </Button>
          <p className="text-xs text-muted-foreground">Up to 10 MB and 5,000 rows. Nothing is saved until you confirm.</p>
        </div>

        {result && (
          <>
            <div className="flex flex-wrap items-center gap-2 text-sm">
              <Badge tone="green">{num(result.summary.ok)} ready</Badge>
              {result.summary.warnings > 0 && <Badge tone="amber">{num(result.summary.warnings)} with notes</Badge>}
              {result.summary.skip > 0 && <Badge tone="stone">{num(result.summary.skip)} already imported</Badge>}
              {result.summary.error > 0 && <Badge tone="red">{num(result.summary.error)} with errors</Badge>}
              <div className="ml-auto flex gap-1">
                {(["all", "error", "warn"] as const).map((f) => (
                  <button
                    key={f}
                    onClick={() => setFilter(f)}
                    className={cn("rounded-md px-2.5 py-1 text-xs", filter === f ? "bg-secondary text-foreground" : "text-muted-foreground hover:text-foreground")}
                  >
                    {f === "all" ? "All rows" : f === "error" ? "Errors" : "Notes"}
                  </button>
                ))}
              </div>
            </div>
            <div className="max-h-[420px] overflow-auto rounded-lg border border-border">
              <table className="w-full text-sm">
                <thead className="sticky top-0 bg-card">
                  <tr className="border-b border-border text-left text-xs text-muted-foreground">
                    <th className="w-16 px-3 py-2 font-medium">{kind === "farmers" ? "Row" : "Plot"}</th>
                    <th className="px-3 py-2 font-medium">Record</th>
                    <th className="w-32 px-3 py-2 font-medium">Result</th>
                    <th className="px-3 py-2 font-medium">Notes</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.slice(0, 500).map((r) => (
                    <tr key={r.row} className="border-b border-border last:border-0 align-top">
                      <td className="px-3 py-2 tabular-nums text-muted-foreground">{r.row}</td>
                      <td className="px-3 py-2">{label(r.data) || <span className="text-muted-foreground">—</span>}</td>
                      <td className="px-3 py-2">
                        {r.status === "ok" ? <Badge tone="green">Will import</Badge> : r.status === "skip" ? <Badge tone="stone">Skip</Badge> : <Badge tone="red">Error</Badge>}
                      </td>
                      <td className="px-3 py-2 text-muted-foreground">{r.messages.join(". ")}</td>
                    </tr>
                  ))}
                  {rows.length === 0 && (
                    <tr>
                      <td colSpan={4} className="px-3 py-6 text-center text-muted-foreground">
                        Nothing to show
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
              {rows.length > 500 && <p className="px-3 py-2 text-xs text-muted-foreground">Showing the first 500 rows.</p>}
            </div>
            <div className="flex flex-wrap items-center justify-end gap-3">
              {result.summary.error > 0 && <p className="text-sm text-muted-foreground">Rows with errors are left out. You can fix them and upload again later.</p>}
              <Button variant="secondary" onClick={() => setResult(null)}>
                Cancel
              </Button>
              <Button disabled={!result.summary.ok} loading={busy} onClick={() => file && send(file, true)}>
                Import {num(result.summary.ok)} {plural(result.summary.ok, kind)}
              </Button>
            </div>
          </>
        )}
      </div>
    </Card>
  );
}

export default function ImportPage() {
  return (
    <>
      <PageHeader title="Import" subtitle="Bring in farmers and farm boundaries you already have, instead of entering them one by one" />
      <Can perm="records.write">
        <Tabs defaultValue="farmers" className="space-y-4">
          <TabsList>
            <TabsTrigger value="farmers">Farmers</TabsTrigger>
            <TabsTrigger value="plots">Farm boundaries</TabsTrigger>
          </TabsList>
          <TabsContent value="farmers">
            <Uploader kind="farmers" />
          </TabsContent>
          <TabsContent value="plots">
            <Uploader kind="plots" />
          </TabsContent>
        </Tabs>
        <p className="mt-6 max-w-3xl text-sm text-muted-foreground">
          Import farmers first, then boundaries that name them by farmer_code, so each plot links to the right person. Have a shapefile? Open it in QGIS and
          choose Export, Save Features As, GeoJSON. Have a KMZ from Google Earth? Save it as KML instead.
        </p>
      </Can>
    </>
  );
}
