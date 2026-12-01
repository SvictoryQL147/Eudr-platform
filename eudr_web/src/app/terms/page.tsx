import type { Metadata } from "next";
import Link from "next/link";
import { Contact, LegalPage } from "@/components/legal/LegalPage";
import { COMPANY } from "@/lib/company";

export const metadata: Metadata = { alternates: { canonical: "/terms" }, title: "Terms of use" };

export default function Terms() {
  return (
    <LegalPage
      title="Terms of use"
      intro={
        <p>
          These terms apply when an organisation creates an Ala Trace account and when its team uses it. By creating an account, you agree to them on behalf of
          your organisation. If you have a separate signed agreement with {COMPANY.name}, that agreement takes priority.
        </p>
      }
    >
      <section>
        <h2>What Ala Trace does, and what it doesn&apos;t</h2>
        <p>
          Ala Trace helps you collect, check and present evidence that your commodities meet the EU Deforestation Regulation: farm boundaries, boundary walks,
          deforestation screening, traceability from farm to shipment, risk assessments and evidence packs for your buyers.
        </p>
        <p>
          Ala Trace is a tool, not legal advice. Readiness scores, screening results and the EU plot file check help you find problems, but your organisation
          and your buyers remain responsible for the due diligence the regulation requires and for what is declared to the authorities. Satellite screening
          has limits, and a passing check is not a guarantee that a shipment will be accepted.
        </p>
      </section>

      <section>
        <h2>Your responsibilities</h2>
        <ul>
          <li>Enter information that is accurate to the best of your knowledge, and correct it when you learn it is wrong.</li>
          <li>Have a lawful basis for the farmer data you enter, record farmers&apos; consent where you rely on it, and answer farmers&apos; requests about their data.</li>
          <li>Keep sign-in details secret, give team members only the role they need, and remove people who leave.</li>
          <li>Share buyer links only with the people they are meant for.</li>
          <li>Don&apos;t upload anything unlawful, use Ala Trace to mislead buyers or authorities, try to break its security, or access other organisations&apos; data.</li>
        </ul>
      </section>

      <section>
        <h2>Your data</h2>
        <p>
          Your organisation owns the records it puts into Ala Trace. We use them only to provide the service, as described in our{" "}
          <Link href="/privacy" className="underline">
            privacy policy
          </Link>
          . You can export your records at any time. If you close your account, we keep what the law requires us to keep (such as evidence behind declared
          shipments, for five years) and delete the rest within 90 days.
        </p>
      </section>

      <section>
        <h2>Fees</h2>
        <p>
          Plans and prices are agreed when you subscribe, in Naira, and are payable in advance unless agreed otherwise. Prices may be reviewed once a year with at
          least 30 days&apos; notice. Unpaid accounts may be limited to read-only access after a reminder, and your records stay available to export.
        </p>
      </section>

      <section>
        <h2>Availability and changes</h2>
        <p>
          We work to keep Ala Trace available and your records safe, but we can&apos;t promise it will never be interrupted. We may improve or change features; if
          we remove something you rely on, we&apos;ll give reasonable notice.
        </p>
      </section>

      <section>
        <h2>Liability</h2>
        <p>
          To the extent the law allows, {COMPANY.name} is not liable for indirect losses, such as lost sales or a rejected shipment, and our total liability in any
          year is limited to the fees you paid us in that year. Nothing in these terms limits liability that can&apos;t be limited by law.
        </p>
      </section>

      <section>
        <h2>Ending the agreement</h2>
        <p>
          You can close your account at any time. We may suspend or close an account that breaks these terms, after a warning unless the breach is serious.
        </p>
      </section>

      <section>
        <h2>Law and disputes</h2>
        <p>
          These terms are governed by the laws of the Federal Republic of Nigeria. If a dispute arises, we&apos;ll first try to settle it by talking; if that
          fails, the courts of Lagos State have jurisdiction.
        </p>
        <p>
          Questions about these terms: <Contact />.
        </p>
      </section>
    </LegalPage>
  );
}
