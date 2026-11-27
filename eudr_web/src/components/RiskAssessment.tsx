"use client";

import { Plus, ShieldCheck, ShieldAlert, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Badge, Button, Card, CardHeader, ErrorBox, Field, Input, Modal, Select, Textarea } from "@/components/kit";
import { api } from "@/lib/api";
import { Can } from "@/lib/auth";
import { dateTime } from "@/lib/format";
import type { CountryRisk, RiskAssessment, RiskConclusion, RiskDraft, RiskLevel } from "@/lib/types";
import { useApi } from "@/lib/useApi";

const LEVEL_TONE = { low: "green", medium: "amber", high: "red" } as const;

/**
 * The written risk assessment (EUDR Article 10) and mitigation record
 * (Article 11). The importer files the DDS, but this is the record they ask
 * the exporter for. A shipment can only be declared once the latest version
 * concludes the risk is negligible.
 */
export function RiskAssessmentPanel({ shipmentId, declared, onChanged }: { shipmentId: string; declared: boolean; onChanged: () => void }) {
  const list = useApi<RiskAssessment[]>(`/api/v1/shipments/${shipmentId}/risk-assessments`);
  const latest = list.data?.[0] ?? null;
  const [open, setOpen] = useState(false);
  const negligible = latest?.conclusion === "negligible";

  return (
    <Card>
      <CardHeader
        title="Risk assessment"
        icon={negligible ? <ShieldCheck /> : <ShieldAlert />}
        subtitle="EUDR Articles 10 and 11: the risks considered, what was done, and the conclusion"
        action={
          latest ? (
            <Badge tone={negligible ? "green" : "red"}>{negligible ? "Negligible risk" : "Risk not negligible"}</Badge>
          ) : (
            <Badge tone="amber">Not done</Badge>
          )
        }
      />
      <div className="space-y-3 px-5 py-4 text-sm">
        {latest ? (
          <>
            <p className="text-muted-foreground">
              Version {latest.version}, signed {dateTime(latest.created_at)} by {latest.assessed_by_name || "—"}. Country classification:{" "}
              <span className="font-medium text-foreground">{latest.country_risk}</span>.
            </p>
            <p className="rounded-lg bg-secondary/60 px-3 py-2 text-foreground">{latest.summary}</p>
            <div className="flex flex-wrap gap-1.5">
              {latest.risks.map((r) => (
                <Badge key={r.criterion} tone={LEVEL_TONE[r.level]}>
                  {r.criterion.replace(/_/g, " ")}: {r.level}
                </Badge>
              ))}
            </div>
            {latest.mitigation.length > 0 && (
              <ul className="list-disc space-y-0.5 pl-5 text-muted-foreground">
                {latest.mitigation.map((m, i) => (
                  <li key={i}>
                    {m.action} {m.done ? <span className="text-emerald-700">(done)</span> : <span className="text-amber-700">(planned)</span>}
                  </li>
                ))}
              </ul>
            )}
          </>
        ) : (
          <p className="text-muted-foreground">
            Before declaring, record which risks you looked at, what you did about them, and your conclusion. Ala Trace pre-fills each criterion from
            the checks, screening and plot data; you set the levels and sign.
          </p>
        )}
        {!declared && (
          <Can perm="compliance.review">
            <Button size="sm" variant={latest ? "secondary" : "primary"} icon={<ShieldCheck className="h-4 w-4" />} onClick={() => setOpen(true)}>
              {latest ? "New version" : "Assess risk"}
            </Button>
          </Can>
        )}
        {declared && <p className="text-xs text-muted-foreground">Frozen into the declaration. Withdraw the declaration to assess again.</p>}
      </div>
      {open && (
        <RiskForm
          shipmentId={shipmentId}
          previous={latest}
          onClose={() => setOpen(false)}
          onSaved={() => {
            setOpen(false);
            list.reload();
            onChanged();
          }}
        />
      )}
    </Card>
  );
}

function RiskForm({
  shipmentId,
  previous,
  onClose,
  onSaved,
}: {
  shipmentId: string;
  previous: RiskAssessment | null;
  onClose: () => void;
  onSaved: () => void;
}) {
  const draft = useApi<RiskDraft>(`/api/v1/shipments/${shipmentId}/risk-assessment/draft`);
  const [country, setCountry] = useState<CountryRisk>(previous?.country_risk ?? "standard");
  const [levels, setLevels] = useState<Record<string, RiskLevel>>({});
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [mitigation, setMitigation] = useState<{ action: string; done: boolean }[]>(previous?.mitigation ?? []);
  const [conclusion, setConclusion] = useState<RiskConclusion>("negligible");
  const [summary, setSummary] = useState(previous?.summary ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Start from the previous version where there is one, else from the evidence
  useEffect(() => {
    if (!draft.data) return;
    const prev = Object.fromEntries((previous?.risks ?? []).map((r) => [r.criterion, r]));
    setLevels(Object.fromEntries(draft.data.criteria.map((c) => [c.criterion, prev[c.criterion]?.level ?? c.suggested_level])));
    setNotes(Object.fromEntries(draft.data.criteria.map((c) => [c.criterion, prev[c.criterion]?.note ?? c.evidence])));
  }, [draft.data, previous]);

  const high = Object.entries(levels).filter(([, l]) => l === "high").map(([c]) => c);
  const anyDone = mitigation.some((m) => m.done && m.action.trim().length >= 3);
  const unexplained = Object.keys(levels).filter((c) => (notes[c] || "").trim().length < 10);
  const suggestionFor = (c: { criterion: string; suggestion: string }) =>
    c.suggestion
      .replace("{country_risk}", country)
      .replace("{due_diligence}", country === "low" ? "simplified due diligence applies" : "full due diligence applied");
  const fillEmpty = () => {
    if (!draft.data) return;
    const next = { ...notes };
    for (const c of draft.data.criteria) if (!(next[c.criterion] || "").trim() && c.suggestion) next[c.criterion] = suggestionFor(c);
    setNotes(next);
  };
  const blockedNegligible = conclusion === "negligible" && ((high.length > 0 && !anyDone) || (country === "high" && !anyDone));

  const save = async () => {
    setBusy(true);
    setError(null);
    try {
      await api(`/api/v1/shipments/${shipmentId}/risk-assessments`, {
        method: "POST",
        body: {
          country_risk: country,
          risks: Object.entries(levels).map(([criterion, level]) => ({ criterion, level, note: notes[criterion] || "" })),
          mitigation: mitigation.filter((m) => m.action.trim().length >= 3),
          conclusion,
          summary,
        },
      });
      toast.success("Risk assessment signed");
      onSaved();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Couldn't save");
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal open onClose={onClose} wide title="Risk assessment" description="Set a level for every criterion. The notes start from what Ala Trace already knows; edit them to say what you found.">
      <ErrorBox message={error || draft.error} />
      {!draft.data ? (
        <p className="py-6 text-sm text-muted-foreground">Gathering the evidence…</p>
      ) : (
        <div className="max-h-[65vh] space-y-5 overflow-y-auto pr-1 text-sm">
          <Field label="Country classification" hint="From the Commission's country list for the country of production. Standard and high need full due diligence.">
            <Select value={country} onChange={(e) => setCountry(e.target.value as CountryRisk)}>
              <option value="low">Low risk</option>
              <option value="standard">Standard risk</option>
              <option value="high">High risk</option>
            </Select>
          </Field>

          <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border bg-secondary/40 px-3 py-2 text-xs text-muted-foreground">
            <span>Every criterion needs a written finding. Where the records can&apos;t say, a suggestion is offered: only use it if it&apos;s true.</span>
            <Button size="sm" variant="secondary" onClick={fillEmpty}>
              Fill empty rows with suggestions
            </Button>
          </div>

          <div className="space-y-3">
            {draft.data.criteria.map((c) => (
              <div key={c.criterion} className="rounded-lg border border-border p-3">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="min-w-0 flex-1">
                    <p className="font-medium text-foreground">{c.title}</p>
                    <p className="text-xs text-muted-foreground">{c.guidance}</p>
                  </div>
                  <div className="flex gap-1" role="radiogroup" aria-label={`${c.title} level`}>
                    {(["low", "medium", "high"] as RiskLevel[]).map((l) => (
                      <button
                        key={l}
                        type="button"
                        role="radio"
                        aria-checked={levels[c.criterion] === l}
                        onClick={() => setLevels({ ...levels, [c.criterion]: l })}
                        className={`rounded-md border px-2.5 py-1 text-xs capitalize transition ${
                          levels[c.criterion] === l
                            ? l === "low"
                              ? "border-emerald-600 bg-emerald-50 text-emerald-800"
                              : l === "medium"
                                ? "border-amber-500 bg-amber-50 text-amber-800"
                                : "border-red-600 bg-red-50 text-red-800"
                            : "border-border text-muted-foreground hover:bg-secondary"
                        }`}
                      >
                        {l}
                      </button>
                    ))}
                  </div>
                </div>
                <Textarea
                  className="mt-2"
                  rows={2}
                  placeholder="What you found (required)"
                  value={notes[c.criterion] ?? ""}
                  onChange={(e) => setNotes({ ...notes, [c.criterion]: e.target.value })}
                  aria-label={`${c.title} note`}
                />
                {c.suggestion && (notes[c.criterion] || "").trim() !== suggestionFor(c) && (
                  <div className="mt-2 flex items-start justify-between gap-3 rounded-md bg-secondary/70 px-3 py-2 text-xs text-muted-foreground">
                    <span>
                      <span className="font-medium text-foreground">Suggested: </span>
                      {suggestionFor(c)}
                    </span>
                    <button
                      type="button"
                      className="flex-none font-medium text-primary hover:underline"
                      onClick={() => setNotes({ ...notes, [c.criterion]: suggestionFor(c) })}
                    >
                      Use
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>

          <div>
            <p className="mb-1.5 font-medium text-foreground">Mitigation steps</p>
            <p className="mb-2 text-xs text-muted-foreground">
              What you did (or will do) about any risk above low: a field visit, a GPS boundary walk, extra documents, an independent survey…
            </p>
            <div className="space-y-2">
              {mitigation.map((m, i) => (
                <div key={i} className="flex items-center gap-2">
                  <Input
                    value={m.action}
                    onChange={(e) => setMitigation(mitigation.map((x, j) => (j === i ? { ...x, action: e.target.value } : x)))}
                    placeholder="What was done"
                    aria-label="Mitigation step"
                  />
                  <label className="flex flex-none items-center gap-1.5 text-xs text-muted-foreground">
                    <input
                      type="checkbox"
                      checked={m.done}
                      onChange={(e) => setMitigation(mitigation.map((x, j) => (j === i ? { ...x, done: e.target.checked } : x)))}
                    />
                    Done
                  </label>
                  <button
                    type="button"
                    className="rounded p-1 text-muted-foreground hover:bg-secondary"
                    onClick={() => setMitigation(mitigation.filter((_, j) => j !== i))}
                    aria-label="Remove step"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              ))}
              <Button size="sm" variant="ghost" icon={<Plus className="h-4 w-4" />} onClick={() => setMitigation([...mitigation, { action: "", done: false }])}>
                Add a step
              </Button>
            </div>
          </div>

          <Field label="Conclusion" required>
            <Select value={conclusion} onChange={(e) => setConclusion(e.target.value as RiskConclusion)}>
              <option value="negligible">Risk is negligible: the shipment can be declared</option>
              <option value="not_negligible">Risk is not negligible: more work needed</option>
            </Select>
          </Field>
          {blockedNegligible && (
            <p className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
              {high.length > 0
                ? `Some criteria are rated high (${high.map((h) => h.replace(/_/g, " ")).join(", ")}). Record a completed mitigation step before concluding negligible.`
                : "Sourcing from a high risk country needs a completed mitigation step before concluding negligible."}
            </p>
          )}
          {unexplained.length > 0 && (
            <p className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
              Write a finding for every criterion ({unexplained.length} left): {unexplained.map((u) => u.replace(/_/g, " ")).join(", ")}.
            </p>
          )}
          <Field label="Summary" required hint="At least 20 characters. Why you reached this conclusion; an EU authority may read it.">
            <Textarea rows={3} value={summary} onChange={(e) => setSummary(e.target.value)} />
          </Field>
        </div>
      )}
      <div className="mt-4 flex justify-end gap-2">
        <Button variant="secondary" onClick={onClose}>
          Cancel
        </Button>
        <Button loading={busy} disabled={!draft.data || summary.trim().length < 20 || blockedNegligible || unexplained.length > 0} onClick={save}>
          Sign assessment
        </Button>
      </div>
    </Modal>
  );
}
