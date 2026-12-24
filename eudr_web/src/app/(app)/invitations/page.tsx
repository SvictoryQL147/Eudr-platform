"use client";

import { Bell } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { commodityList, PartnerLine, VerifiedBadge } from "@/components/Connections";
import { Button, Card, CardHeader, Empty, ErrorBox, Loading, PageHeader } from "@/components/kit";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { date } from "@/lib/format";
import type { IncomingInvitation, MembershipInvitation } from "@/lib/types";
import { useApi } from "@/lib/useApi";

export default function InvitationsPage() {
  const { organization, can, switchOrganization } = useAuth();
  const team = useApi<MembershipInvitation[]>("/api/v1/auth/invitations");
  const links = useApi<IncomingInvitation[]>("/api/v1/relationships/incoming");
  const [busy, setBusy] = useState<string | null>(null);

  async function run(key: string, fn: () => Promise<unknown>, done: string) {
    setBusy(key);
    try {
      await fn();
      toast.success(done);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Something went wrong");
    } finally {
      setBusy(null);
    }
  }

  const empty = !team.loading && !links.loading && (team.data?.length ?? 0) === 0 && (links.data?.length ?? 0) === 0;

  return (
    <>
      <PageHeader title="Invitations" subtitle="Teams that want you to join, and companies that want to connect with yours." />
      <ErrorBox message={team.error || links.error} />
      {team.loading || links.loading ? (
        <Card>
          <Loading rows={2} />
        </Card>
      ) : empty ? (
        <Card>
          <Empty icon={<Bell />} title="No invitations waiting" body="When a team adds you or a company invites yours to connect, it shows up here." />
        </Card>
      ) : (
        <div className="space-y-6">
          {(team.data?.length ?? 0) > 0 && (
            <Card>
              <CardHeader title="Join a team" subtitle="You keep your own account and switch between companies from the account menu" />
              <ul className="divide-y divide-border">
                {team.data!.map((i) => (
                  <li key={i.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-4">
                    <div>
                      <p className="font-medium text-foreground">{i.organization_name}</p>
                      <p className="text-sm text-muted-foreground">
                        As {i.role_label} · invited {date(i.created_at)}
                      </p>
                    </div>
                    <div className="flex gap-2">
                      <Button
                        variant="secondary"
                        size="sm"
                        disabled={busy !== null}
                        onClick={() => run(i.id, () => api(`/api/v1/auth/invitations/${i.id}/decline`, { method: "POST" }), "Invitation declined")}
                      >
                        Decline
                      </Button>
                      <Button
                        size="sm"
                        loading={busy === i.id}
                        disabled={busy !== null}
                        onClick={() =>
                          run(
                            i.id,
                            async () => {
                              await api(`/api/v1/auth/invitations/${i.id}/accept`, { method: "POST" });
                              await switchOrganization(i.organization_id);
                            },
                            `You joined ${i.organization_name}`,
                          )
                        }
                      >
                        Join and switch
                      </Button>
                    </div>
                  </li>
                ))}
              </ul>
            </Card>
          )}
          {(links.data?.length ?? 0) > 0 && (
            <Card>
              <CardHeader
                title="Connect your company"
                subtitle={`Accepting links ${organization?.name} with them. No farm or shipment records are shared by accepting.`}
              />
              <ul className="divide-y divide-border">
                {links.data!.map((i) => (
                  <li key={i.id} className="flex flex-wrap items-start justify-between gap-3 px-5 py-4">
                    <div className="min-w-0 max-w-xl">
                      <p className="font-medium text-foreground">
                        {i.from_organization.name} <span className="font-normal text-muted-foreground">wants you as their {i.my_side}</span>
                      </p>
                      <PartnerLine partner={i.from_organization} />
                      <div className="mt-1 flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
                        <span>{commodityList(i.commodities)}</span>
                        <VerifiedBadge status={i.from_organization.verification_status} />
                      </div>
                      {i.message && <p className="mt-2 border-l-2 border-primary/40 pl-3 text-sm text-foreground">{i.message}</p>}
                      <p className="mt-1 text-xs text-muted-foreground">
                        From {i.invited_by_name} · expires {date(i.expires_at)}
                      </p>
                    </div>
                    <div className="flex gap-2">
                      <Button
                        variant="secondary"
                        size="sm"
                        disabled={busy !== null}
                        onClick={() => run(i.id, () => api(`/api/v1/relationships/${i.id}/decline`, { method: "POST" }), "Invitation declined")}
                      >
                        Decline
                      </Button>
                      {can("organization.manage") ? (
                        <Button
                          size="sm"
                          loading={busy === i.id}
                          disabled={busy !== null}
                          onClick={() => run(i.id, () => api(`/api/v1/relationships/${i.id}/accept`, { method: "POST" }), `Connected with ${i.from_organization.name}`)}
                        >
                          Accept for {organization?.name}
                        </Button>
                      ) : (
                        <span className="self-center text-xs text-muted-foreground">Only an admin can accept</span>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            </Card>
          )}
        </div>
      )}
    </>
  );
}
