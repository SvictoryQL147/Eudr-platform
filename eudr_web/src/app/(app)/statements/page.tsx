"use client";

import { FileCheck2, Plus } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { DdsStateBadge, DdsUsage, RecordStatement } from "@/components/DdsStatements";
import { Button, Card, Empty, ErrorBox, Loading, PageHeader, Table, Td, Tr } from "@/components/kit";
import { Can } from "@/lib/auth";
import { date } from "@/lib/format";
import type { DdsStatement } from "@/lib/types";
import { useApi } from "@/lib/useApi";

export default function StatementsPage() {
  const router = useRouter();
  const { data, error, loading } = useApi<DdsStatement[]>("/api/v1/dds-statements");
  const [recording, setRecording] = useState(false);

  return (
    <>
      <PageHeader
        title="Due diligence statements"
        subtitle="One statement filed in the EU Information System can cover several declared shipments, up to the quantity it declares and for up to 12 months."
        actions={
          <Can perm="compliance.review">
            <Button icon={<Plus className="h-4 w-4" />} onClick={() => setRecording(true)}>
              Record a statement
            </Button>
          </Can>
        }
      />
      <ErrorBox message={error} />
      <Card>
        {loading ? (
          <Loading />
        ) : !data || data.length === 0 ? (
          <Empty
            icon={<FileCheck2 />}
            title="No statements recorded yet"
            body="When your buyer files a due diligence statement for your cocoa, record its reference here and count your declared shipments against it."
          />
        ) : (
          <Table head={["Reference", "Filed by", "Commodity", "Used", "Covers until", "Shipments", "Status"]}>
            {data.map((s) => (
              <Tr key={s.id} className="cursor-pointer" onClick={() => router.push(`/statements/${s.id}`)}>
                <Td>
                  <Link href={`/statements/${s.id}`} className="font-mono text-sm font-medium hover:underline">
                    {s.reference_number}
                  </Link>
                </Td>
                <Td>{s.operator_name || "—"}</Td>
                <Td className="capitalize">{s.commodity}</Td>
                <Td>
                  <DdsUsage used={s.allocated_kg} total={s.declared_quantity_kg} />
                </Td>
                <Td>
                  {date(s.covers_until)}
                  {s.state !== "expired" && s.state !== "withdrawn" && <span className="block text-xs text-muted-foreground">{s.days_left} days left</span>}
                </Td>
                <Td>{s.shipment_count}</Td>
                <Td>
                  <DdsStateBadge state={s.state} />
                </Td>
              </Tr>
            ))}
          </Table>
        )}
      </Card>
      {recording && <RecordStatement onClose={() => setRecording(false)} onDone={(s) => router.push(`/statements/${s.id}`)} />}
    </>
  );
}
