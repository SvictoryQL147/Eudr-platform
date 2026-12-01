import type { ConsentMethod, Farmer } from "./types";

/** How a farmer can agree to their data being collected and shared. Same keys as the API. */
export const CONSENT_METHODS: { value: ConsentMethod; label: string }[] = [
  { value: "signed_form", label: "Signed consent form" },
  { value: "thumbprint", label: "Thumbprint on consent form" },
  { value: "verbal_recorded", label: "Verbal consent, recorded" },
  { value: "digital", label: "Agreed on a phone or tablet" },
];

export const consentLabel = (m: string | null | undefined) => CONSENT_METHODS.find((c) => c.value === m)?.label ?? m ?? "";

export type ConsentState = "given" | "withdrawn" | "missing" | "removed";

export function consentState(f: Pick<Farmer, "consent_given_at" | "consent_withdrawn_at" | "anonymised_at">): ConsentState {
  if (f.anonymised_at) return "removed";
  if (f.consent_given_at && !f.consent_withdrawn_at) return "given";
  if (f.consent_withdrawn_at) return "withdrawn";
  return "missing";
}

/** What the agent reads out (or shows) to the farmer before recording consent. */
export const CONSENT_SCRIPT =
  "We will record your name, phone number, ID number, your farm's boundary and how much cocoa you sell. " +
  "We share this with the companies that buy your cocoa so they can prove it did not come from cleared forest, " +
  "as EU law requires. You can ask to see this information or ask us to remove your personal details at any time.";
