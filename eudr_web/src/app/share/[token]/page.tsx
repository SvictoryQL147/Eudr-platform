"use client";

import { CheckCircle2, Download, FileJson, Handshake, Printer, Send } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";
import { Logo } from "@/components/brand/Logo";
import { EvidenceDocument } from "@/components/EvidenceDocument";
import { Badge, Button, Card, CardHeader, ErrorBox, Field, Input, PageLoading } from "@/components/kit";
import { GeoCheck } from "@/components/Sharing";
import { api, downloadFile, downloadJson } from "@/lib/api";
import { date, dateTime, kg } from "@/lib/format";
import type { SharedShipment } from "@/lib/types";
import { useApi } from "@/lib/useApi";

/**
 * What the EU importer sees from a private share link: the declared,
 * frozen evidence, the plot file for the EU Information System, and a form
 * to send back the DDS reference number. No account needed.
 */
export default function SharedShipmentPage({ params }: { params: { token: string } }) {
  const base = `/api/v1/public/shares/${encodeURIComponent(params.token)}`;
  const { data, error, loading, reload } = useApi<SharedShipment>(base);
  const [company, setCompany] = useState("");
  const [ref, setRef] = useState("");
  const [ver, setVer] = useState("");
  const [busy, setBusy] = useState(false);
  const [sendError, setSendError] = useState<string | null>(null);

  if (loading) return <PageLoading />;
  if (error || !data) {
    return (
      <main className="mx-auto max-w-lg px-4 py-20 text-center">
        <Logo />
        <h1 className="mt-8 text-xl font-semibold text-foreground">This link isn&apos;t available</h1>
        <p className="mt-2 text-sm text-muted-foreground">
          It may have expired, been revoked, or the shipment&apos;s declaration was withdrawn. Ask the exporter for a new link.
        </p>
      </main>
    );
  }

  const p = data.evidence_pack;
  const name = (p.shipment.reference || "shipment").replace(/[^\w-]/g, "_");
  const replied = data.buyer_reply.dds_reference;

  const send = async () => {
    setBusy(true);
    setSendError(null);
    try {
      await api(`${base}/reference`, { method: "POST", body: { company, dds_reference: ref, dds_verification_number: ver || null } });
      toast.success("Sent to the exporter");
      reload();
    } catch (e) {
      setSendError(e instanceof Error ? e.message : "Couldn't send");
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="min-h-screen bg-secondary/40 pb-16">
      <div className="no-print border-b border-border bg-card">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <Logo />
          <p className="text-xs text-muted-foreground">
            Shared with {data.recipient_name} by {data.exporter || "the exporter"} · link works until {date(data.expires_at)}
          </p>
        </div>
      </div>

      <div className="no-print mx-auto mt-6 grid max-w-5xl grid-cols-1 gap-6 px-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader
            title={`Shipment ${p.shipment.reference || ""}`}
            subtitle={`${p.dds_support.description}, ${kg(p.dds_support.net_mass_kg)}, HS ${p.dds_support.hs_code}`}
            action={<Badge tone="green">Declared v{data.declaration.version}</Badge>}
          />
          <div className="space-y-3 px-5 py-4 text-sm">
            <p className="text-muted-foreground">
              Declared {dateTime(data.declaration.declared_at)}
              {data.declaration.declared_by ? ` by ${data.declaration.declared_by}` : ""}, readiness score {data.declaration.readiness_score}/100. This is the
              evidence exactly as it stood at declaration; it can&apos;t be changed.
            </p>
            <GeoCheck report={data.eu_geojson_check} />
            <div className="flex flex-wrap gap-2">
              <Button
                icon={<Download className="h-4 w-4" />}
                onClick={() => downloadFile(`${base}/geolocation.geojson`, `${name}_eu_upload.geojson`)}
              >
                GeoJSON for the EU system
              </Button>
              <Button variant="secondary" icon={<FileJson className="h-4 w-4" />} onClick={() => downloadJson(p, `${name}_evidence_pack.json`)}>
                Evidence pack (JSON)
              </Button>
              <Button variant="secondary" icon={<Printer className="h-4 w-4" />} onClick={() => window.print()}>
                Print / Save as PDF
              </Button>
            </div>
          </div>
        </Card>

        <Card>
          <CardHeader title="Filed the DDS?" icon={<Send />} subtitle="Send the exporter your reference number" />
          <div className="space-y-3 px-5 py-4 text-sm">
            {replied && (
              <p className="flex items-start gap-2 rounded-lg bg-emerald-50 px-3 py-2 text-emerald-900">
                <CheckCircle2 className="mt-0.5 h-4 w-4 flex-none" />
                <span>
                  Sent: <span className="font-mono font-semibold">{replied}</span>
                  {data.buyer_reply.submitted_at ? ` on ${dateTime(data.buyer_reply.submitted_at)}` : ""}. Send again to correct it.
                </span>
              </p>
            )}
            <ErrorBox message={sendError} />
            <Field label="Your company" required>
              <Input value={company} onChange={(e) => setCompany(e.target.value)} />
            </Field>
            <Field label="DDS reference number" required hint="From the EU Information System">
              <Input value={ref} onChange={(e) => setRef(e.target.value)} placeholder="e.g. 26NLXXXXXXXXXX" />
            </Field>
            <Field label="Verification number">
              <Input value={ver} onChange={(e) => setVer(e.target.value)} />
            </Field>
            <Button loading={busy} disabled={company.trim().length < 2 || ref.trim().length < 4} onClick={send}>
              Send to the exporter
            </Button>
          </div>
        </Card>

        <Card className="lg:col-span-3">
          <div className="flex flex-wrap items-center justify-between gap-4 px-5 py-4">
            <div className="flex items-start gap-3">
              <Handshake className="mt-0.5 h-5 w-5 flex-none text-primary" />
              <div className="text-sm">
                <p className="font-medium text-foreground">Keep this supplier in your Ala Trace account</p>
                <p className="text-muted-foreground">
                  Free for buyers. This shipment and the next ones {data.exporter || "they"} share stay in one place, after this link expires.
                </p>
              </div>
            </div>
            <Link
              href={`/buying/keep?token=${encodeURIComponent(params.token)}`}
              className="inline-flex min-h-[44px] items-center rounded-full border border-border px-4 text-sm font-medium text-foreground hover:bg-muted"
            >
              Keep this supplier
            </Link>
          </div>
        </Card>
      </div>

      <div className="mx-auto mt-6 max-w-5xl px-4 print:mt-0 print:px-0">
        <EvidenceDocument pack={p} />
      </div>
    </main>
  );
}
