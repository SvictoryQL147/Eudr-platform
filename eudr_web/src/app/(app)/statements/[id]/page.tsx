"use client";

import { Plus, Undo2 } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";
import { AddShipment, DdsStateBadge, DdsUsage, ReasonDialog } from "@/components/DdsStatements";
import { Button, Card, CardHeader, Empty, ErrorBox, PageHeader, PageLoading, Stat, Table, Td, Tr } from "@/components/kit";
import { api } from "@/lib/api";
import { Can } from "@/lib/auth";
import { date, dateTime, kg } from "@/lib/format";
import type { DdsAllocation, DdsStatementDetail, Shipment } from "@/lib/types";
import { useApi } from "@/lib/useApi";

const ROLE: Record<string, string> = { importer: "Importer", trader: "Trader", exporter: "Exporter", other: "Other" };

export default function StatementPage() {
  const { id } = useParams<{ id: string }>();
  const { data, error, loading, reload } = useApi<DdsStatementDetail>(`/api/v1/dds-statements/${id}`);
  const shipments = useApi<Shipment[]>("/api/v1/shipments");
  const [adding, setAdding] = useState(false);
  const [withdrawing, setWithdrawing] = useState(false);
  const [releasing, setReleasing] = useState<DdsAllocation | null>(null);

  if (loading) return <PageLoading />;
  if (!data) return <ErrorBox message={error || "Statement not found"} />;
  const s = data;
  const open = s.state !== "withdrawn" && s.state !== "expired";
  const live = s.allocations.filter((a) => !a.released_at);
  const released = s.allocations.filter((a) => a.released_at);
  const done = () => {
    reload();
    shipments.reload();
  };

  return (
    <>
      <PageHeader
        back={{ href: "/statements", label: "Due diligence statements" }}
        title={<span className="font-mono">{s.reference_number}</span>}
        badge={<DdsStateBadge state={s.state} />}
        subtitle={`${s.operator_name ? `Filed by ${s.operator_name} (${ROLE[s.operator_role]})` : ROLE[s.operator_role]} · submitted ${date(s.submitted_on)}`}
        actions={
          open && (
            <Can perm="compliance.review">
              <Button variant="secondary" onClick={() => setWithdrawing(true)}>
                Mark as withdrawn
              </Button>
              {s.state !== "exhausted" && (
                <Button icon={<Plus className="h-4 w-4" />} onClick={() => setAdding(true)}>
                  Count a shipment
                </Button>
              )}
            </Can>
          )
        }
      />

      {s.state === "withdrawn" && (
        <div className="mb-5 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-900">
          Withdrawn by {s.withdrawn_by_name || "someone"} on {dateTime(s.withdrawn_at)}: {s.withdrawn_reason}
        </div>
      )}
      {s.state === "exhausted" && (
        <div className="mb-5 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
          This statement&apos;s quantity is fully used. Further shipments need a new statement from your buyer.
        </div>
      )}

      <div className="mb-5 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Declared quantity" value={kg(s.declared_quantity_kg)} sub={<span className="capitalize">{s.commodity}</span>} />
        <Stat label="Counted so far" value={kg(s.allocated_kg)} sub={`${s.shipment_count} shipment${s.shipment_count === 1 ? "" : "s"}`} />
        <Stat label="Left" value={kg(s.remaining_kg)} tone={s.remaining_kg <= 0.1 * s.declared_quantity_kg ? "amber" : undefined} />
        <Stat
          label="Covers shipments until"
          value={date(s.covers_until)}
          sub={open ? `${s.days_left} days left` : "Period over"}
          tone={open && s.days_left <= 30 ? "amber" : undefined}
        />
      </div>

      <Card className="mb-5">
        <div className="px-5 pt-5">
          <DdsUsage used={s.allocated_kg} total={s.declared_quantity_kg} />
          {s.verification_number && (
            <p className="mt-3 text-sm text-muted-foreground">
              Verification number <span className="font-mono text-foreground">{s.verification_number}</span>
            </p>
          )}
          {s.notes && <p className="mt-2 text-sm text-muted-foreground">{s.notes}</p>}
        </div>
        <CardHeader title="Shipments counted against this statement" />
        {live.length === 0 ? (
          <Empty title="No shipments counted yet" body="Count your declared shipments here. Each one's frozen evidence pack is what backs this statement." />
        ) : (
          <Table head={["Shipment", "Declaration", "Quantity", "Added", ""]}>
            {live.map((a) => (
              <Tr key={a.id}>
                <Td>
                  <Link href={`/shipments/${a.shipment_id}`} className="font-medium hover:underline">
                    {a.shipment_reference || a.shipment_id.slice(0, 8)}
                  </Link>
                </Td>
                <Td>v{a.declaration_version ?? "—"}</Td>
                <Td>{kg(a.quantity_kg)}</Td>
                <Td>
                  {dateTime(a.created_at)}
                  {a.created_by_name && <span className="block text-xs text-muted-foreground">by {a.created_by_name}</span>}
                </Td>
                <Td className="text-right">
                  {open && (
                    <Can perm="compliance.review">
                      <Button size="sm" variant="ghost" icon={<Undo2 className="h-4 w-4" />} onClick={() => setReleasing(a)}>
                        Release
                      </Button>
                    </Can>
                  )}
                </Td>
              </Tr>
            ))}
          </Table>
        )}
      </Card>

      {released.length > 0 && (
        <Card>
          <CardHeader title="Released" subtitle="Shipments that were counted here and then taken off. Kept for the record." />
          <Table head={["Shipment", "Quantity", "Released", "Reason"]}>
            {released.map((a) => (
              <Tr key={a.id}>
                <Td>{a.shipment_reference || a.shipment_id.slice(0, 8)}</Td>
                <Td>{kg(a.quantity_kg)}</Td>
                <Td>
                  {dateTime(a.released_at)}
                  {a.released_by_name && <span className="block text-xs text-muted-foreground">by {a.released_by_name}</span>}
                </Td>
                <Td className="max-w-xs text-sm text-muted-foreground">{a.released_reason}</Td>
              </Tr>
            ))}
          </Table>
        </Card>
      )}

      <p className="mt-6 text-xs text-muted-foreground">
        Ala Trace records this statement and the shipments counted against it. It doesn&apos;t file anything with the EU, and recording a statement here isn&apos;t a
        compliance decision.
      </p>

      {adding && (
        <AddShipment
          statement={s}
          shipments={shipments.data || []}
          onClose={() => setAdding(false)}
          onDone={() => {
            setAdding(false);
            done();
          }}
        />
      )}
      {withdrawing && (
        <ReasonDialog
          title="Mark this statement as withdrawn"
          description="For when the filer withdrew or replaced it. Shipments counted so far stay on record; no more can be added."
          action="Mark as withdrawn"
          onClose={() => setWithdrawing(false)}
          onConfirm={async (reason) => {
            await api(`/api/v1/dds-statements/${s.id}/withdraw`, { body: { reason } });
            toast.success("Statement marked as withdrawn");
            setWithdrawing(false);
            done();
          }}
        />
      )}
      {releasing && (
        <ReasonDialog
          title="Release this shipment"
          description="Stops counting it against this statement, for example if it was entered against the wrong one. The record is kept."
          action="Release shipment"
          onClose={() => setReleasing(null)}
          onConfirm={async (reason) => {
            await api(`/api/v1/dds-statements/${s.id}/allocations/${releasing.id}/release`, { body: { reason } });
            toast.success("Shipment released");
            setReleasing(null);
            done();
          }}
        />
      )}
    </>
  );
}
