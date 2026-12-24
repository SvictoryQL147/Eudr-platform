"use client";

import { Handshake } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { Button, Card, ErrorBox, PageHeader } from "@/components/kit";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Relationship } from "@/lib/types";

function Accept() {
  const token = useSearchParams().get("token") ?? "";
  const router = useRouter();
  const { organization, can } = useAuth();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!token) return <ErrorBox message="This link is missing its invitation code. Open the link from the email again." />;

  return (
    <Card className="max-w-xl p-6">
      <div className="mb-4 flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
        <Handshake className="h-5 w-5" />
      </div>
      <h2 className="text-lg font-semibold text-foreground">Accept for {organization?.name}?</h2>
      <p className="mt-2 text-sm text-muted-foreground">
        This links {organization?.name} with the company that invited you. You&apos;ll see each other&apos;s name, type and country. No farm or
        shipment records are shared by accepting.
      </p>
      <p className="mt-2 text-sm text-muted-foreground">
        Accepting for a different company? Switch to it from the account menu first, or{" "}
        <Link className="font-medium text-primary hover:underline" href={`/register?next=${encodeURIComponent(`/connections/accept?token=${token}`)}`}>
          create an account for it
        </Link>
        .
      </p>
      <ErrorBox message={error} />
      <div className="mt-5 flex gap-2">
        {can("organization.manage") ? (
          <Button
            loading={busy}
            onClick={async () => {
              setBusy(true);
              setError(null);
              try {
                await api<Relationship>("/api/v1/relationships/accept", { body: { token } });
                router.replace("/connections");
              } catch (e) {
                setError(e instanceof Error ? e.message : "Couldn't accept");
              } finally {
                setBusy(false);
              }
            }}
          >
            Accept and connect
          </Button>
        ) : (
          <p className="text-sm text-foreground">Only an admin at {organization?.name} can accept. Forward this link to them.</p>
        )}
      </div>
    </Card>
  );
}

export default function AcceptConnectionPage() {
  return (
    <>
      <PageHeader title="Invitation to connect" back={{ href: "/connections", label: "Buyers & suppliers" }} />
      <Suspense>
        <Accept />
      </Suspense>
    </>
  );
}
