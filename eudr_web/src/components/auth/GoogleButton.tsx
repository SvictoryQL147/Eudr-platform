"use client";

import { useEffect, useRef, useState } from "react";

/* "Continue with Google" via Google Identity Services. Google renders its own
   button (its brand rules require that) and hands back a signed ID token,
   which the API verifies. Hidden when NEXT_PUBLIC_GOOGLE_CLIENT_ID is unset. */

const CLIENT_ID = process.env.NEXT_PUBLIC_GOOGLE_CLIENT_ID;
const SRC = "https://accounts.google.com/gsi/client";

type GoogleId = {
  initialize: (o: { client_id: string; callback: (r: { credential: string }) => void; ux_mode?: string; context?: string }) => void;
  renderButton: (el: HTMLElement, o: Record<string, unknown>) => void;
};
declare global {
  interface Window {
    google?: { accounts: { id: GoogleId } };
  }
}

let loading: Promise<void> | null = null;
function loadScript() {
  if (window.google?.accounts?.id) return Promise.resolve();
  loading ??= new Promise<void>((resolve, reject) => {
    const s = document.createElement("script");
    s.src = SRC;
    s.async = true;
    s.onload = () => resolve();
    s.onerror = () => {
      loading = null;
      reject(new Error("Couldn't load Google sign-in"));
    };
    document.head.appendChild(s);
  });
  return loading;
}

export const googleEnabled = Boolean(CLIENT_ID);

export function GoogleButton({ mode, onCredential, onError }: { mode: "signin" | "signup"; onCredential: (credential: string) => void; onError: (msg: string) => void }) {
  const box = useRef<HTMLDivElement>(null);
  const handler = useRef(onCredential);
  handler.current = onCredential;
  const [ready, setReady] = useState(false);

  useEffect(() => {
    if (!CLIENT_ID) return;
    let cancelled = false;
    loadScript()
      .then(() => {
        if (cancelled || !box.current || !window.google) return;
        window.google.accounts.id.initialize({
          client_id: CLIENT_ID,
          callback: (r) => handler.current(r.credential),
          context: mode === "signup" ? "signup" : "signin",
        });
        window.google.accounts.id.renderButton(box.current, {
          theme: "filled_black",
          size: "large",
          shape: "rectangular",
          text: mode === "signup" ? "signup_with" : "continue_with",
          logo_alignment: "center",
          width: Math.min(400, box.current.clientWidth || 400),
        });
        setReady(true);
      })
      .catch((e: Error) => onError(e.message));
    return () => {
      cancelled = true;
    };
  }, [mode, onError]);

  if (!CLIENT_ID) return null;
  return (
    <div className="flex min-h-[44px] w-full justify-center">
      <div ref={box} className="w-full max-w-[400px]" />
      {!ready && <span className="sr-only">Loading Google sign-in</span>}
    </div>
  );
}

export function OrDivider({ children }: { children: React.ReactNode }) {
  if (!CLIENT_ID) return null;
  return (
    <div className="flex items-center gap-3 text-xs text-muted-foreground">
      <span className="h-px flex-1 bg-border" />
      {children}
      <span className="h-px flex-1 bg-border" />
    </div>
  );
}
