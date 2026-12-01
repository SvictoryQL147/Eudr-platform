/** Company details used on the legal pages, letterhead-style footers and
 *  emails. Set them on Vercel once CAC registration is complete; until then
 *  the pages fall back to wording that stays true. */
export const COMPANY = {
  name: process.env.NEXT_PUBLIC_COMPANY_NAME || "Ala Trace",
  rc: process.env.NEXT_PUBLIC_COMPANY_RC || null,
  address: process.env.NEXT_PUBLIC_COMPANY_ADDRESS || null,
  email: process.env.NEXT_PUBLIC_CONTACT_EMAIL || null,
};

export const LEGAL_UPDATED = "30 November 2026";
