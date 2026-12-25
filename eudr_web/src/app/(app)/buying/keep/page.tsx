"use client";

import { Handshake } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { Button, Card, ErrorBox, PageHeader } from "@/components/kit";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { BuyerShipment } from "@/lib/types";

function Keep() {
  const token = useSearchParams().get("token") ?? "";
  const router = useRouter();
  const { organization, can } = useAuth();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  if (!token) return <ErrorBox message="This link is missing its code. Open the supplier's link again and choose Keep this supplier." />;
  return (
    <Card className="max-w-xl p-6">
      <div className="mb-4 flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
        <Handshake className="h-5 w-5" />
      </div>
      <h2 className="text-lg font-semibold text-foreground">Keep this supplier in {organization?.name}?</h2>
      <p className="mt-2 text-sm text-muted-foreground">
        The shipment from the link is added to your Buying page, and your companies are connected. The supplier sees that you did, and future
        shipments they share appear in the same place. Either side can end the connection.
      </p>
      <p className="mt-2 text-sm text-muted-foreground">
        Keeping it for a different company? Switch from the account menu first, or{" "}
        <Link className="font-medium text-primary hover:underline" href={`/register?next=${encodeURIComponent(`/buying/keep?token=${token}`)}`}>
          create an account for it
        </Link>
        .
      </p>
      <ErrorBox message={error} />
      <div className="mt-5">
        {can("organization.manage") ? (
          <Button
            loading={busy}
            onClick={async () => {
              setBusy(true);
              setError(null);
              try {
                const s = await api<BuyerShipment>("/api/v1/buyer/keep", { body: { token } });
                router.replace(`/buying/${s.grant_id}`);
              } catch (e) {
                setError(e instanceof Error ? e.message : "Couldn't keep this supplier");
                setBusy(false);
              }
            }}
          >
            Keep supplier
          </Button>
        ) : (
          <p className="text-sm text-foreground">Only an admin at {organization?.name} can do this. Forward the link to them.</p>
        )}
      </div>
    </Card>
  );
}

export default function KeepSupplierPage() {
  return (
    <>
      <PageHeader title="Keep this supplier" back={{ href: "/buying", label: "Buying" }} />
      <Suspense>
        <Keep />
      </Suspense>
    </>
  );
}
