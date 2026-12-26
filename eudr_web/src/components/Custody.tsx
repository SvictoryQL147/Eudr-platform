"use client";

import { ArrowDownToLine, Plus, Trash2, Truck } from "lucide-react";
import { useMemo, useState } from "react";
import { toast } from "sonner";
import { ReasonDialog } from "@/components/DdsStatements";
import { Badge, Button, Card, CardHeader, ErrorBox, Field, Input, Modal, Select, Textarea } from "@/components/kit";
import { api } from "@/lib/api";
import { Can } from "@/lib/auth";
import { dateTime, kg, shortId } from "@/lib/format";
import type { Batch, BatchLineage, CustodyTransfer, Relationship, Transformation, TransformationKind } from "@/lib/types";
import { useApi } from "@/lib/useApi";

export function batchName(b: { id: string; label?: string | null }) {
  return b.label || shortId(b.id);
}

const KIND: Record<TransformationKind, string> = {
  split: "Split",
  merge: "Merged",
  process: "Processed",
  transit_loss: "Weighed on receipt",
};

const round = (x: number) => Math.round(x * 1000) / 1000;

/** Split one batch, merge several, or record processing loss. */
export function TransformDialog({ batches, start, onClose, onDone }: { batches: Batch[]; start?: Batch; onClose: () => void; onDone: () => void }) {
  const usable = batches.filter((b) => (b.status ?? "open") === "open" && b.shipment_ids.length === 0);
  const [kind, setKind] = useState<"split" | "merge" | "process">("split");
  const [inputs, setInputs] = useState<string[]>(start ? [start.id] : []);
  const [outputs, setOutputs] = useState<{ kg: string; label: string }[]>([
    { kg: "", label: "" },
    { kg: "", label: "" },
  ]);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const inKg = useMemo(() => round(usable.filter((b) => inputs.includes(b.id)).reduce((s, b) => s + b.output_kg, 0)), [usable, inputs]);
  const outKg = round(outputs.reduce((s, o) => s + (Number(o.kg) || 0), 0));
  const loss = round(inKg - outKg);
  const lossPct = inKg ? (100 * loss) / inKg : 0;

  const setKindAndShape = (k: typeof kind) => {
    setKind(k);
    setInputs(k === "merge" ? inputs : inputs.slice(0, 1));
    setOutputs(k === "split" ? [outputs[0] ?? { kg: "", label: "" }, outputs[1] ?? { kg: "", label: "" }] : [outputs[0] ?? { kg: "", label: "" }]);
  };
  const toggleInput = (id: string) =>
    setInputs(kind === "merge" ? (inputs.includes(id) ? inputs.filter((x) => x !== id) : [...inputs, id]) : [id]);

  const valid = inputs.length >= (kind === "merge" ? 2 : 1) && outputs.every((o) => Number(o.kg) > 0) && loss >= 0 && inKg > 0;

  return (
    <Modal open onClose={onClose} title="Split, merge or process" description="The batches you use are closed and new ones are made. Weights must add up: what goes in equals what comes out plus the loss." wide>
      <div className="space-y-4">
        <ErrorBox message={error} />
        <div className="grid grid-cols-3 gap-2">
          {(
            [
              ["split", "Split", "One batch into several"],
              ["merge", "Merge", "Several batches into one"],
              ["process", "Process", "Drying, fermenting, cleaning"],
            ] as const
          ).map(([k, l, h]) => (
            <button
              key={k}
              type="button"
              onClick={() => setKindAndShape(k)}
              className={`rounded-lg border p-3 text-left text-sm transition ${kind === k ? "border-primary bg-primary/5" : "border-border hover:bg-muted/40"}`}
            >
              <span className="block font-medium text-foreground">{l}</span>
              <span className="block text-xs text-muted-foreground">{h}</span>
            </button>
          ))}
        </div>

        <fieldset>
          <legend className="mb-1 text-sm font-medium text-foreground">{kind === "merge" ? "Batches to merge" : "Batch"}</legend>
          {usable.length === 0 ? (
            <p className="text-sm text-muted-foreground">No open batches outside a shipment.</p>
          ) : (
            <ul className="max-h-52 divide-y divide-border overflow-y-auto rounded-lg border border-border">
              {usable.map((b) => (
                <li key={b.id}>
                  <label className="flex min-h-[44px] cursor-pointer items-center gap-3 px-3 py-2 text-sm">
                    <input
                      type={kind === "merge" ? "checkbox" : "radio"}
                      name="input"
                      checked={inputs.includes(b.id)}
                      onChange={() => toggleInput(b.id)}
                      className="accent-[hsl(var(--primary))]"
                    />
                    <span className="flex-1 font-medium text-foreground">{batchName(b)}</span>
                    <span className="text-xs text-muted-foreground">{b.farm_count} farm{b.farm_count === 1 ? "" : "s"}</span>
                    <span className="tabular-nums">{kg(b.output_kg)}</span>
                  </label>
                </li>
              ))}
            </ul>
          )}
        </fieldset>

        <fieldset className="space-y-2">
          <legend className="mb-1 text-sm font-medium text-foreground">{kind === "split" ? "New batches" : "New batch"}</legend>
          {outputs.map((o, i) => (
            <div key={i} className="flex items-center gap-2">
              <Input
                aria-label={`Weight of new batch ${i + 1} in kg`}
                inputMode="decimal"
                placeholder="kg"
                className="w-28"
                value={o.kg}
                onChange={(e) => setOutputs(outputs.map((x, j) => (j === i ? { ...x, kg: e.target.value } : x)))}
              />
              <Input
                aria-label={`Label for new batch ${i + 1}`}
                placeholder="Label (optional), e.g. LOT-24A"
                maxLength={64}
                value={o.label}
                onChange={(e) => setOutputs(outputs.map((x, j) => (j === i ? { ...x, label: e.target.value } : x)))}
              />
              {kind === "split" && outputs.length > 2 && (
                <Button variant="ghost" size="sm" aria-label="Remove" onClick={() => setOutputs(outputs.filter((_, j) => j !== i))}>
                  <Trash2 className="h-4 w-4" />
                </Button>
              )}
            </div>
          ))}
          {kind === "split" && (
            <Button variant="ghost" size="sm" icon={<Plus className="h-4 w-4" />} onClick={() => setOutputs([...outputs, { kg: "", label: "" }])}>
              Add a batch
            </Button>
          )}
        </fieldset>

        <div className={`rounded-lg px-3 py-2 text-sm ${loss < 0 ? "bg-red-50 text-red-900" : "bg-muted/50 text-foreground"}`}>
          In {kg(inKg)} · out {kg(outKg)} ·{" "}
          {loss < 0 ? (
            <b>{kg(-loss)} more out than in. Weights can&apos;t grow.</b>
          ) : (
            <>
              loss <b>{kg(loss)}</b>
              {inKg > 0 && ` (${lossPct.toFixed(1)}%)`}
            </>
          )}
        </div>
        <Field label="Note" hint="Optional, e.g. sun-dried 6 days">
          <Textarea rows={2} maxLength={1000} value={note} onChange={(e) => setNote(e.target.value)} />
        </Field>
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button
            loading={busy}
            disabled={!valid}
            onClick={async () => {
              setBusy(true);
              setError(null);
              try {
                await api<Transformation>("/api/v1/batches/transform", {
                  body: {
                    kind,
                    input_batch_ids: inputs,
                    outputs: outputs.map((o) => ({ output_kg: Number(o.kg), label: o.label.trim() || null })),
                    loss_kg: loss,
                    note: note.trim() || null,
                  },
                });
                toast.success(kind === "split" ? "Batch split" : kind === "merge" ? "Batches merged" : "Processing recorded");
                onDone();
              } catch (e) {
                setError(e instanceof Error ? e.message : "Couldn't save");
              } finally {
                setBusy(false);
              }
            }}
          >
            Save
          </Button>
        </div>
      </div>
    </Modal>
  );
}

/** Hand a whole batch to a connected buyer company. */
export function HandoverDialog({ batch, onClose, onDone }: { batch: Batch; onClose: () => void; onDone: () => void }) {
  const links = useApi<Relationship[]>("/api/v1/relationships?state=active");
  const buyers = (links.data ?? []).filter((r) => r.my_side === "supplier" && r.partner);
  const [to, setTo] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const target = to || buyers[0]?.partner?.id || "";
  return (
    <Modal open onClose={onClose} title={`Hand over ${batchName(batch)}`} description={`${kg(batch.output_kg)} from ${batch.farm_count} farm${batch.farm_count === 1 ? "" : "s"}. The batch is locked until they weigh and accept it.`}>
      <div className="space-y-4">
        <ErrorBox message={error} />
        {links.loading ? null : buyers.length === 0 ? (
          <p className="text-sm text-muted-foreground">No buyer companies connected. Connect with them on the Buyers &amp; suppliers page first.</p>
        ) : (
          <>
            <Field label="To" required>
              <Select value={target} onChange={(e) => setTo(e.target.value)}>
                {buyers.map((r) => (
                  <option key={r.partner!.id} value={r.partner!.id}>
                    {r.partner!.name}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Note" hint="Optional, e.g. truck plate or waybill number">
              <Input maxLength={1000} value={note} onChange={(e) => setNote(e.target.value)} />
            </Field>
            <p className="text-xs text-muted-foreground">
              Once they accept, they own the batch and see the farms and producers behind it, which they need for their own due diligence.
            </p>
          </>
        )}
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button
            loading={busy}
            disabled={!target}
            icon={<Truck className="h-4 w-4" />}
            onClick={async () => {
              setBusy(true);
              setError(null);
              try {
                await api(`/api/v1/batches/${batch.id}/transfer`, { body: { to_organization_id: target, note: note.trim() || null } });
                toast.success("Handover sent");
                onDone();
              } catch (e) {
                setError(e instanceof Error ? e.message : "Couldn't send");
              } finally {
                setBusy(false);
              }
            }}
          >
            Send handover
          </Button>
        </div>
      </div>
    </Modal>
  );
}

/** Batches other companies are handing to you, and yours waiting on them. */
export function Handovers({ onChanged }: { onChanged: () => void }) {
  const list = useApi<CustodyTransfer[]>("/api/v1/transfers?state=proposed");
  const [receiving, setReceiving] = useState<CustodyTransfer | null>(null);
  const [refusing, setRefusing] = useState<CustodyTransfer | null>(null);
  const rows = list.data ?? [];
  if (rows.length === 0) return null;
  const refresh = () => {
    list.reload();
    onChanged();
  };
  return (
    <Card className="mb-6 border-primary/40">
      <CardHeader title="Handovers waiting" icon={<Truck />} subtitle="Batches moving between companies" />
      <ul className="divide-y divide-border">
        {rows.map((t) => (
          <li key={t.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-3 text-sm">
            <div className="min-w-0">
              <p className="font-medium text-foreground">
                {t.direction === "incoming" ? `${t.partner.name} is handing you ${t.batch_label || "a batch"}` : `${t.batch_label || "Batch"} → ${t.partner.name}`}
              </p>
              <p className="text-muted-foreground">
                {kg(t.sent_kg)} from {t.farm_count} farm{t.farm_count === 1 ? "" : "s"} · sent {dateTime(t.proposed_at)} by {t.proposed_by_name}
                {t.note ? ` · ${t.note}` : ""}
              </p>
            </div>
            <Can perm="supply_chain.write">
              {t.direction === "incoming" ? (
                <div className="flex gap-2">
                  <Button variant="secondary" size="sm" onClick={() => setRefusing(t)}>
                    Refuse
                  </Button>
                  <Button size="sm" icon={<ArrowDownToLine className="h-4 w-4" />} onClick={() => setReceiving(t)}>
                    Weigh and accept
                  </Button>
                </div>
              ) : (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={async () => {
                    try {
                      await api(`/api/v1/transfers/${t.id}/cancel`, { method: "POST" });
                      toast.success("Handover cancelled");
                      refresh();
                    } catch (e) {
                      toast.error(e instanceof Error ? e.message : "Couldn't cancel");
                    }
                  }}
                >
                  Cancel
                </Button>
              )}
            </Can>
          </li>
        ))}
      </ul>
      {receiving && <Receive transfer={receiving} onClose={() => setReceiving(null)} onDone={() => { setReceiving(null); refresh(); }} />}
      {refusing && (
        <ReasonDialog
          title={`Refuse ${refusing.batch_label || "this batch"}?`}
          description={`${refusing.partner.name} sees your reason and gets the batch back.`}
          action="Refuse"
          onClose={() => setRefusing(null)}
          onConfirm={async (reason) => {
            await api(`/api/v1/transfers/${refusing.id}/reject`, { body: { note: reason } });
            setRefusing(null);
            refresh();
            toast.success("Handover refused");
          }}
        />
      )}
    </Card>
  );
}

function Receive({ transfer, onClose, onDone }: { transfer: CustodyTransfer; onClose: () => void; onDone: () => void }) {
  const [weight, setWeight] = useState(String(transfer.sent_kg));
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const w = Number(weight);
  const short = round(transfer.sent_kg - w);
  return (
    <Modal open onClose={onClose} title={`Receive ${transfer.batch_label || "batch"}`} description={`${transfer.partner.name} sent ${kg(transfer.sent_kg)}. Enter what you weighed.`}>
      <div className="space-y-4">
        <ErrorBox message={error} />
        <Field label="Weight received (kg)" required>
          <Input inputMode="decimal" value={weight} onChange={(e) => setWeight(e.target.value)} className="w-36" />
        </Field>
        {w > transfer.sent_kg + 0.001 ? (
          <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-900">More than was sent. Re-weigh, or ask {transfer.partner.name} to correct the batch.</p>
        ) : short > 0.0005 ? (
          <p className="rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900">{kg(short)} short. It&apos;s recorded as transit loss in both companies&apos; history.</p>
        ) : null}
        <Field label="Note" hint="Optional">
          <Input maxLength={1000} value={note} onChange={(e) => setNote(e.target.value)} />
        </Field>
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button
            loading={busy}
            disabled={!(w > 0) || w > transfer.sent_kg + 0.001}
            onClick={async () => {
              setBusy(true);
              setError(null);
              try {
                await api(`/api/v1/transfers/${transfer.id}/accept`, { body: { received_kg: w, note: note.trim() || null } });
                toast.success("Batch received");
                onDone();
              } catch (e) {
                setError(e instanceof Error ? e.message : "Couldn't accept");
              } finally {
                setBusy(false);
              }
            }}
          >
            Accept batch
          </Button>
        </div>
      </div>
    </Modal>
  );
}

/** Where a batch came from and what it became, inside its expanded row. */
export function LineageSummary({ batchId }: { batchId: string }) {
  const { data } = useApi<BatchLineage>(`/api/v1/batches/${batchId}/lineage`);
  if (!data || (!data.made_by && !data.used_in && data.transfers.length === 0)) return null;
  const list = (items: Transformation["inputs"]) => items.map((b) => `${b.label || shortId(b.id)} (${kg(b.quantity_kg)})`).join(", ");
  return (
    <div className="mt-3 space-y-1 border-t border-border pt-3 text-sm">
      {data.made_by && (
        <p>
          <span className="text-muted-foreground">{KIND[data.made_by.kind]} from </span>
          {list(data.made_by.inputs)}
          {data.made_by.loss_kg > 0 && <span className="text-muted-foreground"> · loss {kg(data.made_by.loss_kg)} ({data.made_by.loss_percent}%)</span>}
          {data.made_by.note && <span className="text-muted-foreground"> · {data.made_by.note}</span>}
        </p>
      )}
      {data.used_in && (
        <p>
          <span className="text-muted-foreground">{KIND[data.used_in.kind]} into </span>
          {list(data.used_in.outputs)}
          {data.used_in.loss_kg > 0 && <span className="text-muted-foreground"> · loss {kg(data.used_in.loss_kg)}</span>}
        </p>
      )}
      {data.transfers.map((t) => (
        <p key={t.id}>
          <span className="text-muted-foreground">{t.direction === "incoming" ? "From" : "To"} </span>
          {t.partner.name} <Badge tone={t.status === "accepted" ? "green" : t.status === "proposed" ? "amber" : "stone"}>{t.status}</Badge>
          {t.received_kg != null && <span className="text-muted-foreground"> · received {kg(t.received_kg)} of {kg(t.sent_kg)}</span>}
          {t.response_note && <span className="text-muted-foreground"> · {t.response_note}</span>}
        </p>
      ))}
    </div>
  );
}
