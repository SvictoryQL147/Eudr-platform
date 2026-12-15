"use client";

import { Download, ShieldCheck, ShieldOff, UserX } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { api, downloadFile } from "@/lib/api";
import { Can, useAuth } from "@/lib/auth";
import { CONSENT_METHODS, CONSENT_SCRIPT, consentLabel, consentState } from "@/lib/consent";
import { date } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { ConsentMethod, Farmer } from "@/lib/types";
import { Badge, Button, Card, CardHeader, ErrorBox, Field, Input, Modal, Select } from "./kit";

export function ConsentBadge({ farmer }: { farmer: Farmer }) {
  const s = consentState(farmer);
  if (s === "given") return <Badge tone="green">Consent recorded</Badge>;
  if (s === "withdrawn") return <Badge tone="red">Consent withdrawn</Badge>;
  if (s === "removed") return <Badge tone="stone">Details removed</Badge>;
  return <Badge tone="amber">No consent</Badge>;
}

/* Consent is one clear tap: a large box the agent ticks once the farmer has
   heard the script and agreed, then a tap on how they agreed. Unticked means
   "not recorded yet" and the farmer shows as No consent. */
export function ConsentPicker({
  method,
  onMethod,
  defaultMethod = "signed_form",
  large = false,
}: {
  method: ConsentMethod | "";
  onMethod: (m: ConsentMethod | "") => void;
  defaultMethod?: ConsentMethod;
  large?: boolean;
}) {
  const agreed = method !== "";
  return (
    <div className="space-y-3">
      <label
        className={cn(
          "flex cursor-pointer items-start gap-3 rounded-lg border-2 p-4 transition-colors focus-within:ring-2 focus-within:ring-ring",
          agreed ? "border-emerald-400 bg-emerald-50" : "border-border hover:border-primary/50 hover:bg-accent",
        )}
      >
        <input
          type="checkbox"
          className={cn("mt-0.5 flex-none accent-[#3F7A55]", large ? "h-6 w-6" : "h-5 w-5")}
          checked={agreed}
          onChange={(e) => onMethod(e.target.checked ? defaultMethod : "")}
        />
        <span className={cn("leading-snug", large ? "text-base" : "text-sm")}>
          <span className="block font-medium">The farmer agreed</span>
          <span className="block text-muted-foreground">I read this to them in a language they understand, and they said yes.</span>
        </span>
      </label>
      {agreed && (
        <div role="radiogroup" aria-label="How they agreed">
          <p className="mb-2 text-sm font-medium">How did they agree?</p>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
            {CONSENT_METHODS.map((c) => {
              const on = method === c.value;
              return (
                <label
                  key={c.value}
                  className={cn(
                    "flex cursor-pointer items-center gap-3 rounded-md border px-3 text-sm transition-colors focus-within:ring-2 focus-within:ring-ring",
                    large ? "min-h-12" : "min-h-11",
                    on ? "border-primary bg-primary/10 text-foreground" : "border-border text-muted-foreground hover:bg-accent hover:text-foreground",
                  )}
                >
                  <input type="radio" name="consent-method" className="h-4 w-4 accent-[#98C922]" checked={on} onChange={() => onMethod(c.value)} />
                  {c.label}
                </label>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}

export function ConsentFields({
  method,
  onMethod,
  day,
  onDay,
}: {
  method: ConsentMethod | "";
  onMethod: (m: ConsentMethod | "") => void;
  day: string;
  onDay: (d: string) => void;
}) {
  const today = new Date().toISOString().slice(0, 10);
  return (
    <fieldset className="space-y-3 rounded-lg border border-border p-4">
      <legend className="px-1 text-sm font-medium">Consent</legend>
      <p className="text-sm text-muted-foreground">Read this to the farmer, in their language, before you record their details:</p>
      <blockquote className="border-l-2 border-primary pl-3 text-sm leading-relaxed">{CONSENT_SCRIPT}</blockquote>
      <ConsentPicker method={method} onMethod={onMethod} />
      {method && (
        <div className="max-w-xs">
          <Field label="Date they agreed">
            <Input type="date" max={today} value={day} onChange={(e) => onDay(e.target.value)} />
          </Field>
        </div>
      )}
      {method === "signed_form" || method === "thumbprint" ? (
        <p className="text-xs text-muted-foreground">Upload a photo of the signed form under Documents on the farmer&apos;s page.</p>
      ) : null}
    </fieldset>
  );
}

function RecordConsent({ farmer, onClose, onSaved }: { farmer: Farmer; onClose: () => void; onSaved: () => void }) {
  const [method, setMethod] = useState<ConsentMethod | "">("signed_form");
  const [day, setDay] = useState(new Date().toISOString().slice(0, 10));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  return (
    <Modal open onClose={onClose} title="Record consent" description={farmer.full_name}>
      <form
        className="space-y-4"
        onSubmit={async (e) => {
          e.preventDefault();
          if (!method) return setError("Choose how the farmer agreed");
          setBusy(true);
          setError(null);
          try {
            await api(`/api/v1/farmers/${farmer.id}/consent`, { body: { method, given_at: day ? `${day}T12:00:00Z` : null } });
            toast.success("Consent recorded");
            onSaved();
            onClose();
          } catch (err) {
            setError(err instanceof Error ? err.message : "Couldn't save");
          } finally {
            setBusy(false);
          }
        }}
      >
        <ErrorBox message={error} />
        <ConsentFields method={method} onMethod={setMethod} day={day} onDay={setDay} />
        <div className="flex justify-end gap-2">
          <Button type="button" variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" loading={busy}>
            Record consent
          </Button>
        </div>
      </form>
    </Modal>
  );
}

function RemoveDetails({ farmer, onClose, onSaved }: { farmer: Farmer; onClose: () => void; onSaved: () => void }) {
  const [typed, setTyped] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  return (
    <Modal open onClose={onClose} title="Remove personal details" description="This can't be undone.">
      <div className="space-y-4 text-sm">
        <ErrorBox message={error} />
        <p>
          This removes <b>{farmer.full_name}</b>&apos;s name, phone number and ID number. Their farms, boundaries and quantities stay, because they are the
          evidence behind your shipments, which EU law requires you to keep for five years. On their own they no longer identify the farmer.
        </p>
        <p className="text-muted-foreground">Download their data first if they asked for a copy.</p>
        <Field label={`Type REMOVE to confirm`}>
          <Input value={typed} onChange={(e) => setTyped(e.target.value)} autoComplete="off" />
        </Field>
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button
            variant="danger"
            disabled={typed.trim().toUpperCase() !== "REMOVE"}
            loading={busy}
            onClick={async () => {
              setBusy(true);
              setError(null);
              try {
                await api(`/api/v1/farmers/${farmer.id}/anonymise`, { method: "POST" });
                toast.success("Personal details removed");
                onSaved();
                onClose();
              } catch (err) {
                setError(err instanceof Error ? err.message : "Couldn't remove");
              } finally {
                setBusy(false);
              }
            }}
          >
            Remove details
          </Button>
        </div>
      </div>
    </Modal>
  );
}

export function ConsentCard({ farmer, onChange }: { farmer: Farmer; onChange: () => void }) {
  const { can } = useAuth();
  const [recording, setRecording] = useState(false);
  const [removing, setRemoving] = useState(false);
  const s = consentState(farmer);

  const download = async () => {
    try {
      await downloadFile(`/api/v1/farmers/${farmer.id}/export`, `farmer-${farmer.id.slice(0, 8)}.json`);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Couldn't export");
    }
  };

  return (
    <Card>
      <CardHeader title="Consent and personal data" subtitle="Nigeria Data Protection Act" icon={<ShieldCheck className="h-4 w-4" />} />
      <div className="space-y-4 p-5 text-sm">
        <div className="flex items-center justify-between gap-3">
          <ConsentBadge farmer={farmer} />
          {s === "given" && (
            <span className="text-right text-muted-foreground">
              {consentLabel(farmer.consent_method)}, {date(farmer.consent_given_at)}
            </span>
          )}
          {s === "withdrawn" && <span className="text-muted-foreground">on {date(farmer.consent_withdrawn_at)}</span>}
          {s === "removed" && <span className="text-muted-foreground">on {date(farmer.anonymised_at)}</span>}
        </div>
        {s === "given" && farmer.consent_recorded_by_name && <p className="text-muted-foreground">Recorded by {farmer.consent_recorded_by_name}</p>}
        {s === "missing" && <p className="text-muted-foreground">Record the farmer&apos;s consent before their details are shared with buyers.</p>}
        {s === "removed" && <p className="text-muted-foreground">Name, phone and ID were removed on request. Farms and quantities are kept as shipment evidence.</p>}
        {s !== "removed" && (
          <div className="flex flex-wrap gap-2">
            <Can perm="records.write">
              {s !== "given" ? (
                <Button size="sm" icon={<ShieldCheck className="h-4 w-4" />} onClick={() => setRecording(true)}>
                  Record consent
                </Button>
              ) : (
                <Button
                  size="sm"
                  variant="secondary"
                  icon={<ShieldOff className="h-4 w-4" />}
                  onClick={async () => {
                    if (!window.confirm("Record that this farmer has withdrawn consent?")) return;
                    try {
                      await api(`/api/v1/farmers/${farmer.id}/consent/withdraw`, { method: "POST" });
                      toast.success("Withdrawal recorded");
                      onChange();
                    } catch (e) {
                      toast.error(e instanceof Error ? e.message : "Couldn't save");
                    }
                  }}
                >
                  Consent withdrawn
                </Button>
              )}
            </Can>
            {can("personal_data.manage") && (
              <>
                <Button size="sm" variant="secondary" icon={<Download className="h-4 w-4" />} onClick={download}>
                  Download their data
                </Button>
                <Button size="sm" variant="secondary" icon={<UserX className="h-4 w-4" />} onClick={() => setRemoving(true)}>
                  Remove personal details
                </Button>
              </>
            )}
          </div>
        )}
      </div>
      {recording && <RecordConsent farmer={farmer} onClose={() => setRecording(false)} onSaved={onChange} />}
      {removing && <RemoveDetails farmer={farmer} onClose={() => setRemoving(false)} onSaved={onChange} />}
    </Card>
  );
}
