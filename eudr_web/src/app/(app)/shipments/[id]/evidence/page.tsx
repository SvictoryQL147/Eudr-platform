"use client";

import { Printer } from "lucide-react";
import { EvidenceDocument } from "@/components/EvidenceDocument";
import { Button, ErrorBox, PageHeader, PageLoading } from "@/components/kit";
import type { EvidencePack } from "@/lib/types";
import { useApi } from "@/lib/useApi";

export default function EvidencePage({ params }: { params: { id: string } }) {
  const { data: p, error, loading } = useApi<EvidencePack>(`/api/v1/shipments/${params.id}/evidence-pack`);
  if (loading) return <PageLoading />;
  if (error) return <ErrorBox message={error} />;
  if (!p) return null;

  return (
    <>
      <div className="no-print">
        <PageHeader
          back={{ href: `/shipments/${params.id}`, label: "Shipment" }}
          title="Evidence pack"
          subtitle="Print or save as PDF and send to your buyer with the GeoJSON file."
          actions={
            <Button icon={<Printer className="h-4 w-4" />} onClick={() => window.print()}>
              Print / Save as PDF
            </Button>
          }
        />
      </div>

      <EvidenceDocument pack={p} />
    </>
  );
}
