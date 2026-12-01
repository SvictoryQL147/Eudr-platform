"use client";

import { ArrowRight } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";
import AuthShell from "@/components/AuthShell";
import { GoogleButton, OrDivider } from "@/components/auth/GoogleButton";
import { PasswordInput } from "@/components/auth/PasswordInput";
import { Button, ErrorBox, Field, Input } from "@/components/kit";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";

// Only same-site paths. Browsers treat "/\\evil.com" like "//evil.com", so
// backslashes are refused too; otherwise a link could send someone who just
// signed in to another website.
function safeNext(next: string | null) {
  return next && next.startsWith("/") && !next.startsWith("//") && !next.includes("\\") ? next : "/dashboard";
}

function LoginForm() {
  const { login, google, user, loading } = useAuth();
  const router = useRouter();
  const params = useSearchParams();
  const next = safeNext(params.get("next"));
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(params.get("expired") ? "Your session ended. Sign in again to continue." : null);
  const [busy, setBusy] = useState(false);
  const reset = params.get("reset") === "1";

  useEffect(() => {
    if (!loading && user) router.replace(next);
  }, [loading, user, router, next]);

  const onGoogle = useCallback(
    async (credential: string) => {
      setError(null);
      try {
        await google(credential);
        router.replace(next);
      } catch (err) {
        if (err instanceof ApiError && err.status === 404 && err.message === "no_account") {
          setError("There's no Ala Trace account for that Google email yet. Create a company account below, or ask your admin to invite you.");
        } else {
          setError(err instanceof Error ? err.message : "Google sign-in failed");
        }
      }
    },
    [google, router, next],
  );
  const onGoogleError = useCallback((msg: string) => setError(msg), []);

  return (
    <div className="space-y-5">
      <GoogleButton mode="signin" onCredential={onGoogle} onError={onGoogleError} />
      <OrDivider>or sign in with email</OrDivider>
    <form
      className="space-y-5"
      onSubmit={async (e) => {
        e.preventDefault();
        setBusy(true);
        setError(null);
        try {
          await login(email, password);
          router.replace(next);
        } catch (err) {
          setError(err instanceof Error ? err.message : "Sign-in failed");
          setBusy(false);
        }
      }}
    >
      {reset && !error && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2.5 text-sm text-emerald-800">Password updated. Sign in with your new password.</div>
      )}
      <ErrorBox message={error} />
      <Field label="Work email">
        <Input type="email" className="h-10" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@company.com" />
      </Field>
      <div>
        <div className="mb-1.5 flex items-center justify-between">
          <label htmlFor="password" className="text-sm font-medium">
            Password
          </label>
          <Link href={`/forgot-password${email ? `?email=${encodeURIComponent(email)}` : ""}`} className="text-sm font-medium text-primary hover:underline">
            Forgot password?
          </Link>
        </div>
        <PasswordInput id="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
      </div>
      <Button type="submit" className="h-10 w-full" loading={busy}>
        Sign in <ArrowRight className="h-4 w-4" />
      </Button>
    </form>
    </div>
  );
}

export default function LoginPage() {
  return (
    <AuthShell
      title="Welcome back"
      subtitle="Sign in to your organization's workspace."
      footer={
        <>
          New to Ala Trace?{" "}
          <Link href="/register" className="font-medium text-primary hover:underline">
            Create a company account
          </Link>
        </>
      }
    >
      <Suspense>
        <LoginForm />
      </Suspense>
    </AuthShell>
  );
}
