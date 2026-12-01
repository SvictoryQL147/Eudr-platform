"use client";

import { CheckCircle2, CircleAlert, Footprints, Upload, XCircle } from "lucide-react";
import Link from "next/link";
import { useRef, useState } from "react";
import { toast } from "sonner";
import { Badge, Card, CardHeader, ErrorBox } from "@/components/kit";
import { api } from "@/lib/api";
import { Can } from "@/lib/auth";
import { dateTime } from "@/lib/format";
import type { BoundaryWalk, WalkVerdict } from "@/lib/types";

const VERDICT: Record<WalkVerdict, { label: string; tone: "green" | "amber" | "red" | "stone" }> = {
  verified: { label: "Walk verified", tone: "green" },
  partial: { label: "Partly matches", tone: "amber" },
  needs_review: { label: "Needs review", tone: "amber" },
  failed: { label: "Walk failed", tone: "red" },
};

export function WalkVerdictBadge({ verdict }: { verdict: WalkVerdict | null | undefined }) {
  if (!verdict) return <Badge tone="stone">Not walked</Badge>;
  const v = VERDICT[verdict];
  return <Badge tone={v.tone}>{v.label}</Badge>;
}

const pct = (x: number) => `${Math.round(x * 100)}%`;
const mins = (s: number | null) => (s == null ? "—" : s < 120 ? `${Math.round(s)} s` : `${(s / 60).toFixed(0)} min`);

/**
 * WalkProof: a field agent walks the plot's boundary with a phone recording
 * GPS; the walk is checked against the drawn boundary and for signs it was
 * not really walked. Shown here and in the evidence pack; it never changes
 * the readiness score.
 */
export function WalkProofCard({
  farmId,
  mapped,
  walks,
  onChanged,
}: {
  farmId: string;
  mapped: boolean;
  walks: BoundaryWalk[] | null;
  onChanged: () => void;
}) {
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const latest = walks?.find((w) => w.current_boundary) || null;
  const older = (walks || []).filter((w) => w.id !== latest?.id);

  const upload = async (file: File) => {
    setBusy(true);
    setError(null);
    try {
      const form = new FormData();
      form.append("file", file);
      const w = await api<BoundaryWalk>(`/api/v1/farms/${farmId}/walks/upload`, { method: "POST", form });
      toast.success(VERDICT[w.verdict].label, { description: w.summary });
      onChanged();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Couldn't read that walk");
    } finally {
      setBusy(false);
      if (input.current) input.current.value = "";
    }
  };

  return (
    <Card>
      <CardHeader
        title="Boundary walk"
        icon={<Footprints />}
        subtitle="WalkProof: was the boundary physically walked?"
        action={<WalkVerdictBadge verdict={latest?.verdict} />}
      />
      <div className="space-y-4 p-5 text-sm">
        <ErrorBox message={error} />
        {!mapped ? (
          <p className="text-muted-foreground">Map the boundary first; a walk is checked against it.</p>
        ) : latest ? (
          <>
            <p>{latest.summary}</p>
            <dl className="grid grid-cols-2 gap-x-4 gap-y-2">
              <Metric label="Matches the plot" value={pct(latest.overlap_ratio)} />
              <Metric label="Edge walked" value={pct(latest.perimeter_coverage)} />
              <Metric label="Start to end gap" value={`${Math.round(latest.closure_gap_m)} m`} />
              <Metric label="Distance" value={`${Math.round(latest.walked_distance_m)} m in ${mins(latest.duration_s)}`} />
            </dl>
            <ul className="space-y-1.5">
              {latest.checks.map((c) => (
                <li key={c.id} className="flex gap-2">
                  {c.status === "pass" ? (
                    <CheckCircle2 className="mt-0.5 h-4 w-4 flex-none text-emerald-600" aria-label="Passed" />
                  ) : c.status === "warn" ? (
                    <CircleAlert className="mt-0.5 h-4 w-4 flex-none text-amber-600" aria-label="Warning" />
                  ) : (
                    <XCircle className="mt-0.5 h-4 w-4 flex-none text-red-600" aria-label="Failed" />
                  )}
                  <span>
                    <span className="font-medium">{c.label}.</span> <span className="text-muted-foreground">{c.detail}</span>
                  </span>
                </li>
              ))}
            </ul>
            <p className="text-xs text-muted-foreground">
              Walked {dateTime(latest.started_at || latest.created_at)}
              {latest.recorded_by_name ? `, uploaded by ${latest.recorded_by_name}` : ""} · {latest.point_count} GPS points from{" "}
              {latest.source === "app" ? "the field app" : `a ${latest.source.toUpperCase()} file`}. The dotted line on the map is the walk.
            </p>
          </>
        ) : (
          <p className="text-muted-foreground">
            {walks && walks.length
              ? "The boundary was redrawn after the last walk, so it needs walking again."
              : "Not walked yet. Open this farm on a phone at the farm, tap Walk it now and walk all the way round the edge. It works without signal and sends the walk when the phone is back online."}
          </p>
        )}
        {mapped && (
          <Can perm="records.write">
            <input
              ref={input}
              type="file"
              accept=".gpx,.geojson,.json,application/gpx+xml,application/geo+json,application/json"
              className="hidden"
              aria-label="Walk file"
              onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])}
            />
            <div className="flex flex-wrap items-center gap-3">
              <Link
                href={`/field?walk=${farmId}`}
                className={
                  latest
                    ? "inline-flex h-9 items-center gap-2 rounded-md border border-input px-3 text-sm font-medium hover:bg-accent"
                    : "inline-flex h-9 items-center gap-2 rounded-md bg-primary px-3 text-sm font-medium text-primary-foreground hover:bg-primary/90"
                }
              >
                <Footprints className="h-4 w-4" />
                {latest ? "Walk it again" : "Walk it now"}
              </Link>
              <button
                type="button"
                disabled={busy}
                onClick={() => input.current?.click()}
                className="inline-flex items-center gap-1.5 text-sm text-muted-foreground underline-offset-4 hover:text-foreground hover:underline disabled:opacity-50"
              >
                <Upload className="h-3.5 w-3.5" />
                {busy ? "Reading the file…" : "Or upload a GPS file"}
              </button>
            </div>
          </Can>
        )}
        <p className="text-xs text-muted-foreground">Extra proof for buyers. It doesn&apos;t change the readiness score.</p>
        {older.length > 0 && (
          <details>
            <summary className="cursor-pointer text-muted-foreground">Earlier walks ({older.length})</summary>
            <ul className="mt-2 space-y-1.5">
              {older.map((w) => (
                <li key={w.id} className="flex items-center justify-between gap-2">
                  <span className="text-muted-foreground">
                    {dateTime(w.started_at || w.created_at)}
                    {!w.current_boundary && " · old boundary"}
                  </span>
                  <WalkVerdictBadge verdict={w.verdict} />
                </li>
              ))}
            </ul>
          </details>
        )}
      </div>
    </Card>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="font-medium tabular-nums">{value}</dd>
    </div>
  );
}
