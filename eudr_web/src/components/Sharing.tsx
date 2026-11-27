"use client";

import { CheckCircle2, Copy, Link2, Send, XCircle } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";
import { Badge, Button, Card, CardHeader, ErrorBox, Field, Input, Modal, Select } from "@/components/kit";
import { api } from "@/lib/api";
import { Can } from "@/lib/auth";
import { dateTime } from "@/lib/format";
import type { Declaration, GeoReport, ShipmentShare } from "@/lib/types";
import { useApi } from "@/lib/useApi";

/** Whether the plot file would be accepted by the EU Information System. */
export function GeoCheck({ report }: { report: GeoReport | null }) {
  if (!report) return null;
  if (report.ok) {
    return (
      <div className="flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-900">
        <CheckCircle2 className="mt-0.5 h-4 w-4 flex-none" />
        <span>
          Passes the EU Information System&apos;s GeoJSON rules ({report.feature_count} plot{report.feature_count === 1 ? "" : "s"},{" "}
          {(report.size_bytes / 1024).toFixed(0)} KB of the 25 MB limit).
          {report.warnings.length > 0 && ` ${report.warnings.length} note${report.warnings.length === 1 ? "" : "s"}: ${report.warnings[0].message}`}
        </span>
      </div>
    );
  }
  return (
    <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-900">
      <p className="flex items-center gap-2 font-medium">
        <XCircle className="h-4 w-4" /> The EU Information System would reject this file
      </p>
      <ul className="mt-1 list-disc space-y-0.5 pl-6">
        {report.errors.slice(0, 6).map((e, i) => (
          <li key={i}>
            {e.farm_id ? (
              <Link href={`/farms/${e.farm_id}`} className="underline">
                {e.message}
              </Link>
            ) : (
              e.message
            )}
          </li>
        ))}
        {report.errors.length > 6 && <li>and {report.errors.length - 6} more</li>}
      </ul>
    </div>
  );
}

function shareState(s: ShipmentShare): { label: string; tone: "green" | "stone" | "red" } {
  if (s.revoked_at) return { label: "Revoked", tone: "red" };
  if (new Date(s.expires_at) < new Date()) return { label: "Expired", tone: "stone" };
  return { label: "Active", tone: "green" };
}

/**
 * Private links for the EU importer: they open the frozen evidence without
 * an account, download the GeoJSON for the DDS, and send back the DDS
 * reference number, which shows up here.
 */
export function SharePanel({ shipmentId, onChanged }: { shipmentId: string; onChanged: () => void }) {
  const declarations = useApi<Declaration[]>(`/api/v1/shipments/${shipmentId}/declarations`);
  const live = (declarations.data || []).find((d) => !d.withdrawn_at) || null;
  const declarationId = live?.id ?? null;
  const currentReference = live?.dds_reference ?? null;
  const list = useApi<ShipmentShare[]>(`/api/v1/shipments/${shipmentId}/shares`);
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [days, setDays] = useState("90");
  const [created, setCreated] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const shares = (list.data || []).filter((s) => s.declaration_id === declarationId);

  const create = async () => {
    setBusy(true);
    setError(null);
    try {
      const s = await api<ShipmentShare>(`/api/v1/shipments/${shipmentId}/shares`, {
        method: "POST",
        body: { recipient_name: name, recipient_email: email || null, expires_in_days: Number(days) },
      });
      setCreated(s.url);
      list.reload();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Couldn't make the link");
    } finally {
      setBusy(false);
    }
  };

  const copy = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      toast.success("Link copied");
    } catch {
      toast.error("Couldn't copy; select the link and copy it by hand");
    }
  };

  const useReference = async (s: ShipmentShare) => {
    try {
      await api(`/api/v1/shipments/${shipmentId}/declaration`, {
        method: "PATCH",
        body: { dds_reference: s.buyer_dds_reference, dds_verification_number: s.buyer_dds_verification_number ?? "" },
      });
      toast.success("Saved as the TRACES reference");
      declarations.reload();
      onChanged();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Couldn't save");
    }
  };

  const revoke = async (s: ShipmentShare) => {
    try {
      await api(`/api/v1/shipments/${shipmentId}/shares/${s.id}/revoke`, { method: "POST" });
      toast.success("Link revoked");
      list.reload();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Couldn't revoke");
    }
  };

  const close = () => {
    setOpen(false);
    setCreated(null);
    setName("");
    setEmail("");
    setError(null);
  };

  return (
    <Card>
      <CardHeader
        title="Share with your buyer"
        icon={<Link2 />}
        subtitle="A private link for the EU importer who files the DDS"
        action={
          declarationId ? (
            <Can perm="compliance.review">
              <Button size="sm" icon={<Send className="h-4 w-4" />} onClick={() => setOpen(true)}>
                New link
              </Button>
            </Can>
          ) : undefined
        }
      />
      <div className="space-y-3 px-5 py-4 text-sm">
        {!declarationId ? (
          <p className="text-muted-foreground">Declare the shipment first. Buyers only ever see the frozen, declared evidence.</p>
        ) : shares.length === 0 ? (
          <p className="text-muted-foreground">
            The buyer opens the evidence without an account, downloads the plot file for the EU system, and sends you back their DDS reference
            number. No national ID or phone numbers are shared.
          </p>
        ) : (
          <ul className="divide-y divide-border">
            {shares.map((s) => {
              const st = shareState(s);
              return (
                <li key={s.id} className="py-2.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="min-w-0">
                      <p className="font-medium text-foreground">
                        {s.recipient_name} <Badge tone={st.tone}>{st.label}</Badge>
                      </p>
                      <p className="text-xs text-muted-foreground">
                        Made {dateTime(s.created_at)} · {s.view_count} view{s.view_count === 1 ? "" : "s"}
                        {s.last_viewed_at ? `, last ${dateTime(s.last_viewed_at)}` : ""} · expires {dateTime(s.expires_at)}
                      </p>
                    </div>
                    {st.label === "Active" && (
                      <Can perm="compliance.review">
                        <Button size="sm" variant="ghost" onClick={() => revoke(s)}>
                          Revoke
                        </Button>
                      </Can>
                    )}
                  </div>
                  {s.buyer_dds_reference && (
                    <div className="mt-2 flex flex-wrap items-center justify-between gap-2 rounded-lg bg-emerald-50 px-3 py-2 text-xs text-emerald-900">
                      <span>
                        {s.buyer_company || "The buyer"} sent DDS reference <span className="font-mono font-semibold">{s.buyer_dds_reference}</span>
                        {s.buyer_dds_verification_number ? ` (verification ${s.buyer_dds_verification_number})` : ""} on{" "}
                        {dateTime(s.buyer_submitted_at!)}.
                      </span>
                      {currentReference !== s.buyer_dds_reference && (
                        <Can perm="compliance.review">
                          <Button size="sm" variant="secondary" onClick={() => useReference(s)}>
                            Use as TRACES reference
                          </Button>
                        </Can>
                      )}
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </div>

      <Modal open={open} onClose={close} title="Share with your buyer" description="Anyone with the link can see this shipment's declared evidence until it expires or you revoke it.">
        <ErrorBox message={error} />
        {created ? (
          <div className="space-y-3">
            <p className="text-sm text-muted-foreground">Copy the link now. For security it won&apos;t be shown again (make a new one if it&apos;s lost).</p>
            <div className="flex gap-2">
              <Input readOnly value={created} onFocus={(e) => e.currentTarget.select()} aria-label="Share link" />
              <Button icon={<Copy className="h-4 w-4" />} onClick={() => copy(created)}>
                Copy
              </Button>
            </div>
            <div className="flex justify-end">
              <Button variant="secondary" onClick={close}>
                Done
              </Button>
            </div>
          </div>
        ) : (
          <>
            <div className="space-y-3">
              <Field label="Buyer" required hint="Who the link is for, e.g. the importer's company name">
                <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="Importer BV" />
              </Field>
              <Field label="Their email" hint="Optional, for your records">
                <Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
              </Field>
              <Field label="Link works for">
                <Select value={days} onChange={(e) => setDays(e.target.value)}>
                  <option value="30">30 days</option>
                  <option value="90">90 days</option>
                  <option value="180">6 months</option>
                  <option value="365">1 year</option>
                </Select>
              </Field>
            </div>
            <div className="mt-4 flex justify-end gap-2">
              <Button variant="secondary" onClick={close}>
                Cancel
              </Button>
              <Button loading={busy} disabled={name.trim().length < 2} onClick={create}>
                Make link
              </Button>
            </div>
          </>
        )}
      </Modal>
    </Card>
  );
}
