"use client";

import { useState } from "react";
import { toast } from "sonner";
import { Badge, Button, ErrorBox, Field, Input, Modal, Select, Textarea } from "@/components/kit";
import { api } from "@/lib/api";
import { kg } from "@/lib/format";
import type { DdsState, DdsStatementDetail, Shipment } from "@/lib/types";

const STATE: Record<DdsState, { label: string; tone: "green" | "amber" | "stone" | "red" }> = {
  active: { label: "Active", tone: "green" },
  expiring: { label: "Running out", tone: "amber" },
  exhausted: { label: "Fully used", tone: "stone" },
  expired: { label: "Period ended", tone: "stone" },
  withdrawn: { label: "Withdrawn", tone: "red" },
};

export function DdsStateBadge({ state }: { state: DdsState }) {
  return <Badge tone={STATE[state].tone}>{STATE[state].label}</Badge>;
}

/** Used kg of the declared quantity, as a bar with the numbers beside it. */
export function DdsUsage({ used, total }: { used: number; total: number }) {
  const pct = total > 0 ? Math.min(100, Math.round((used / total) * 100)) : 0;
  return (
    <div className="min-w-[10rem]">
      <div className="h-1.5 overflow-hidden rounded-full bg-secondary" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
        <div className={`h-full ${pct >= 90 ? "bg-amber-500" : "bg-primary"}`} style={{ width: `${pct}%` }} />
      </div>
      <p className="mt-1 text-xs text-muted-foreground">
        {kg(used)} of {kg(total)} used
      </p>
    </div>
  );
}

const today = () => new Date().toISOString().slice(0, 10);

export function RecordStatement({ onClose, onDone }: { onClose: () => void; onDone: (s: DdsStatementDetail) => void }) {
  const [form, setForm] = useState({
    reference_number: "",
    verification_number: "",
    operator_name: "",
    operator_role: "importer",
    commodity: "cocoa",
    declared_quantity_kg: "",
    submitted_on: today(),
    covers_until: "",
    notes: "",
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
    setForm({ ...form, [k]: e.target.value });

  return (
    <Modal
      open
      onClose={onClose}
      title="Record a due diligence statement"
      description="Enter a statement already filed in the EU Information System. Ala Trace doesn't file it; it keeps the reference and counts your declared shipments against it."
      wide
    >
      <form
        className="space-y-4"
        onSubmit={async (e) => {
          e.preventDefault();
          setBusy(true);
          setError(null);
          try {
            const s = await api<DdsStatementDetail>("/api/v1/dds-statements", {
              body: {
                ...form,
                declared_quantity_kg: Number(form.declared_quantity_kg),
                verification_number: form.verification_number || null,
                operator_name: form.operator_name || null,
                covers_until: form.covers_until || null,
                notes: form.notes || null,
              },
            });
            toast.success(`Statement ${s.reference_number} recorded`);
            onDone(s);
          } catch (err) {
            setError(err instanceof Error ? err.message : "Couldn't record the statement");
          } finally {
            setBusy(false);
          }
        }}
      >
        <ErrorBox message={error} />
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <Field label="Reference number" required>
            <Input required autoFocus value={form.reference_number} onChange={set("reference_number")} className="font-mono" />
          </Field>
          <Field label="Verification number">
            <Input value={form.verification_number} onChange={set("verification_number")} className="font-mono" />
          </Field>
          <Field label="Filed by" hint="Usually the EU importer">
            <Input value={form.operator_name} onChange={set("operator_name")} placeholder="Company name" />
          </Field>
          <Field label="Their role">
            <Select value={form.operator_role} onChange={set("operator_role")}>
              <option value="importer">Importer</option>
              <option value="trader">Trader</option>
              <option value="exporter">Exporter (filed it themselves)</option>
              <option value="other">Other</option>
            </Select>
          </Field>
          <Field label="Commodity" required>
            <Select value={form.commodity} onChange={set("commodity")}>
              <option value="cocoa">Cocoa</option>
              <option value="rubber">Rubber</option>
              <option value="palm oil">Palm oil</option>
              <option value="coffee">Coffee</option>
              <option value="soya">Soya</option>
              <option value="wood">Wood</option>
              <option value="cattle">Cattle</option>
            </Select>
          </Field>
          <Field label="Quantity declared (kg net mass)" required>
            <Input required type="number" min={0.001} step="0.001" inputMode="decimal" value={form.declared_quantity_kg} onChange={set("declared_quantity_kg")} />
          </Field>
          <Field label="Submitted on" required>
            <Input required type="date" max={today()} value={form.submitted_on} onChange={set("submitted_on")} />
          </Field>
          <Field label="Covers shipments until" hint="Leave empty for the longest allowed: 12 months after submission">
            <Input type="date" value={form.covers_until} onChange={set("covers_until")} />
          </Field>
        </div>
        <Field label="Notes">
          <Textarea rows={2} value={form.notes} onChange={set("notes")} />
        </Field>
        <div className="flex justify-end gap-2">
          <Button type="button" variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" loading={busy}>
            Record statement
          </Button>
        </div>
      </form>
    </Modal>
  );
}

export function AddShipment({
  statement,
  shipments,
  onClose,
  onDone,
}: {
  statement: DdsStatementDetail;
  shipments: Shipment[];
  onClose: () => void;
  onDone: (s: DdsStatementDetail) => void;
}) {
  const counted = new Set(statement.allocations.filter((a) => !a.released_at).map((a) => a.shipment_id));
  const options = shipments.filter(
    (s) =>
      s.status === "declared" &&
      !counted.has(s.id) &&
      (s.commodity || "cocoa").toLowerCase() === statement.commodity.toLowerCase() &&
      (!s.dds_reference || s.dds_reference === statement.reference_number),
  );
  const [shipmentId, setShipmentId] = useState(options[0]?.id ?? "");
  const [quantity, setQuantity] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const chosen = options.find((s) => s.id === shipmentId);

  return (
    <Modal open onClose={onClose} title="Count a shipment against this statement" description={`${kg(statement.remaining_kg)} left on ${statement.reference_number}.`}>
      {options.length === 0 ? (
        <div className="space-y-4 text-sm">
          <p className="text-muted-foreground">
            No declared {statement.commodity} shipments are waiting for a statement. Declare a shipment first (on its page, after its checks pass), then come back here.
          </p>
          <div className="flex justify-end">
            <Button onClick={onClose}>Close</Button>
          </div>
        </div>
      ) : (
        <form
          className="space-y-4"
          onSubmit={async (e) => {
            e.preventDefault();
            setBusy(true);
            setError(null);
            try {
              const s = await api<DdsStatementDetail>(`/api/v1/dds-statements/${statement.id}/allocations`, {
                body: { shipment_id: shipmentId, quantity_kg: quantity ? Number(quantity) : null },
              });
              toast.success("Shipment counted against the statement");
              onDone(s);
            } catch (err) {
              setError(err instanceof Error ? err.message : "Couldn't add the shipment");
            } finally {
              setBusy(false);
            }
          }}
        >
          <ErrorBox message={error} />
          <Field label="Declared shipment" required>
            <Select value={shipmentId} onChange={(e) => setShipmentId(e.target.value)}>
              {options.map((s) => (
                <option key={s.id} value={s.id}>
                  {(s.reference || s.id.slice(0, 8)) + (s.buyer_name ? ` · ${s.buyer_name}` : "")} · {kg(s.net_mass_kg)}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Quantity to count (kg)" hint={chosen ? `Leave empty to count the whole shipment, ${kg(chosen.net_mass_kg)}` : undefined}>
            <Input type="number" min={0.001} step="0.001" inputMode="decimal" value={quantity} onChange={(e) => setQuantity(e.target.value)} />
          </Field>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" loading={busy} disabled={!shipmentId}>
              Count shipment
            </Button>
          </div>
        </form>
      )}
    </Modal>
  );
}

/** Asks for a written reason before withdrawing a statement or releasing a shipment from it. */
export function ReasonDialog({
  title,
  description,
  action,
  onClose,
  onConfirm,
}: {
  title: string;
  description: string;
  action: string;
  onClose: () => void;
  onConfirm: (reason: string) => Promise<void>;
}) {
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  return (
    <Modal open onClose={onClose} title={title} description={description}>
      <form
        className="space-y-4"
        onSubmit={async (e) => {
          e.preventDefault();
          setBusy(true);
          setError(null);
          try {
            await onConfirm(reason.trim());
          } catch (err) {
            setError(err instanceof Error ? err.message : "Something went wrong");
          } finally {
            setBusy(false);
          }
        }}
      >
        <ErrorBox message={error} />
        <Field label="Reason" required hint="Kept in the activity history">
          <Textarea required minLength={3} rows={3} autoFocus value={reason} onChange={(e) => setReason(e.target.value)} />
        </Field>
        <div className="flex justify-end gap-2">
          <Button type="button" variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" variant="danger" loading={busy} disabled={reason.trim().length < 3}>
            {action}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
