"use client";

import { Pencil, Plus, Route, ShieldCheck, Trees } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { CollectionForm, HarvestForm } from "@/components/FieldForms";
import FarmForm from "@/components/FarmForm";
import { Badge, Button, Card, CardHeader, ErrorBox, PageHeader, PageLoading, Table, Td, Tr } from "@/components/kit";
import { TraceLine, type Station } from "@/components/TraceLine";
import FarmMap from "@/components/Map";
import { IndicatorList, RiskBadge, ScreenButton, ScreenedLine } from "@/components/Screening";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { date, dateTime, ha, kg, riskTone } from "@/lib/format";
import type { CollectionEvent, Farm, Farmer, Harvest, ScreeningHistoryItem } from "@/lib/types";
import { useApi } from "@/lib/useApi";
import { Can } from "@/lib/auth";
import { History as HistoryIcon } from "lucide-react";
import { RecordHistory } from "@/components/Activity";
import { WalkProofCard } from "@/components/WalkProof";
import type { BoundaryWalk } from "@/lib/types";

const RISK_EXPLAIN = {
  low: "Satellite evidence shows no forest clearing on this plot after 2020 (or it was already farmland). Fine for EUDR.",
  more_info_needed:
    "There was tree cover at the end of 2020 and no map shows farmland then. Common for shade-grown cocoa — collect proof the farm existed before 2021.",
  high: "Tree cover at the end of 2020 and clearing after it. Cocoa from this plot can't go to the EU unless a field check proves otherwise.",
} as const;

export default function FarmDetail({ params }: { params: { id: string } }) {
  const farm = useApi<Farm>(`/api/v1/farms/${params.id}`);
  const farmers = useApi<Farmer[]>("/api/v1/farmers");
  const harvests = useApi<Harvest[]>(`/api/v1/harvests?farm_id=${params.id}`);
  const collections = useApi<CollectionEvent[]>(`/api/v1/collection-events?farm_id=${params.id}`);
  const history = useApi<ScreeningHistoryItem[]>(`/api/v1/screening/farms/${params.id}`);
  const walks = useApi<BoundaryWalk[]>(`/api/v1/farms/${params.id}/walks`);
  const latestWalkId = walks.data?.find((w) => w.current_boundary)?.id;
  const walkDetail = useApi<BoundaryWalk>(latestWalkId ? `/api/v1/walks/${latestWalkId}` : null);
  const [editing, setEditing] = useState(false);
  const [addHarvest, setAddHarvest] = useState(false);
  const [addCollection, setAddCollection] = useState(false);

  if (farm.loading) return <PageLoading />;
  if (farm.error) return <ErrorBox message={farm.error} />;
  const f = farm.data!;
  const overCollected = f.harvested_kg > 0 && f.collected_kg > f.harvested_kg * 1.1;
  const walk = walkDetail.data;
  const boundaryOk = f.has_geolocation && f.polygon_is_valid !== false;
  const plotRoute: Station[] = [
    {
      label: "Boundary",
      value: !f.has_geolocation ? "Missing" : f.polygon_is_valid === false ? "Invalid" : ha(f.area_hectares),
      sub: !f.has_geolocation ? "Needed for EUDR" : f.polygon_is_valid === false ? "Redraw the boundary" : f.centroid ? `${f.centroid[1].toFixed(5)} N, ${f.centroid[0].toFixed(5)} E` : "Mapped",
      tone: boundaryOk ? "ok" : "bad",
    },
    {
      label: "Walked",
      value: walk ? `${Math.round(walk.overlap_ratio * 100)}%` : "Not yet",
      sub: walk ? (walk.verdict === "verified" ? "GPS walk matches" : walk.verdict === "failed" ? "Walk doesn't match" : "Walk needs a look") : "Extra proof for buyers",
      tone: !walk ? "empty" : walk.verdict === "verified" ? "ok" : walk.verdict === "failed" ? "bad" : "warn",
    },
    {
      label: "Screened",
      value: !f.deforestation_risk ? "Not yet" : f.deforestation_risk === "low" ? "Low risk" : f.deforestation_risk === "high" ? "High risk" : "Evidence",
      sub: !f.deforestation_risk ? (boundaryOk ? "Takes about a minute" : "Map it first") : f.screening_outdated ? "Boundary changed: screen again" : f.deforestation_risk === "low" ? "No clearing since 2020" : f.deforestation_risk === "high" ? "Cleared after 2020" : "Show the farm predates 2021",
      tone: !f.deforestation_risk ? "empty" : f.screening_outdated ? "warn" : f.deforestation_risk === "low" ? "ok" : f.deforestation_risk === "high" ? "bad" : "warn",
    },
    { label: "Harvested", value: kg(f.harvested_kg), sub: "Reported by the farmer", tone: f.harvested_kg > 0 ? "ok" : "empty" },
    {
      label: "Collected",
      value: kg(f.collected_kg),
      sub: overCollected ? "More than 10% above harvest" : "Weighed at collection",
      tone: overCollected ? "bad" : f.collected_kg > 0 ? "ok" : "empty",
    },
  ];

  return (
    <>
      <PageHeader
        back={{ href: "/farms", label: "Farms" }}
        title={f.name || `Farm ${f.id.slice(0, 8)}`}
        badge={f.has_geolocation && <RiskBadge risk={f.deforestation_risk} outdated={f.screening_outdated} demo={f.screening_provider === "demo"} />}
        subtitle={
          f.farmer_id ? (
            <>
              Farmer:{" "}
              <Link href={`/farmers/${f.farmer_id}`} className="font-medium text-primary hover:underline">
                {f.farmer_name}
              </Link>
            </>
          ) : (
            "No farmer linked"
          )
        }
        actions={
          <Can perm="records.write"><Button variant="secondary" icon={<Pencil className="h-4 w-4" />} onClick={() => setEditing(true)}>
            {f.has_geolocation ? "Edit boundary" : "Map boundary"}
          </Button></Can>
        }
      />
      {/* this plot's record, boundary to bag: the same trace line as shipments */}
      <Card>
        <CardHeader title="This plot's record" subtitle="Mapped, walked, screened, then every kilogram that leaves it" icon={<Route />} />
        <div className="px-5 pb-5 pt-6 sm:px-6">
          <TraceLine stations={plotRoute} />
        </div>
      </Card>

      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <div className="p-4">
            {f.polygon_ring ? (
              <FarmMap
                height="min(420px, 62vw)"
                satellite
                shapes={[{ id: f.id, ring: f.polygon_ring, label: f.name || "Farm", tone: riskTone(f.deforestation_risk, f.polygon_is_valid) }]}
                tracks={
                  walkDetail.data?.track
                    ? [{ id: walkDetail.data.id, points: walkDetail.data.track.map((p) => [p[0], p[1]] as [number, number]), label: "Boundary walk", color: "#f0c75e" }]
                    : []
                }
              />
            ) : (
              <div className="rounded-xl border border-dashed border-red-400/60 bg-red-50 px-6 py-16 text-center">
                <p className="font-medium text-red-800">This farm has no boundary yet</p>
                <p className="mt-1 text-sm text-red-700">Shipments with cocoa from this farm are blocked until it&apos;s mapped.</p>
                <Button className="mt-4" onClick={() => setEditing(true)}>
                  Map boundary now
                </Button>
              </div>
            )}
          </div>
        </Card>

        <Card>
          <CardHeader title="Deforestation check" subtitle="Was this plot forest at the end of 2020, and cleared since?" icon={<Trees />} />
          <div className="space-y-4 p-5">
            {!f.has_geolocation ? (
              <p className="text-sm text-muted-foreground">Map the boundary first — screening needs the plot shape.</p>
            ) : f.deforestation_risk ? (
              <>
                <div className="flex items-center gap-2">
                  <RiskBadge risk={f.deforestation_risk} demo={f.screening_provider === "demo"} />
                </div>
                <p className="text-sm">{RISK_EXPLAIN[f.deforestation_risk]}</p>
                <IndicatorList indicators={f.screening_indicators} />
                <ScreenedLine at={f.screened_at} provider={f.screening_provider} />
              </>
            ) : (
              <div className="space-y-3">
                <RiskBadge risk={null} outdated={f.screening_outdated} />
                <p className="text-sm text-muted-foreground">
                  {f.screening_outdated
                    ? "The boundary was redrawn after the last check, so that result no longer counts."
                    : "Not checked yet. It takes a minute and uses free public satellite data."}
                </p>
              </div>
            )}
            {f.has_geolocation && (
              <ScreenButton farmIds={[f.id]} onlyUnscreened={false} label={f.deforestation_risk ? "Screen again" : "Screen this plot"} size="sm" variant={f.deforestation_risk ? "secondary" : "primary"} />
            )}
            {history.data && history.data.length > 1 && (
              <details className="text-sm">
                <summary className="cursor-pointer text-muted-foreground">Previous checks ({history.data.length - 1})</summary>
                <ul className="mt-2 space-y-1.5">
                  {history.data.slice(1).map((h) => (
                    <li key={h.id} className="flex items-center justify-between gap-2">
                      <span className="text-muted-foreground">
                        {date(h.screened_at)}
                        {!h.current_boundary && " · old boundary"}
                      </span>
                      <RiskBadge risk={h.risk} demo={h.provider === "demo"} />
                    </li>
                  ))}
                </ul>
              </details>
            )}
          </div>
        </Card>
      </div>

      <div className="mt-6">
        <WalkProofCard farmId={f.id} mapped={!!f.has_geolocation} walks={walks.data} onChanged={walks.reload} />
      </div>

      <Card className="mt-6">
        <Tabs defaultValue="collections">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b px-4 py-3">
            <TabsList>
              <TabsTrigger value="collections">Collections {collections.data?.length ?? ""}</TabsTrigger>
              <TabsTrigger value="harvests">Harvests {harvests.data?.length ?? ""}</TabsTrigger>
            </TabsList>
            <div className="flex gap-2">
              <Button size="sm" variant="secondary" icon={<Plus className="h-4 w-4" />} onClick={() => setAddHarvest(true)}>
                Harvest
              </Button>
              <Button size="sm" icon={<Plus className="h-4 w-4" />} onClick={() => setAddCollection(true)}>
                Collection
              </Button>
            </div>
          </div>
          <TabsContent value="collections" className="mt-0">
            {collections.data && collections.data.length ? (
              <Table head={["When", "Weight", "Agent", "GPS", "In batches"]}>
                {collections.data.map((c) => (
                  <Tr key={c.id}>
                    <Td>{dateTime(c.collected_at || c.created_at)}</Td>
                    <Td className="tabular-nums">{kg(c.weight_kg)}</Td>
                    <Td>{c.agent_name || <Badge tone="amber">No agent</Badge>}</Td>
                    <Td>{c.location_recorded ? <Badge tone="green">Yes</Badge> : <Badge tone="amber">No</Badge>}</Td>
                    <Td className="tabular-nums">{kg(c.batched_kg)}</Td>
                  </Tr>
                ))}
              </Table>
            ) : (
              <p className="px-5 py-6 text-sm text-muted-foreground">No collections recorded.</p>
            )}
          </TabsContent>
          <TabsContent value="harvests" className="mt-0">
            {harvests.data && harvests.data.length ? (
              <Table head={["Date", "Quantity"]}>
                {harvests.data.map((h) => (
                  <Tr key={h.id}>
                    <Td>{h.harvest_date ? date(h.harvest_date) : <Badge tone="amber">No date</Badge>}</Td>
                    <Td className="tabular-nums">{kg(h.quantity_kg)}</Td>
                  </Tr>
                ))}
              </Table>
            ) : (
              <p className="px-5 py-6 text-sm text-muted-foreground">No harvests recorded.</p>
            )}
          </TabsContent>
        </Tabs>
      </Card>
      <p className="mt-4 flex items-center gap-1.5 text-xs text-muted-foreground">
        <ShieldCheck className="h-3.5 w-3.5" /> Redrawing the boundary clears its deforestation result until it&apos;s screened again.
      </p>

      <Card className="mt-6">
        <CardHeader title="History" subtitle="Every change to this record, who made it and when" icon={<HistoryIcon className="h-4 w-4" />} />
        <div className="p-5">
          <RecordHistory entityId={f.id} />
        </div>
      </Card>
      {editing && <FarmForm open farm={f} farmers={farmers.data || []} onClose={() => setEditing(false)} onSaved={() => undefined} />}
      {addHarvest && <HarvestForm open farmId={f.id} onClose={() => setAddHarvest(false)} onSaved={() => undefined} />}
      {addCollection && <CollectionForm open farmId={f.id} onClose={() => setAddCollection(false)} onSaved={() => undefined} />}
    </>
  );
}
