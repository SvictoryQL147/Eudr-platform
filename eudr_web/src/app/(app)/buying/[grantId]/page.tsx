"use client";

import { CheckCircle2, Download, FileJson, FileText, Printer, Send } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { PartnerLine, VerifiedBadge } from "@/components/Connections";
import { EvidenceDocument } from "@/components/EvidenceDocument";
import { Badge, Button, Card, CardHeader, ErrorBox, Field, Input, PageHeader, PageLoading } from "@/components/kit";
import { GeoCheck } from "@/components/Sharing";
import { api, downloadFile, downloadJson } from "@/lib/api";
import { Can } from "@/lib/auth";
import { dateTime, kg } from "@/lib/format";
import type { BuyerShipmentDetail } from "@/lib/types";
import { useApi } from "@/lib/useApi";

export default function BuyerShipmentPage({ params }: { params: { grantId: string } }) {
  const base = `/api/v1/buyer/shipments/${encodeURIComponent(params.grantId)}`;
  const { data, error, loading, reload } = useApi<BuyerShipmentDetail>(base);
  const [ref, setRef] = useState("");
  const [ver, setVer] = useState("");
  const [busy, setBusy] = useState(false);
  const [sendError, setSendError] = useState<string | null>(null);

  if (loading) return <PageLoading />;
  if (error || !data)
    return (
      <>
        <PageHeader title="Shipment" back={{ href: "/buying", label: "Buying" }} />
        <ErrorBox message={error || "This shipment isn't shared with your company."} />
      </>
    );

  const p = data.evidence_pack;
  const name = (p.shipment.reference || "shipment").replace(/[^A-Za-z0-9_-]/g, "");
  const docs = p.documents ?? [];

  return (
    <>
      <div className="no-print">
        <PageHeader
          title={`Shipment ${p.shipment.reference || ""}`}
          subtitle={`${p.dds_support.description}, ${kg(p.dds_support.net_mass_kg)}, HS ${p.dds_support.hs_code}`}
          back={{ href: "/buying", label: "Buying" }}
          actions={<Badge tone="green">Declared v{data.declaration.version}</Badge>}
        />
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <Card className="lg:col-span-2">
            <CardHeader title="Evidence from your supplier" subtitle={`Declared ${dateTime(data.declaration.declared_at)}${data.declaration.declared_by ? ` by ${data.declaration.declared_by}` : ""}`} />
            <div className="space-y-3 px-5 pb-5 text-sm">
              <div className="flex flex-wrap items-center gap-3">
                <span>
                  <span className="font-medium text-foreground">{data.supplier.name}</span>
                  <PartnerLine partner={data.supplier} />
                </span>
                <VerifiedBadge status={data.supplier.verification_status} />
              </div>
              <p className="text-muted-foreground">
                Frozen at declaration; it can&apos;t be changed. {p.shared_view?.producer_names === "shown" ? "" : "Your supplier hid producer names: farmers appear as Producer 01, 02… "}
                Ala Trace doesn&apos;t file anything with the EU and this isn&apos;t a compliance decision; your own due diligence still applies.
              </p>
              <GeoCheck report={data.eu_geojson_check} />
              <div className="flex flex-wrap gap-2">
                <Button icon={<Download className="h-4 w-4" />} onClick={() => downloadFile(`${base}/geolocation.geojson`, `${name}_eu_upload.geojson`)}>
                  GeoJSON for the EU system
                </Button>
                <Button variant="secondary" icon={<FileJson className="h-4 w-4" />} onClick={() => downloadJson(p, `${name}_evidence_pack.json`)}>
                  Evidence pack (JSON)
                </Button>
                <Button variant="secondary" icon={<Printer className="h-4 w-4" />} onClick={() => window.print()}>
                  Print / Save as PDF
                </Button>
              </div>
              {docs.length > 0 && (
                <div>
                  <p className="mb-1 font-medium text-foreground">Documents</p>
                  <ul className="divide-y divide-border rounded-lg border border-border">
                    {docs.map((d) => (
                      <li key={d.id} className="flex items-center justify-between gap-2 px-3 py-2">
                        <span className="flex min-w-0 items-center gap-2">
                          <FileText className="h-4 w-4 flex-none text-muted-foreground" />
                          <span className="truncate capitalize">{d.type.replace(/_/g, " ")}</span>
                          {d.filename && <span className="truncate text-xs text-muted-foreground">{d.filename}</span>}
                        </span>
                        {d.filename ? (
                          <button className="text-sm font-medium text-primary hover:underline" onClick={() => downloadFile(`${base}/documents/${d.id}`, d.filename || "document")}>
                            Download
                          </button>
                        ) : (
                          <span className="text-xs text-muted-foreground">Reference only</span>
                        )}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          </Card>

          <Card>
            <CardHeader title="Filed the DDS?" icon={<Send />} subtitle="Send your supplier the reference number" />
            <div className="space-y-3 px-5 pb-5 text-sm">
              {data.my_reply.dds_reference && (
                <p className="flex items-start gap-2 rounded-lg bg-emerald-50 px-3 py-2 text-emerald-900">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 flex-none" />
                  <span>
                    Sent: <span className="font-mono font-semibold">{data.my_reply.dds_reference}</span>
                    {data.my_reply.submitted_at ? ` on ${dateTime(data.my_reply.submitted_at)}` : ""}. Send again to correct it.
                  </span>
                </p>
              )}
              <Can
                perm="compliance.review"
                fallback={<p className="text-muted-foreground">A compliance reviewer or admin at your company can send the reference.</p>}
              >
                <ErrorBox message={sendError} />
                <Field label="DDS reference number" required hint="From the EU Information System">
                  <Input value={ref} onChange={(e) => setRef(e.target.value)} placeholder="e.g. 26NLXXXXXXXXXX" />
                </Field>
                <Field label="Verification number">
                  <Input value={ver} onChange={(e) => setVer(e.target.value)} />
                </Field>
                <Button
                  loading={busy}
                  disabled={ref.trim().length < 4}
                  onClick={async () => {
                    setBusy(true);
                    setSendError(null);
                    try {
                      await api(`${base}/reference`, { body: { dds_reference: ref.trim(), dds_verification_number: ver.trim() || null } });
                      toast.success("Sent to your supplier");
                      setRef("");
                      setVer("");
                      reload();
                    } catch (e) {
                      setSendError(e instanceof Error ? e.message : "Couldn't send");
                    } finally {
                      setBusy(false);
                    }
                  }}
                >
                  Send to supplier
                </Button>
              </Can>
            </div>
          </Card>
        </div>
      </div>
      <div className="mt-6 print:mt-0">
        <EvidenceDocument pack={p} />
      </div>
    </>
  );
}
