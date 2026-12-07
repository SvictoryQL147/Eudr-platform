import type { Metadata } from "next";
import { Contact, LegalPage } from "@/components/legal/LegalPage";
import { COMPANY } from "@/lib/company";

export const metadata: Metadata = { alternates: { canonical: "/privacy" }, title: "Privacy policy" };

export default function Privacy() {
  return (
    <LegalPage
      title="Privacy policy"
      intro={
        <p>
          {COMPANY.name} helps exporters prove to their EU buyers where their cocoa, rubber and palm oil came from. That means handling information about
          the people who use Ala Trace and about the farmers who supply them. This policy explains what we hold, why, who sees it and what rights everyone
          has under the Nigeria Data Protection Act 2023.
        </p>
      }
    >
      <section>
        <h2>Who is responsible for what</h2>
        <p>
          <b>Your account.</b> For the people who sign up and use Ala Trace (names, work emails, roles, sign-in records), {COMPANY.name} decides how the
          information is used and is responsible for it.
        </p>
        <p>
          <b>Farmer and supply chain records.</b> The exporter, cooperative or other organisation that uses Ala Trace decides which farmers to register and
          why. For those records the organisation is responsible (the data controller), and {COMPANY.name} processes them on its behalf and only on its
          instructions. Farmers who want to use their rights should contact the company that buys their crop; we help that company respond.
        </p>
      </section>

      <section>
        <h2>What we hold</h2>
        <ul>
          <li>
            <b>Account details:</b> name, work email, role, the company you work for, and, if you sign in with Google, your Google account&apos;s name and email.
          </li>
          <li>
            <b>Farmer details</b> entered by your team: name, phone number, national ID number, community and state, and how and when the farmer agreed to their
            details being recorded.
          </li>
          <li>
            <b>Farm records:</b> farm boundaries (GPS coordinates), GPS tracks of boundary walks, harvest and collection quantities, and documents uploaded as
            evidence, such as ID cards or land letters.
          </li>
          <li>
            <b>Shipment records:</b> batches, shipments, risk assessments, declarations and buyer links.
          </li>
          <li>
            <b>Activity history:</b> who changed what and when, sign-ins and the IP address they came from, kept as an audit trail.
          </li>
        </ul>
      </section>

      <section>
        <h2>Why we use it, and on what basis</h2>
        <ul>
          <li>
            <b>To run the service you signed up for</b> (contract): your account, your team&apos;s records, readiness checks and evidence packs.
          </li>
          <li>
            <b>To meet legal duties</b> (legal obligation): EU Deforestation Regulation (EU) 2023/1115 requires operators to keep due diligence records,
            including plot geolocation, for five years, and our customers rely on us to keep them.
          </li>
          <li>
            <b>With the farmer&apos;s consent</b>: field agents read a short explanation to each farmer and record how they agreed before their details are
            collected and shared with buyers.
          </li>
          <li>
            <b>To keep the service secure</b> (legitimate interest): rate limits, sign-in protection, the audit trail and error monitoring.
          </li>
        </ul>
        <p>We don&apos;t sell personal data, show advertising, or use farmer data for anything other than the traceability our customers ask for.</p>
      </section>

      <section>
        <h2>Who sees it</h2>
        <ul>
          <li>
            <b>Your organisation&apos;s team</b>, according to their role. Field agents see only the last four digits of a farmer&apos;s ID number after entering it.
          </li>
          <li>
            <b>EU buyers you choose to share with.</b> A buyer link shows a declared shipment&apos;s evidence pack (farm names, plot coordinates, quantities and the
            producer names the EU system requires) to the person you send it to, until you revoke it or it expires. Buyers file part of it in the EU
            Information System, as the regulation requires.
          </li>
          <li>
            <b>Service providers</b> who run parts of Ala Trace for us under contract: hosting (Vercel), the database (Neon), file storage (Cloudflare R2),
            email delivery (Resend), sign-in with Google (Google), and error monitoring where enabled (Sentry). Plot coordinates, without names, are sent to
            Whisp, the deforestation screening service of the UN Food and Agriculture Organization and partners.
          </li>
          <li>
            <b>Authorities</b>, where the law requires it, such as an EU competent authority checking a declaration.
          </li>
        </ul>
        <p>
          Some of these providers store or process data outside Nigeria, including in the EU and the United States. We use providers that offer contractual
          protections for personal data, as the Act requires for transfers abroad.
        </p>
      </section>

      <section>
        <h2>How long we keep it</h2>
        <ul>
          <li>Evidence behind a declared shipment, including its plot coordinates: at least five years from the declaration, as the EUDR requires.</li>
          <li>Account details: while the account is open, then deleted within 90 days of the organisation closing it, apart from the audit trail.</li>
          <li>Audit trail: for as long as the records it describes, because it is the proof of who did what.</li>
          <li>Farmer records not linked to any declared shipment: until the organisation deletes them or closes its account.</li>
        </ul>
      </section>

      <section>
        <h2>Everyone&apos;s rights</h2>
        <p>Under the Nigeria Data Protection Act 2023, anyone whose information we hold can ask to:</p>
        <ul>
          <li>see the information held about them and get a copy, including in a file they can take elsewhere</li>
          <li>correct anything that is wrong</li>
          <li>have their personal details removed</li>
          <li>withdraw consent, or object to how their information is used</li>
        </ul>
        <p>
          Ala Trace has tools for this: an organisation&apos;s admin can download everything held on a farmer, record that consent was withdrawn, or remove a
          farmer&apos;s name, phone number and ID number. Where the farm records behind a declared shipment must be kept for five years, we keep the farm boundary
          and quantities but remove what identifies the person.
        </p>
        <p>
          To use these rights, contact the organisation you deal with, or us at <Contact />. We reply within 30 days. If you&apos;re not satisfied, you can
          complain to the Nigeria Data Protection Commission (ndpc.gov.ng).
        </p>
      </section>

      <section>
        <h2>Security</h2>
        <p>
          Connections are encrypted. Passwords are stored only as secure hashes. Every organisation&apos;s records are kept separate, every change is logged, and
          declarations and risk assessments can&apos;t be altered once signed. If a breach puts people&apos;s rights at risk, we tell the affected organisations
          promptly so they can meet the 72-hour duty to notify the Nigeria Data Protection Commission, and we help them tell the people affected.
        </p>
      </section>

      <section id="cookies">
        <h2>Cookies and analytics</h2>
        <p>
          Ala Trace uses one essential cookie to keep you signed in. Maps load tiles from OpenStreetMap, CARTO and Esri, which see your device&apos;s IP
          address when they send map images.
        </p>
        <p>
          On our public pages only (the home page, sign-in, sign-up, privacy and terms), we use Google Analytics if you choose to allow it. It tells us
          which pages and adverts lead people to sign up, and is linked to our Google Ads account to measure our adverts. It sets cookies and Google
          receives your IP address and browser details. It is never loaded inside the app, the field kit or buyer links, so no farmer, farm or
          shipment data reaches Google. You can change your choice at any time by clearing this site&apos;s data in your browser.
        </p>
      </section>

      <section>
        <h2>Changes</h2>
        <p>If we change this policy in a way that matters, we&apos;ll tell account admins by email before it takes effect.</p>
      </section>
    </LegalPage>
  );
}
