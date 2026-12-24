"use client";

import { track } from "@/lib/analytics";
import { ArrowRight } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useRef, useState } from "react";
import AuthShell from "@/components/AuthShell";
import { GoogleButton, OrDivider, googleEnabled } from "@/components/auth/GoogleButton";
import { MIN_PASSWORD, PasswordInput, PasswordStrength } from "@/components/auth/PasswordInput";
import { Button, ErrorBox, Field, Input } from "@/components/kit";
import { useAuth } from "@/lib/auth";

/** Where to go after signing up: an invitation link passes ?next=. */
function nextPath() {
  const next = typeof window === "undefined" ? null : new URLSearchParams(window.location.search).get("next");
  return next && next.startsWith("/") && !next.startsWith("//") && !next.includes("\\") ? next : "/dashboard";
}

export default function RegisterPage() {
  const { register, google } = useAuth();
  const router = useRouter();
  const [form, setForm] = useState({ organization_name: "", name: "", email: "", password: "" });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [k]: e.target.value });
  // Google's callback is created once, so it reads the company name from a ref.
  const company = useRef("");
  company.current = form.organization_name;

  const onGoogle = useCallback(
    async (credential: string) => {
      setError(null);
      const name = company.current.trim();
      if (name.length < 2) {
        setError("Enter your company name first, then continue with Google.");
        return;
      }
      try {
        await google(credential, name);
        track("sign_up", { method: "google" });
        router.replace(nextPath());
      } catch (err) {
        setError(err instanceof Error ? err.message : "Google sign-up failed");
      }
    },
    [google, router],
  );
  const onGoogleError = useCallback((msg: string) => setError(msg), []);

  return (
    <AuthShell
      title="Create your workspace"
      subtitle="For exporters, aggregators and cooperatives. You'll be the admin and can invite your team."
      footer={
        <>
          Already have an account?{" "}
          <Link href="/login" className="font-medium text-primary hover:underline">
            Sign in
          </Link>
        </>
      }
    >
      <form
        className="space-y-4"
        onSubmit={async (e) => {
          e.preventDefault();
          setBusy(true);
          setError(null);
          try {
            await register(form);
            track("sign_up", { method: "email" });
            router.replace(nextPath());
          } catch (err) {
            setError(err instanceof Error ? err.message : "Couldn't create the account");
            setBusy(false);
          }
        }}
      >
        <ErrorBox message={error} />
        <Field label="Company name" required>
          <Input className="h-10" required autoFocus value={form.organization_name} onChange={set("organization_name")} placeholder="e.g. Ondo Cocoa Exports Ltd" />
        </Field>
        {googleEnabled && (
          <>
            <GoogleButton mode="signup" onCredential={onGoogle} onError={onGoogleError} />
            <OrDivider>or sign up with email</OrDivider>
          </>
        )}
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <Field label="Your name" required>
            <Input className="h-10" required autoComplete="name" value={form.name} onChange={set("name")} />
          </Field>
          <Field label="Work email" required>
            <Input className="h-10" type="email" required autoComplete="email" value={form.email} onChange={set("email")} />
          </Field>
        </div>
        <div>
          <label htmlFor="pw" className="mb-1.5 block text-sm font-medium">
            Password <span className="text-red-600">*</span>
          </label>
          <PasswordInput id="pw" required minLength={MIN_PASSWORD} autoComplete="new-password" value={form.password} onChange={set("password")} />
          <PasswordStrength password={form.password} />
        </div>
        <Button type="submit" className="h-10 w-full" loading={busy}>
          Create workspace <ArrowRight className="h-4 w-4" />
        </Button>
        <p className="text-center text-xs text-muted-foreground">
          Free to start. No card needed. By creating a workspace you agree to the{" "}
          <Link href="/terms" className="underline hover:text-foreground">
            terms of use
          </Link>{" "}
          and{" "}
          <Link href="/privacy" className="underline hover:text-foreground">
            privacy policy
          </Link>
          .
        </p>
      </form>
    </AuthShell>
  );
}
