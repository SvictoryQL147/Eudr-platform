"use client";

import { Check, Copy, Handshake, Pencil, Plus } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";
import { commodityList, EditProfile, InviteCompany, PartnerLine, RelationshipBadge, VerifiedBadge } from "@/components/Connections";
import { ReasonDialog } from "@/components/DdsStatements";
import { Button, Card, CardHeader, Empty, ErrorBox, Loading, Modal, PageHeader, Table, Td } from "@/components/kit";
import { api } from "@/lib/api";
import { Can, useAuth } from "@/lib/auth";
import { date } from "@/lib/format";
import type { IncomingInvitation, OrganizationProfile, Relationship, RelationshipInviteResult } from "@/lib/types";
import { useApi } from "@/lib/useApi";

export default function ConnectionsPage() {
  const { can } = useAuth();
  const profile = useApi<OrganizationProfile>("/api/v1/organization");
  const rels = useApi<Relationship[]>("/api/v1/relationships");
  const incoming = useApi<IncomingInvitation[]>("/api/v1/relationships/incoming");
  const [editing, setEditing] = useState(false);
  const [inviting, setInviting] = useState(false);
  const [sent, setSent] = useState<RelationshipInviteResult | null>(null);
  const [ending, setEnding] = useState<Relationship | null>(null);

  const rows = rels.data ?? [];
  const live = rows.filter((r) => r.status === "active" || r.status === "invited");
  const past = rows.filter((r) => r.status !== "active" && r.status !== "invited");

  return (
    <>
      <PageHeader
        title="Buyers & suppliers"
        subtitle="Companies you trade with on Ala Trace. Connecting links the two companies; it doesn't share farm or shipment records by itself."
        actions={
          <Can perm="organization.manage">
            <Button icon={<Plus className="h-4 w-4" />} onClick={() => setInviting(true)}>
              Connect with a company
            </Button>
          </Can>
        }
      />
      <ErrorBox message={profile.error || rels.error} />

      {incoming.data && incoming.data.length > 0 && (
        <Card className="mb-6 border-primary/40">
          <CardHeader title="Waiting for your answer" subtitle="Invitations sent to your email address" />
          <ul className="divide-y divide-border">
            {incoming.data.map((i) => (
              <li key={i.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-4">
                <div className="min-w-0">
                  <p className="font-medium text-foreground">
                    {i.from_organization.name} wants you as their {i.my_side}
                  </p>
                  <p className="text-sm text-muted-foreground">
                    {commodityList(i.commodities)} · invited by {i.invited_by_name}
                  </p>
                </div>
                <Link href="/invitations" className="text-sm font-medium text-primary hover:underline">
                  Answer
                </Link>
              </li>
            ))}
          </ul>
        </Card>
      )}

      <Card className="mb-6">
        <CardHeader
          title="Your company"
          subtitle="What connected companies see about you"
          action={
            can("organization.manage") && profile.data ? (
              <Button variant="secondary" size="sm" icon={<Pencil className="h-4 w-4" />} onClick={() => setEditing(true)}>
                Edit
              </Button>
            ) : undefined
          }
        />
        {profile.loading || !profile.data ? (
          <Loading rows={1} />
        ) : (
          <dl className="grid gap-4 px-5 pb-5 sm:grid-cols-4">
            <div>
              <dt className="text-xs text-muted-foreground">Name</dt>
              <dd className="font-medium text-foreground">{profile.data.name}</dd>
            </div>
            <div>
              <dt className="text-xs text-muted-foreground">Type</dt>
              <dd className="text-foreground">{profile.data.organization_type_label}</dd>
            </div>
            <div>
              <dt className="text-xs text-muted-foreground">Country</dt>
              <dd className="text-foreground">{profile.data.country_code ?? "Not set"}</dd>
            </div>
            <div>
              <dt className="text-xs text-muted-foreground">Checked by Ala Trace</dt>
              <dd>
                <VerifiedBadge status={profile.data.verification_status} />
              </dd>
            </div>
          </dl>
        )}
      </Card>

      <Card>
        {rels.loading ? (
          <Loading />
        ) : live.length === 0 && past.length === 0 ? (
          <Empty
            icon={<Handshake />}
            title="No connections yet"
            body="Invite the importer you sell to, or a cooperative you buy from. They get an email and accept with their own Ala Trace account."
            action={
              can("organization.manage") ? (
                <Button icon={<Plus className="h-4 w-4" />} onClick={() => setInviting(true)}>
                  Connect with a company
                </Button>
              ) : undefined
            }
          />
        ) : (
          <Table head={["Company", "They are", "Goods", "Since", "Status", ""]}>
            {[...live, ...past].map((r) => (
              <tr key={r.id} className="border-b border-border last:border-0">
                <Td>
                  {r.partner ? (
                    <>
                      <span className="font-medium text-foreground">{r.partner.name}</span>
                      <PartnerLine partner={r.partner} />
                    </>
                  ) : (
                    <>
                      <span className="font-medium text-foreground">{r.invite_email}</span>
                      <span className="block text-xs text-muted-foreground">Not joined yet</span>
                    </>
                  )}
                </Td>
                <Td>{r.my_side === "supplier" ? "Your buyer" : "Your supplier"}</Td>
                <Td>{commodityList(r.commodities)}</Td>
                <Td>{date(r.responded_at || r.created_at)}</Td>
                <Td>
                  <RelationshipBadge status={r.status} />
                  {r.status === "ended" && r.end_reason && <span className="mt-1 block max-w-xs text-xs text-muted-foreground">{r.end_reason}</span>}
                </Td>
                <Td className="text-right">
                  <Can perm="organization.manage">
                    {r.status === "active" && (
                      <Button variant="ghost" size="sm" onClick={() => setEnding(r)}>
                        End
                      </Button>
                    )}
                    {r.status === "invited" && r.invited_by_my_organization && (
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={async () => {
                          try {
                            await api(`/api/v1/relationships/${r.id}/cancel`, { method: "POST" });
                            toast.success("Invitation cancelled");
                          } catch (e) {
                            toast.error(e instanceof Error ? e.message : "Couldn't cancel");
                          }
                        }}
                      >
                        Cancel invitation
                      </Button>
                    )}
                  </Can>
                </Td>
              </tr>
            ))}
          </Table>
        )}
      </Card>

      {editing && profile.data && <EditProfile profile={profile.data} onClose={() => setEditing(false)} />}
      {inviting && (
        <InviteCompany
          onClose={() => setInviting(false)}
          onSent={(r) => {
            setInviting(false);
            if (r.email_sent) toast.success(`Invitation sent to ${r.relationship.invite_email}`);
            else setSent(r);
          }}
        />
      )}
      {sent && <CopyLink result={sent} onClose={() => setSent(null)} />}
      {ending && (
        <ReasonDialog
          title={`End the link with ${ending.partner?.name ?? "this company"}?`}
          description="They'll see that you ended it and your reason in their activity history. You can connect again later with a new invitation."
          action="End link"
          onClose={() => setEnding(null)}
          onConfirm={async (reason) => {
            await api(`/api/v1/relationships/${ending.id}/end`, { body: { reason } });
            setEnding(null);
            toast.success("Link ended");
          }}
        />
      )}
    </>
  );
}

function CopyLink({ result, onClose }: { result: RelationshipInviteResult; onClose: () => void }) {
  const [copied, setCopied] = useState(false);
  return (
    <Modal open onClose={onClose} title="Send them this link" description="Email isn't set up yet, so we couldn't send the invitation. Copy the link and send it yourself. It works once and expires in 14 days.">
      <div className="space-y-4">
        <p className="break-all rounded-lg border border-border bg-muted/40 p-3 font-mono text-xs">{result.invite_url}</p>
        <div className="flex justify-end gap-2">
          <Button
            icon={copied ? <Check className="h-4 w-4" /> : <Copy className="h-4 w-4" />}
            onClick={async () => {
              await navigator.clipboard.writeText(result.invite_url ?? "");
              setCopied(true);
            }}
          >
            {copied ? "Copied" : "Copy link"}
          </Button>
        </div>
      </div>
    </Modal>
  );
}
