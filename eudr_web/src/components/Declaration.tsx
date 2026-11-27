"use client";

import { FileCheck2, Lock, ShieldOff, Undo2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { Badge, Button, Card, CardHeader, ErrorBox, Field, Input, Modal, Textarea } from "@/components/kit";
import { api } from "@/lib/api";
import { Can, useAuth } from "@/lib/auth";
import { dateTime } from "@/lib/format";
import type { Declaration, Finding } from "@/lib/types";
import { useApi } from "@/lib/useApi";

/**
 * Declaring a shipment freezes its evidence pack and plot GeoJSON exactly as
 * they stand and locks it against edits, so what was declared for the EU due
 * diligence statement (DDS) can always be shown later. The TRACES reference
 * and verification numbers are added once the DDS is filed. An admin can
 * withdraw a declaration to amend the shipment; every version is kept.
 */
export function DeclarationPanel({
  shipmentId,
  blocked,
  checked,
  onChanged,
}: {
  shipmentId: string;
  blocked: boolean | null;
  checked: boolean;
  onChanged: () => void;
}) {
  const list = useApi<Declaration[]>(`/api/v1/shipments/${shipmentId}/declarations`);
  const { can } = useAuth();
  const live = (list.data || []).find((d) => !d.withdrawn_at) || null;
  const past = (list.data || []).filter((d) => d.withdrawn_at);
  const [confirming, setConfirming] = useState(false);
  const [withdrawing, setWithdrawing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [ref, setRef] = useState<string | null>(null);
  const [ver, setVer] = useState<string | null>(null);
  const [reason, setReason] = useState("");

  const reload = () => {
    list.reload();
    onChanged();
  };

  const declare = async () => {
    setBusy(true);
    setError(null);
    try {
      const d = await api<Declaration>(`/api/v1/shipments/${shipmentId}/declare`, { method: "POST" });
      toast.success(`Declared (version ${d.version})`, { description: "The evidence is frozen and the shipment is locked." });
      setConfirming(false);
      reload();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Couldn't declare");
      onChanged();
    } finally {
      setBusy(false);
    }
  };

  const saveNumbers = async () => {
    setBusy(true);
    setError(null);
    try {
      await api(`/api/v1/shipments/${shipmentId}/declaration`, {
        method: "PATCH",
        body: { dds_reference: ref ?? live?.dds_reference ?? "", dds_verification_number: ver ?? live?.dds_verification_number ?? "" },
      });
      toast.success("TRACES numbers saved");
      setRef(null);
      setVer(null);
      reload();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Couldn't save");
    } finally {
      setBusy(false);
    }
  };

  const withdraw = async () => {
    setBusy(true);
    setError(null);
    try {
      await api(`/api/v1/shipments/${shipmentId}/declaration/withdraw`, { method: "POST", body: { reason } });
      toast.success("Declaration withdrawn", { description: "The shipment is unlocked. The withdrawn version is kept." });
      setWithdrawing(false);
      setReason("");
      reload();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Couldn't withdraw");
    } finally {
      setBusy(false);
    }
  };

  const editable = can("compliance.review");
  const dirty = ref !== null || ver !== null;

  return (
    <Card>
      <CardHeader
        title="Declaration"
        icon={live ? <Lock /> : <FileCheck2 />}
        subtitle={live ? `Version ${live.version} · locked` : "For the EU due diligence statement (DDS)"}
        action={live ? <Badge tone="green">Declared</Badge> : <Badge tone="stone">Draft</Badge>}
      />
      <div className="space-y-4 px-5 py-4 text-sm">
        <ErrorBox message={error} />
        {live ? (
          <>
            <p className="text-muted-foreground">
              Declared {dateTime(live.declared_at)} by {live.declared_by_name || "—"} with a score of {live.readiness_score}. The evidence pack and
              GeoJSON are frozen as they were, and the shipment can&apos;t be edited.
            </p>
            <p className="rounded-lg bg-secondary/60 px-3 py-2 text-xs text-muted-foreground">
              In the EU Information System a filed DDS can only be withdrawn or amended within 72 hours of its reference number being issued. If
              something is wrong, withdraw here and tell the importer quickly.
            </p>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <Field label="TRACES reference number" hint="From the EU Information System once the DDS is filed">
                <Input
                  value={ref ?? live.dds_reference ?? ""}
                  onChange={(e) => setRef(e.target.value)}
                  disabled={!editable}
                  placeholder="e.g. 25NLXXXXXXXXXX"
                />
              </Field>
              <Field label="Verification number">
                <Input value={ver ?? live.dds_verification_number ?? ""} onChange={(e) => setVer(e.target.value)} disabled={!editable} />
              </Field>
            </div>
            <div className="flex flex-wrap gap-2">
              <Can perm="compliance.review">
                <Button size="sm" disabled={!dirty} loading={busy && dirty} onClick={saveNumbers}>
                  Save numbers
                </Button>
              </Can>
              <Can perm="compliance.withdraw">
                <Button size="sm" variant="secondary" icon={<Undo2 className="h-4 w-4" />} onClick={() => setWithdrawing(true)}>
                  Withdraw to amend
                </Button>
              </Can>
            </div>
          </>
        ) : (
          <>
            <p className="text-muted-foreground">
              When the shipment is ready, declare it. That freezes the evidence pack and plot GeoJSON exactly as they stand, and locks the shipment
              so the record matches what goes into the DDS. EUDR requires keeping it for 5 years.
            </p>
            <Can perm="compliance.review">
              <Button
                size="sm"
                icon={<Lock className="h-4 w-4" />}
                disabled={!checked || !!blocked}
                onClick={() => setConfirming(true)}
              >
                Declare shipment
              </Button>
              {(!checked || blocked) && (
                <p className="text-xs text-muted-foreground">{!checked ? "Check readiness first." : "Fix (or waive) the critical problems first."}</p>
              )}
              {checked && !blocked && (
                <p className="text-xs text-muted-foreground">
                  Needs a signed risk assessment concluding negligible risk, and a plot file that passes the EU GeoJSON check.
                </p>
              )}
            </Can>
          </>
        )}
        {past.length > 0 && (
          <div className="border-t border-border pt-3">
            <p className="mb-1.5 text-xs font-medium uppercase tracking-wide text-muted-foreground">Withdrawn versions</p>
            <ul className="space-y-1.5">
              {past.map((d) => (
                <li key={d.id} className="text-xs text-muted-foreground">
                  v{d.version}, declared {dateTime(d.declared_at)}
                  {d.dds_reference ? ` (${d.dds_reference})` : ""}; withdrawn {dateTime(d.withdrawn_at!)} by {d.withdrawn_by_name}:{" "}
                  <span className="text-foreground">{d.withdrawn_reason}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>

      <Modal
        open={confirming}
        onClose={() => setConfirming(false)}
        title="Declare this shipment?"
        description="A fresh readiness check runs first. The shipment needs no open critical problems, a risk assessment concluding negligible risk, and a plot file that passes the EU GeoJSON check. Then the evidence is frozen and the shipment is locked."
      >
        <ErrorBox message={error} />
        <div className="mt-2 flex justify-end gap-2">
          <Button variant="secondary" onClick={() => setConfirming(false)}>
            Cancel
          </Button>
          <Button loading={busy} icon={<Lock className="h-4 w-4" />} onClick={declare}>
            Declare and lock
          </Button>
        </div>
      </Modal>

      <Modal
        open={withdrawing}
        onClose={() => setWithdrawing(false)}
        title="Withdraw the declaration?"
        description="The shipment is unlocked so it can be amended. This version and its frozen evidence are kept; declaring again makes a new version. If the DDS was already filed, amend it in TRACES too."
      >
        <ErrorBox message={error} />
        <Field label="Reason" required hint="At least 10 characters. Recorded in the history.">
          <Textarea value={reason} onChange={(e) => setReason(e.target.value)} rows={3} />
        </Field>
        <div className="mt-4 flex justify-end gap-2">
          <Button variant="secondary" onClick={() => setWithdrawing(false)}>
            Cancel
          </Button>
          <Button loading={busy} disabled={reason.trim().length < 10} onClick={withdraw}>
            Withdraw
          </Button>
        </div>
      </Modal>
    </Card>
  );
}

/** Waive one finding, with a written reason (reviewers and admins). */
export function WaiveButton({ shipmentId, finding, onDone }: { shipmentId: string; finding: Finding; onDone: () => void }) {
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  if (finding.waivable === false) return null;
  const submit = async () => {
    setBusy(true);
    setError(null);
    try {
      await api(`/api/v1/shipments/${shipmentId}/waivers`, {
        method: "POST",
        body: { rule_id: finding.rule_id, entity_id: finding.entity_id, reason },
      });
      await api(`/api/v1/shipments/${shipmentId}/assess`, { method: "POST" });
      toast.success("Finding waived", { description: "Readiness re-checked." });
      setOpen(false);
      setReason("");
      onDone();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Couldn't waive");
    } finally {
      setBusy(false);
    }
  };
  return (
    <Can perm="compliance.review">
      <button
        className="flex-none self-center rounded-md px-2 py-1 text-xs text-muted-foreground hover:bg-secondary hover:text-foreground"
        title="Waive this finding with a reason"
        onClick={() => setOpen(true)}
      >
        <ShieldOff className="mr-1 inline h-3.5 w-3.5" />
        Waive
      </button>
      <Modal
        open={open}
        onClose={() => setOpen(false)}
        title="Waive this finding"
        description={`"${finding.title}" will stop counting against the score. It stays visible with your reason, and the waiver is recorded in the history and the evidence pack.`}
      >
        <ErrorBox message={error} />
        <Field label="Why doesn't this apply?" required hint="At least 20 characters. A buyer's auditor may read this.">
          <Textarea value={reason} onChange={(e) => setReason(e.target.value)} rows={4} />
        </Field>
        <div className="mt-4 flex justify-end gap-2">
          <Button variant="secondary" onClick={() => setOpen(false)}>
            Cancel
          </Button>
          <Button loading={busy} disabled={reason.trim().length < 20} onClick={submit}>
            Waive
          </Button>
        </div>
      </Modal>
    </Can>
  );
}

/** Undo a waiver (reviewers and admins). */
export function RevokeWaiverButton({ shipmentId, waiverId, onDone }: { shipmentId: string; waiverId: string; onDone: () => void }) {
  const [busy, setBusy] = useState(false);
  return (
    <Can perm="compliance.review">
      <button
        className="flex-none self-center rounded-md px-2 py-1 text-xs text-muted-foreground hover:bg-secondary hover:text-foreground disabled:opacity-50"
        disabled={busy}
        onClick={async () => {
          setBusy(true);
          try {
            await api(`/api/v1/shipments/${shipmentId}/waivers/${waiverId}/revoke`, { method: "POST" });
            await api(`/api/v1/shipments/${shipmentId}/assess`, { method: "POST" });
            toast.success("Waiver revoked", { description: "Readiness re-checked." });
            onDone();
          } catch (e) {
            toast.error(e instanceof Error ? e.message : "Couldn't revoke");
          } finally {
            setBusy(false);
          }
        }}
      >
        Undo waiver
      </button>
    </Can>
  );
}
