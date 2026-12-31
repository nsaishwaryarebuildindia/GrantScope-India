import type { Metadata } from "next";
import { SITE_NAME } from "@/lib/constants";

export const metadata: Metadata = {
  title: "Terms of Use",
  description: `Terms of use for ${SITE_NAME}.`,
};

export default function TermsPage() {
  return (
    <div className="bg-surface-muted/60 py-12 sm:py-16">
      <div className="mx-auto max-w-4xl px-4 sm:px-6 lg:px-8">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-10">
          <h1 className="text-3xl font-bold tracking-tight text-navy-900">
            Terms of Use
          </h1>
          <div className="mt-6 space-y-4 text-sm leading-relaxed text-slate-700">
            <p>
              {SITE_NAME} provides an informational directory of publicly
              announced CSR funding opportunities, NGO grants, government
              schemes, and statutory board notices in India.
            </p>
            <h2 className="pt-2 text-base font-semibold text-navy-900">
              Verification Responsibility
            </h2>
            <p>
              While we strive for accuracy and attribute every listing to its
              original official source, funding terms, eligibility conditions,
              and deadlines may change without notice. Applicants must always
              verify details directly on the funder&apos;s official website.
            </p>
            <h2 className="pt-2 text-base font-semibold text-navy-900">
              No Guarantee of Funding
            </h2>
            <p>
              Listing an opportunity on {SITE_NAME} does not constitute an
              endorsement or guarantee of grant approval.
            </p>
            <h2 className="pt-2 text-base font-semibold text-navy-900">
              Note
            </h2>
            <p className="text-slate-600">
              These terms are a foundational template and should be reviewed by
              legal counsel before production launch.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
