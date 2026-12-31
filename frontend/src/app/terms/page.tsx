import type { Metadata } from "next";
import Link from "next/link";
import { SITE_NAME } from "@/lib/constants";

export const metadata: Metadata = {
  title: "Terms of Use",
  description: `Terms of use governing access to ${SITE_NAME}.`,
};

export default function TermsPage() {
  return (
    <div className="bg-surface-muted/60 py-12 sm:py-16">
      <div className="mx-auto max-w-4xl px-4 sm:px-6 lg:px-8">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-10">
          <h1 className="text-3xl font-bold tracking-tight text-navy-900">
            Terms of Use
          </h1>
          <p className="mt-2 text-xs font-medium text-slate-500">
            Draft prepared for Rebuild India Foundation legal review prior to
            public submission (including LinkedIn Developer App review).
          </p>

          <div className="mt-6 space-y-5 text-sm leading-relaxed text-slate-700">
            <section className="space-y-2">
              <h2 className="pt-1 text-base font-semibold text-navy-900">
                1. Platform Purpose &amp; Permitted Usage
              </h2>
              <p>
                {SITE_NAME}, operated by Rebuild India Foundation, provides an
                informational directory and workspace for discovering publicly
                announced CSR funding opportunities, NGO grants, government
                schemes, fellowships, and statutory notices in India. You may
                use the platform only for lawful research, nonprofit funding
                discovery, and authorised administration.
              </p>
            </section>

            <section className="space-y-2">
              <h2 className="pt-1 text-base font-semibold text-navy-900">
                2. NGO &amp; Administrator Responsibilities
              </h2>
              <ul className="list-disc space-y-1.5 pl-5">
                <li>
                  NGO users must provide accurate organisation details and keep
                  profile and registration information up to date.
                </li>
                <li>
                  Administrators must review discovered funding announcements
                  against official sources before approving or publishing them
                  and handle any submitted NGO records confidentially.
                </li>
                <li>
                  Misuse, unauthorised access attempts, automated abuse, or
                  submission of malicious files is strictly prohibited.
                </li>
              </ul>
            </section>

            <section className="space-y-2">
              <h2 className="pt-1 text-base font-semibold text-navy-900">
                3. Account Security
              </h2>
              <p>
                Users are responsible for safeguarding their login credentials
                and notifying us promptly via the{" "}
                <Link
                  href="/contact"
                  className="font-medium text-teal-700 hover:underline"
                >
                  Contact page
                </Link>{" "}
                if unauthorised access is suspected. Email verification is
                required before accessing restricted NGO funding workspace
                features.
              </p>
            </section>

            <section className="space-y-2">
              <h2 className="pt-1 text-base font-semibold text-navy-900">
                4. Document Submission &amp; Review
              </h2>
              <p>
                Where private document storage is enabled, NGOs may upload only
                authentic registration certificates (12A, 80G, CSR-1, FCRA) that
                they are authorised to submit. Submitting a document does not
                guarantee verification or funding eligibility. Production object
                storage and automated antivirus scanning are not currently
                active.
              </p>
            </section>

            <section className="space-y-2">
              <h2 className="pt-1 text-base font-semibold text-navy-900">
                5. Accuracy &amp; Verification of Funding Opportunities
              </h2>
              <p>
                Every published opportunity links back to its original official
                source. However, funding terms, eligibility criteria, grant
                amounts, and deadlines may change without notice. Applicants
                must always verify final details directly on the funder&apos;s
                official website before applying.
              </p>
            </section>

            <section className="space-y-2">
              <h2 className="pt-1 text-base font-semibold text-navy-900">
                6. Intellectual Property &amp; Third-Party Content
              </h2>
              <p>
                Third-party funding announcements, logos, guidelines, PDFs, and
                linked websites remain the property of their respective
                organisations and publishers. Linking to or summarising a
                publicly available call does not imply endorsement, affiliation,
                or guarantee of funding.
              </p>
            </section>

            <section className="space-y-2">
              <h2 className="pt-1 text-base font-semibold text-navy-900">
                7. Service Limitations &amp; Liability
              </h2>
              <p>
                {SITE_NAME} is provided on an &ldquo;as is&rdquo; and &ldquo;as
                available&rdquo; basis. While we apply security and data-quality
                controls, we do not warrant uninterrupted availability, absolute
                completeness, or grant approval outcomes. Final governing law,
                indemnification, and liability provisions must be confirmed by
                Rebuild India Foundation&apos;s legal counsel prior to public
                launch.
              </p>
            </section>
          </div>
        </div>
      </div>
    </div>
  );
}
