"use client";

import { PackageSearch } from "lucide-react";
import Link from "next/link";
import { commodityList, PartnerLine, VerifiedBadge } from "@/components/Connections";
import { SharedViewBadges } from "@/components/BuyerAccess";
import { Badge, Card, CardHeader, Empty, ErrorBox, LinkButton, Loading, PageHeader, Table, Td } from "@/components/kit";
import { date, kg } from "@/lib/format";
import type { BuyerShipment, BuyerSupplier } from "@/lib/types";
import { useApi } from "@/lib/useApi";

/** The buyer's side: suppliers they're connected to, and the declared
 * shipments those suppliers chose to share with them. */
export default function BuyingPage() {
  const suppliers = useApi<BuyerSupplier[]>("/api/v1/buyer/suppliers");
  const shipments = useApi<BuyerShipment[]>("/api/v1/buyer/shipments");

  return (
    <>
      <PageHeader
        title="Buying"
        subtitle="Suppliers you're connected to and the declared shipments they share with you. Everything here is read-only and frozen at declaration."
      />
      <ErrorBox message={suppliers.error || shipments.error} />

      <Card className="mb-6">
        <CardHeader title="Shared with you" subtitle="Open a shipment to see its evidence, download the plot file and send back your DDS reference" />
        {shipments.loading ? (
          <Loading />
        ) : (shipments.data ?? []).length === 0 ? (
          <Empty
            icon={<PackageSearch />}
            title="No shipments shared yet"
            body="When a supplier shares a declared shipment with your company, it appears here. Got a private link from a supplier? Open it and choose Keep this supplier."
          />
        ) : (
          <Table head={["Shipment", "Supplier", "Net mass", "Declared", "Your DDS reference", ""]}>
            {shipments.data!.map((s) => (
              <tr key={s.grant_id} className="border-b border-border last:border-0">
                <Td>
                  <Link href={`/buying/${s.grant_id}`} className="font-medium text-foreground hover:underline">
                    {s.reference || "Shipment"}
                  </Link>
                  <span className="block text-xs capitalize text-muted-foreground">{(s.commodity || "").replace("_", " ")}</span>
                </Td>
                <Td>{s.supplier.name}</Td>
                <Td>{s.net_mass_kg != null ? kg(s.net_mass_kg) : "—"}</Td>
                <Td>
                  {date(s.declared_at)} <span className="text-xs text-muted-foreground">v{s.declaration_version}</span>
                </Td>
                <Td>{s.my_dds_reference ? <span className="font-mono text-xs">{s.my_dds_reference}</span> : <Badge tone="amber">Not sent</Badge>}</Td>
                <Td className="text-right">
                  <SharedViewBadges names={s.show_producer_names} docs={s.include_documents} />
                </Td>
              </tr>
            ))}
          </Table>
        )}
      </Card>

      <Card>
        <CardHeader title="Your suppliers" action={<LinkButton href="/connections" size="sm">Manage connections</LinkButton>} />
        {suppliers.loading ? (
          <Loading rows={2} />
        ) : (suppliers.data ?? []).length === 0 ? (
          <p className="px-5 pb-5 text-sm text-muted-foreground">No suppliers connected yet.</p>
        ) : (
          <ul className="divide-y divide-border">
            {suppliers.data!.map((s) => (
              <li key={s.relationship_id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-3">
                <div>
                  <p className="font-medium text-foreground">{s.supplier.name}</p>
                  <PartnerLine partner={s.supplier} />
                  <p className="text-xs text-muted-foreground">
                    {commodityList(s.commodities)} · connected {date(s.connected_since)}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <VerifiedBadge status={s.supplier.verification_status} />
                  <Badge>{s.shipment_count === 1 ? "1 shipment" : `${s.shipment_count} shipments`}</Badge>
                </div>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </>
  );
}
