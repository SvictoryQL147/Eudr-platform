"use client";

import {
  CalendarClock,
  Map as MapIcon,
  Route,
  Ship,
  Trees,
  TriangleAlert,
} from "lucide-react";
import Link from "next/link";
import {
  Card,
  CardHeader,
  Empty,
  ErrorBox,
  PageLoading,
  SeverityBadge,
  StatusBadge,
  Table,
  Td,
  Tr,
} from "@/components/kit";
import { FirstRun, type JourneyStep } from "@/components/FirstRun";
import { TraceLine, type Station } from "@/components/TraceLine";
import FarmMap from "@/components/Map";
import MapLegend from "@/components/MapLegend";
import { ScreenButton } from "@/components/Screening";
import { Progress } from "@/components/ui/progress";
import { date, ha, kg, riskTone, tonnes } from "@/lib/format";
import type {
  DashboardSummary,
  Farm,
  ScreeningStatus,
  Shipment,
} from "@/lib/types";
import { useApi } from "@/lib/useApi";
import { useAuth } from "@/lib/auth";

function RiskBar({ d }: { d: DashboardSummary["deforestation"] }) {
  const total = d.low + d.more_info_needed + d.high + d.not_screened;
  const parts = [
    { k: "Low risk", v: d.low, c: "bg-emerald-500" },
    { k: "Needs evidence", v: d.more_info_needed, c: "bg-amber-500" },
    { k: "High risk", v: d.high, c: "bg-red-500" },
    { k: "Not screened", v: d.not_screened, c: "bg-stone-300" },
  ];
  if (!total)
    return (
      <p className="text-sm text-muted-foreground">No mapped plots yet.</p>
    );
  return (
    <div className="space-y-3">
      <div className="flex h-2 w-full overflow-hidden rounded-sm bg-secondary">
        {parts.map(
          (p) =>
            p.v > 0 && (
              <div
                key={p.k}
                className={p.c}
                style={{ width: `${(100 * p.v) / total}%` }}
                title={`${p.k}: ${p.v}`}
              />
            ),
        )}
      </div>
      <div className="grid grid-cols-2 gap-2 text-sm">
        {parts.map((p) => (
          <div
            key={p.k}
            className="flex items-center justify-between gap-2 rounded-md bg-secondary/60 px-2.5 py-1.5"
          >
            <span className="flex items-center gap-2 text-muted-foreground">
              <span className={`h-2 w-2 rounded-full ${p.c}`} /> {p.k}
            </span>
            <span className="font-semibold tabular-nums">{p.v}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

function greeting() {
  const h = new Date().getHours();
  return h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening";
}

export default function DashboardPage() {
  const { user } = useAuth();
  const summary = useApi<DashboardSummary>("/api/v1/dashboard/summary");
  const shipments = useApi<Shipment[]>("/api/v1/shipments");
  const farms = useApi<Farm[]>("/api/v1/farms?mapped=true");
  const screening = useApi<ScreeningStatus>("/api/v1/screening/status");

  if (summary.loading) return <PageLoading />;
  if (summary.error) return <ErrorBox message={summary.error} />;
  const s = summary.data!;
  const d = s.deforestation;

  const steps: JourneyStep[] = [
    {
      done: s.farmers > 0,
      label: "Register your farmers",
      why: "Each farmer who sells to you, with their ID and a record of their consent. Buyers need to know who grew what.",
      primary: { label: "Register a farmer", href: "/farmers?new=1" },
      secondary: { label: "Import a list", href: "/import" },
    },
    {
      done: s.farms > 0 && s.mapped_farms === s.farms,
      label: "Map every farm boundary",
      why: "Draw each plot on the map, or walk its edge with a phone. It works without signal and sends the walk when you're back online.",
      primary: { label: "Add a farm", href: "/farms?new=1" },
      secondary: { label: "Open the field kit", href: "/field" },
    },
    {
      done: s.mapped_farms > 0 && d.not_screened === 0,
      label: "Screen every plot for deforestation",
      why: "Each boundary is checked against satellite data for forest cleared after 31 December 2020. It takes about a minute.",
      primary: {
        label:
          `Screen ${d.not_screened || ""} plot${d.not_screened === 1 ? "" : "s"}`.replace(
            "  ",
            " ",
          ),
        screen: true,
      },
      perm: "compliance.run",
    },
    {
      done: s.collected_kg > 0,
      label: "Record harvests and collections",
      why: "Log what you bought from each farm and when. This is how every kilogram in a shipment leads back to a plot.",
      primary: { label: "Record a collection", href: "/collections" },
    },
    {
      done: s.shipments > 0,
      label: "Batch collections into a shipment",
      why: "Group collections into a batch, then put batches into the shipment your buyer is expecting.",
      primary: { label: "Create a batch", href: "/batches?new=1" },
      secondary: { label: "Create a shipment", href: "/shipments?new=1" },
    },
    {
      done: s.shipments_ready > 0,
      label: "Get a shipment to Ready",
      why: "Run the 22 checks, fix what they find, sign the risk assessment and declare. Your buyer then gets a private link to the evidence.",
      primary: { label: "Open shipments", href: "/shipments" },
      perm: "compliance.run",
    },
  ];
  const doneCount = steps.filter((x) => x.done).length;
  const route: Station[] = [
    {
      label: "Farmers",
      value: s.farmers,
      sub: `${s.farms} farm${s.farms === 1 ? "" : "s"} registered`,
      tone: s.farmers ? "ok" : "empty",
      href: "/farmers",
    },
    {
      label: "Plots mapped",
      value: s.farms ? `${s.mapped_farms}/${s.farms}` : 0,
      sub: ha(s.total_hectares),
      tone: !s.farms ? "empty" : s.mapped_farms === s.farms ? "ok" : "warn",
      href: "/farms",
    },
    {
      label: "Screened low risk",
      value: s.mapped_farms ? `${d.low}/${s.mapped_farms}` : 0,
      sub: !s.mapped_farms
        ? "Nothing to screen yet"
        : d.high
          ? `${d.high} high risk`
          : d.more_info_needed
            ? `${d.more_info_needed} need evidence`
            : d.not_screened
              ? `${d.not_screened} not screened`
              : "Forest checked",
      tone: !s.mapped_farms
        ? "empty"
        : d.high
          ? "bad"
          : d.low === s.mapped_farms
            ? "ok"
            : "warn",
      href: "/farms",
    },
    {
      label: "Collected",
      value: tonnes(s.collected_kg),
      sub: kg(s.collected_kg),
      tone: s.collected_kg > 0 ? "ok" : "empty",
      href: "/collections",
    },
    {
      label: "Shipments ready",
      value: s.shipments ? `${s.shipments_ready}/${s.shipments}` : 0,
      sub: s.shipments
        ? `${s.shipments_blocked} blocked, ${s.shipments_not_assessed} unchecked`
        : "None yet",
      tone: !s.shipments
        ? "empty"
        : s.shipments_blocked
          ? "bad"
          : s.shipments_ready === s.shipments
            ? "ok"
            : "warn",
      href: "/shipments",
    },
  ];
  const deadlinePct = Math.max(
    0,
    Math.min(100, 100 - (s.days_to_deadline / 365) * 100),
  );

  return (
    <>
      <header className="mb-7 flex flex-wrap items-end justify-between gap-6 border-b border-border pb-6">
        <div className="min-w-0">
          <p className="text-sm text-muted-foreground">
            {greeting()}, {user?.name.split(" ")[0]}
          </p>
          <h1 className="mt-1 font-display tracking-[-0.02em] text-[2rem] font-medium leading-tight">
            {s.organization_name}
          </h1>
          <p className="mt-2 text-sm text-muted-foreground">
            {doneCount === steps.length
              ? "Every step from farm to port is in place."
              : `${doneCount} of ${steps.length} steps to your first shipment done.`}
            {screening.data?.demo &&
              " Deforestation screening is in demo mode."}
          </p>
        </div>
        <div className="w-full max-w-xs">
          <p className="flex items-center gap-2 text-sm text-muted-foreground">
            <CalendarClock className="h-4 w-4" /> EUDR applies from{" "}
            {date(s.eudr_deadline)}
          </p>
          <p className="mt-1 font-display tracking-[-0.02em] text-2xl font-medium tabular-nums">
            {s.days_to_deadline > 0
              ? `${s.days_to_deadline} days to go`
              : "In force now"}
          </p>
          <Progress
            value={deadlinePct}
            className="mt-3 h-1 bg-secondary"
            indicatorClassName="bg-primary"
          />
        </div>
      </header>

      <FirstRun steps={steps} organization={s.organization_name} />

      {s.farmers > 0 && (
        <Card>
          <CardHeader
            title="From farm to port"
            subtitle="Where your supply chain record is complete, and where it isn't yet"
            icon={<Route />}
          />
          <div className="px-5 pb-5 pt-6 sm:px-6">
            <TraceLine stations={route} />
          </div>
        </Card>
      )}

      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader
            title="Shipments"
            subtitle="Latest readiness for each shipment"
            icon={<Ship />}
            action={
              <Link
                href="/shipments"
                className="text-sm font-medium text-primary hover:underline"
              >
                View all
              </Link>
            }
          />
          {shipments.data && shipments.data.length > 0 ? (
            <Table head={["Shipment", "Buyer", "Net mass", "Score", "Status"]}>
              {shipments.data.slice(0, 6).map((sh) => (
                <Tr key={sh.id}>
                  <Td>
                    <Link
                      href={`/shipments/${sh.id}`}
                      className="font-medium hover:text-primary"
                    >
                      {sh.reference || sh.id.slice(0, 8)}
                    </Link>
                    <div className="text-xs text-muted-foreground">
                      {sh.destination_country || "No destination"}
                    </div>
                  </Td>
                  <Td>{sh.buyer_name || "—"}</Td>
                  <Td className="tabular-nums">{kg(sh.net_mass_kg)}</Td>
                  <Td className="font-semibold tabular-nums">
                    {sh.latest_score ?? "—"}
                  </Td>
                  <Td>
                    <StatusBadge
                      score={sh.latest_score}
                      blocked={sh.is_blocked}
                    />
                  </Td>
                </Tr>
              ))}
            </Table>
          ) : (
            <Empty
              icon={<Ship />}
              title="No shipments yet"
              body="Create a shipment from your batches to get a readiness score."
            />
          )}
        </Card>

        <div>
          <Card className="h-full">
            <CardHeader
              title="Most common problems"
              subtitle="Across latest assessments"
              icon={<TriangleAlert />}
            />
            {s.top_issues.length ? (
              <ul className="divide-y">
                {s.top_issues.map((i) => (
                  <li
                    key={i.rule_id}
                    className="flex items-start justify-between gap-3 px-5 py-3"
                  >
                    <div className="min-w-0">
                      <p className="text-sm font-medium">{i.title}</p>
                      <p className="text-xs text-muted-foreground">
                        {i.shipments} shipment{i.shipments === 1 ? "" : "s"}
                      </p>
                    </div>
                    <SeverityBadge severity={i.severity} />
                  </li>
                ))}
              </ul>
            ) : (
              <p className="px-5 py-6 text-sm text-muted-foreground">
                No open problems on assessed shipments.
              </p>
            )}
          </Card>
        </div>
      </div>

      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader
            title="Plot map"
            subtitle={`${s.mapped_farms} plots · ${ha(s.total_hectares)}`}
            icon={<MapIcon />}
            action={<MapLegend />}
          />
          <div className="p-4">
            <FarmMap
              height={560}
              satellite
              shapes={(farms.data || []).map((f) => ({
                id: f.id,
                ring: f.polygon_ring!,
                tone: riskTone(f.deforestation_risk, f.polygon_is_valid),
                label: `${f.name || "Farm"} — ${f.farmer_name || "no farmer"}`,
                href: `/farms/${f.id}`,
                lines: [ha(f.area_hectares), `${kg(f.collected_kg)} collected`],
              }))}
            />
          </div>
        </Card>
        <div className="space-y-6">
          <Card>
            <CardHeader
              title="Deforestation screening"
              subtitle={`${s.mapped_farms} mapped plot${s.mapped_farms === 1 ? "" : "s"}`}
              icon={<Trees />}
            />
            <div className="space-y-4 p-5">
              <RiskBar d={d} />
              {d.high > 0 && (
                <p className="flex items-start gap-2 rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">
                  <TriangleAlert className="mt-0.5 h-4 w-4 flex-none" />{" "}
                  {d.high} plot{d.high === 1 ? "" : "s"} show clearing after
                  2020.
                </p>
              )}
              {d.not_screened > 0 && (
                <ScreenButton
                  label={`Screen ${d.not_screened} plot${d.not_screened === 1 ? "" : "s"}`}
                  size="sm"
                />
              )}
            </div>
          </Card>
        </div>
      </div>
    </>
  );
}
