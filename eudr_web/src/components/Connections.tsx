"use client";

import { useState } from "react";
import { Badge, Button, ErrorBox, Field, Input, Modal, Select, Textarea } from "@/components/kit";
import { api } from "@/lib/api";
import type { OrganizationProfile, OrganizationType, Partner, RelationshipInviteResult, RelationshipStatus, Side } from "@/lib/types";

export const ORG_TYPES: Record<OrganizationType, string> = {
  exporter: "Exporter",
  cooperative: "Cooperative",
  aggregator: "Aggregator",
  processor: "Processor",
  importer: "EU importer",
  trader: "Trader",
  other: "Other",
};

export const COMMODITIES: Record<string, string> = {
  cocoa: "Cocoa",
  coffee: "Coffee",
  palm_oil: "Palm oil",
  rubber: "Rubber",
  soya: "Soya",
  cattle: "Cattle",
  wood: "Wood",
};

export function commodityList(list: string[]) {
  return list.map((c) => COMMODITIES[c] ?? c).join(", ");
}

const STATUS: Record<RelationshipStatus, { label: string; tone: "green" | "amber" | "stone" }> = {
  invited: { label: "Invitation sent", tone: "amber" },
  active: { label: "Connected", tone: "green" },
  declined: { label: "Declined", tone: "stone" },
  cancelled: { label: "Cancelled", tone: "stone" },
  ended: { label: "Ended", tone: "stone" },
};

export function RelationshipBadge({ status }: { status: RelationshipStatus }) {
  const s = STATUS[status];
  return <Badge tone={s.tone}>{s.label}</Badge>;
}

/** Verification means the company was checked by the Ala Trace team. It
 * never means anything is EUDR compliant, so the wording stays narrow. */
export function VerifiedBadge({ status }: { status: Partner["verification_status"] }) {
  if (status === "verified") return <Badge tone="green">Company checked</Badge>;
  if (status === "pending") return <Badge tone="amber">Check in progress</Badge>;
  return <Badge>Not checked yet</Badge>;
}

export function PartnerLine({ partner }: { partner: Partner }) {
  return (
    <span className="block text-xs text-muted-foreground">
      {partner.organization_type_label}
      {partner.country_code ? `, ${partner.country_code}` : ""}
    </span>
  );
}

export function EditProfile({ profile, onClose }: { profile: OrganizationProfile; onClose: () => void }) {
  const [form, setForm] = useState({ name: profile.name, organization_type: profile.organization_type, country_code: profile.country_code ?? "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  return (
    <Modal open onClose={onClose} title="Company profile" description="Companies you connect with see your name, type and country. Nothing else.">
      <form
        className="space-y-4"
        onSubmit={async (e) => {
          e.preventDefault();
          setBusy(true);
          setError(null);
          try {
            await api("/api/v1/organization", { method: "PATCH", body: { ...form, country_code: form.country_code || null } });
            onClose();
          } catch (err) {
            setError(err instanceof Error ? err.message : "Couldn't save");
          } finally {
            setBusy(false);
          }
        }}
      >
        <ErrorBox message={error} />
        <Field label="Company name" required>
          <Input required minLength={2} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
        </Field>
        <Field label="What your company does" required>
          <Select value={form.organization_type} onChange={(e) => setForm({ ...form, organization_type: e.target.value as OrganizationType })}>
            {Object.entries(ORG_TYPES).map(([v, l]) => (
              <option key={v} value={v}>
                {l}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Country" hint="Two-letter code, e.g. NG, GH, NL">
          <Input
            maxLength={2}
            className="w-24 uppercase"
            value={form.country_code}
            onChange={(e) => setForm({ ...form, country_code: e.target.value.toUpperCase().replace(/[^A-Z]/g, "") })}
          />
        </Field>
        <div className="flex justify-end gap-2">
          <Button type="button" variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" loading={busy}>
            Save profile
          </Button>
        </div>
      </form>
    </Modal>
  );
}

export function InviteCompany({ onClose, onSent }: { onClose: () => void; onSent: (r: RelationshipInviteResult) => void }) {
  const [email, setEmail] = useState("");
  const [side, setSide] = useState<Side>("buyer");
  const [goods, setGoods] = useState<string[]>(["cocoa"]);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const toggle = (c: string) => setGoods(goods.includes(c) ? goods.filter((g) => g !== c) : [...goods, c]);

  return (
    <Modal
      open
      onClose={onClose}
      title="Connect with a company"
      description="We email them a link. Once they accept, the two companies are linked. Connecting doesn't share any records by itself."
      wide
    >
      <form
        className="space-y-4"
        onSubmit={async (e) => {
          e.preventDefault();
          setBusy(true);
          setError(null);
          try {
            onSent(
              await api<RelationshipInviteResult>("/api/v1/relationships", {
                body: { email: email.trim(), their_side: side, commodities: goods, message: message.trim() || null },
              }),
            );
          } catch (err) {
            setError(err instanceof Error ? err.message : "Couldn't send the invitation");
          } finally {
            setBusy(false);
          }
        }}
      >
        <ErrorBox message={error} />
        <fieldset className="space-y-2">
          <legend className="text-sm font-medium text-foreground">They are</legend>
          <div className="grid gap-2 sm:grid-cols-2">
            {(
              [
                ["buyer", "Your buyer", "An importer or trader you sell to"],
                ["supplier", "Your supplier", "A cooperative or aggregator you buy from"],
              ] as const
            ).map(([v, label, hint]) => (
              <label
                key={v}
                className={`flex cursor-pointer gap-3 rounded-lg border p-3 text-sm transition ${side === v ? "border-primary bg-primary/5" : "border-border hover:bg-muted/40"}`}
              >
                <input type="radio" name="side" value={v} checked={side === v} onChange={() => setSide(v)} className="mt-0.5 accent-[hsl(var(--primary))]" />
                <span>
                  <span className="block font-medium text-foreground">{label}</span>
                  <span className="block text-xs text-muted-foreground">{hint}</span>
                </span>
              </label>
            ))}
          </div>
        </fieldset>
        <Field label="Email of someone at that company" required hint="Anyone there with an admin account can accept">
          <Input type="email" required autoComplete="off" value={email} onChange={(e) => setEmail(e.target.value)} />
        </Field>
        <fieldset className="space-y-2">
          <legend className="text-sm font-medium text-foreground">Goods</legend>
          <div className="flex flex-wrap gap-2">
            {Object.entries(COMMODITIES).map(([v, l]) => (
              <label
                key={v}
                className={`flex min-h-[44px] cursor-pointer items-center gap-2 rounded-lg border px-3 text-sm ${goods.includes(v) ? "border-primary bg-primary/5" : "border-border"}`}
              >
                <input type="checkbox" checked={goods.includes(v)} onChange={() => toggle(v)} className="accent-[hsl(var(--primary))]" />
                {l}
              </label>
            ))}
          </div>
        </fieldset>
        <Field label="Note to them" hint="Optional. Included in the email">
          <Textarea rows={3} maxLength={1000} value={message} onChange={(e) => setMessage(e.target.value)} />
        </Field>
        <div className="flex justify-end gap-2">
          <Button type="button" variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" loading={busy} disabled={!email.trim() || goods.length === 0}>
            Send invitation
          </Button>
        </div>
      </form>
    </Modal>
  );
}
