"use client";

import { Building2, CheckCircle2, Eye } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";
import { PartnerLine } from "@/components/Connections";
import { ReasonDialog } from "@/components/DdsStatements";
import { Badge, Button, Card, CardHeader, ErrorBox, Field, Modal, Select } from "@/components/kit";
import { api } from "@/lib/api";
import { Can } from "@/lib/auth";
import { dateTime } from "@/lib/format";
import type { Relationship, ShipmentGrant } from "@/lib/types";
import { useApi } from "@/lib/useApi";

/** On a declared shipment: which connected buyers can open it in their own
 * Ala Trace account. */
export function BuyerAccessPanel({ shipmentId, onChanged }: { shipmentId: string; onChanged: () => void }) {
  const grants = useApi<ShipmentGrant[]>(`/api/v1/shipments/${shipmentId}/grants`);
  const links = useApi<Relationship[]>("/api/v1/relationships?state=active");
  const [adding, setAdding] = useState(false);
  const [revoking, setRevoking] = useState<ShipmentGrant | null>(null);

  const live = (grants.data ?? []).filter((g) => !g.revoked_at);
  const buyers = (links.data ?? []).filter((r) => r.my_side === "supplier" && r.partner);
  const available = buyers.filter((r) => !live.some((g) => g.buyer.id === r.partner!.id));

  const useReference = async (g: ShipmentGrant) => {
    try {
      await api(`/api/v1/shipments/${shipmentId}/declaration`, {
        method: "PATCH",
        body: { dds_reference: g.buyer_dds_reference, dds_verification_number: g.buyer_dds_verification_number ?? "" },
      });
      toast.success("Saved as the TRACES reference");
      onChanged();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Couldn't save");
    }
  };

  return (
    <Card>
      <CardHeader
        title="Connected buyers"
        icon={<Building2 />}
        subtitle="Buyers who can open this shipment in their own account"
        action={
          available.length > 0 ? (
            <Can perm="compliance.review">
              <Button size="sm" onClick={() => setAdding(true)}>
                Share with a buyer
              </Button>
            </Can>
          ) : undefined
        }
      />
      <div className="space-y-3 px-5 py-4 text-sm">
        <ErrorBox message={grants.error} />
        {live.length === 0 ? (
          <p className="text-muted-foreground">
            {buyers.length === 0 ? (
              <>
                No buyers connected yet.{" "}
                <Link href="/connections" className="font-medium text-primary hover:underline">
                  Connect with your buyer
                </Link>{" "}
                to share shipments with their account, or send a private link.
              </>
            ) : (
              "Not shared with any connected buyer. Producer names stay hidden unless you choose to show them."
            )}
          </p>
        ) : (
          <ul className="divide-y divide-border">
            {live.map((g) => (
              <li key={g.id} className="py-2.5">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="min-w-0">
                    <p className="font-medium text-foreground">{g.buyer.name}</p>
                    <PartnerLine partner={g.buyer} />
                    <p className="mt-1 text-xs text-muted-foreground">
                      {g.show_producer_names ? "Producer names shown" : "Producer names hidden"} ·{" "}
                      {g.include_documents ? "documents included" : "no documents"}
                      {g.from_link ? " · kept from your link" : ""}
                    </p>
                    <p className="mt-1 flex items-center gap-1 text-xs text-muted-foreground">
                      <Eye className="h-3.5 w-3.5" />
                      {g.view_count ? `Opened ${g.view_count}×, last ${dateTime(g.last_viewed_at)}` : "Not opened yet"}
                    </p>
                    {g.buyer_dds_reference && (
                      <p className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-foreground">
                        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-700" />
                        DDS reference <span className="font-mono font-semibold">{g.buyer_dds_reference}</span>
                        <Can perm="compliance.review">
                          <button className="font-medium text-primary hover:underline" onClick={() => useReference(g)}>
                            Use as TRACES reference
                          </button>
                        </Can>
                      </p>
                    )}
                  </div>
                  <Can perm="compliance.review">
                    <Button variant="ghost" size="sm" onClick={() => setRevoking(g)}>
                      Stop sharing
                    </Button>
                  </Can>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
      {adding && (
        <GrantDialog
          shipmentId={shipmentId}
          buyers={available}
          onClose={() => setAdding(false)}
          onDone={() => {
            setAdding(false);
            grants.reload();
          }}
        />
      )}
      {revoking && (
        <ReasonDialog
          title={`Stop sharing with ${revoking.buyer.name}?`}
          description="They lose access straight away. The record of what they could see stays in your history."
          action="Stop sharing"
          onClose={() => setRevoking(null)}
          onConfirm={async (reason) => {
            await api(`/api/v1/shipments/${shipmentId}/grants/${revoking.id}/revoke`, { body: { reason } });
            setRevoking(null);
            grants.reload();
            toast.success("Access withdrawn");
          }}
        />
      )}
    </Card>
  );
}

function GrantDialog({ shipmentId, buyers, onClose, onDone }: { shipmentId: string; buyers: Relationship[]; onClose: () => void; onDone: () => void }) {
  const [buyer, setBuyer] = useState(buyers[0]?.partner?.id ?? "");
  const [docs, setDocs] = useState(true);
  const [names, setNames] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  return (
    <Modal open onClose={onClose} title="Share with a connected buyer" description="They see the frozen evidence from the declaration, in their own account. You can stop sharing at any time.">
      <div className="space-y-4">
        <ErrorBox message={error} />
        <Field label="Buyer" required>
          <Select value={buyer} onChange={(e) => setBuyer(e.target.value)}>
            {buyers.map((r) => (
              <option key={r.partner!.id} value={r.partner!.id}>
                {r.partner!.name}
              </option>
            ))}
          </Select>
        </Field>
        <label className="flex min-h-[44px] items-start gap-3 text-sm">
          <input type="checkbox" className="mt-1 accent-[hsl(var(--primary))]" checked={docs} onChange={(e) => setDocs(e.target.checked)} />
          <span>
            <span className="block font-medium text-foreground">Include documents</span>
            <span className="block text-muted-foreground">Certificates and permits listed in the declaration</span>
          </span>
        </label>
        <label className="flex min-h-[44px] items-start gap-3 text-sm">
          <input type="checkbox" className="mt-1 accent-[hsl(var(--primary))]" checked={names} onChange={(e) => setNames(e.target.checked)} />
          <span>
            <span className="block font-medium text-foreground">Show producer names</span>
            <span className="block text-muted-foreground">
              Off: farmers appear as Producer 01, 02… and their documents stay hidden. ID and phone numbers are never shared.
            </span>
          </span>
        </label>
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button
            loading={busy}
            disabled={!buyer}
            onClick={async () => {
              setBusy(true);
              setError(null);
              try {
                await api(`/api/v1/shipments/${shipmentId}/grants`, { body: { buyer_organization_id: buyer, include_documents: docs, show_producer_names: names } });
                toast.success("Shared");
                onDone();
              } catch (e) {
                setError(e instanceof Error ? e.message : "Couldn't share");
              } finally {
                setBusy(false);
              }
            }}
          >
            Share shipment
          </Button>
        </div>
      </div>
    </Modal>
  );
}

export function SharedViewBadges({ names, docs }: { names: boolean; docs: boolean }) {
  return (
    <span className="flex flex-wrap gap-1.5">
      <Badge>{names ? "Producer names shown" : "Producer names hidden"}</Badge>
      {!docs && <Badge>No documents</Badge>}
    </span>
  );
}
