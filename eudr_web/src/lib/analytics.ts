/* Google Analytics (GA4), linked to Google Ads.
   Privacy first: nothing loads until the visitor says yes on the cookie
   banner, and it only ever runs on the public pages (landing, privacy,
   terms, sign-in, sign-up). Farmer, farm and shipment pages are never
   tracked, so no farm or personal data reaches Google. */

export const GA_ID = process.env.NEXT_PUBLIC_GA_MEASUREMENT_ID || "";

/** Pages where analytics may run. Everything else (the app, the field kit, buyer links) never loads it. */
export const TRACKED_PATHS = ["/", "/how-it-works", "/buyers", "/crops", "/about", "/check", "/privacy", "/terms", "/login", "/register", "/forgot-password"];
export const isTrackedPath = (p: string) => TRACKED_PATHS.includes(p);

const KEY = "ala-cookie-choice";
export type Choice = "accepted" | "declined";

export function getChoice(): Choice | null {
  try {
    const v = localStorage.getItem(KEY);
    return v === "accepted" || v === "declined" ? v : null;
  } catch {
    return null;
  }
}

export function setChoice(c: Choice) {
  try {
    localStorage.setItem(KEY, c);
  } catch {
    /* private mode: ask again next visit */
  }
  window.dispatchEvent(new CustomEvent("ala-cookie-choice", { detail: c }));
}

type Gtag = (...args: unknown[]) => void;

/** Send a GA4 event, e.g. track("sign_up", { method: "google" }). Does nothing without consent or an ID. */
export function track(event: string, params: Record<string, unknown> = {}) {
  if (typeof window === "undefined") return;
  const g = (window as unknown as { gtag?: Gtag }).gtag;
  if (GA_ID && g && getChoice() === "accepted") g("event", event, params);
}
