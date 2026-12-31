import type { Metadata } from "next";
import Link from "next/link";
import { CheckCircle2, ShieldCheck } from "lucide-react";
import { SITE_NAME } from "@/lib/constants";

export const metadata: Metadata = {
  title: "About & Methodology",
  description: `Learn how ${SITE_NAME} supports Indian NGOs with verified CSR funding, grant intelligence, and human-reviewed announcements.`,
};

export default function AboutPage() {
  return (
    <div className="bg-surface-muted/60 py-12 sm:py-16">
      <div className="mx-auto max-w-4xl px-4 sm:px-6 lg:px-8">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-10">
          <div className="mb-3 inline-flex items-center gap-1.5 rounded-full bg-teal-50 px-3 py-1 text-xs font-semibold text-teal-800">
            <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
            Institutional Methodology
          </div>
          <h1 className="text-3xl font-bold tracking-tight text-navy-900">
            About {SITE_NAME}
          </h1>
          <p className="mt-4 text-base leading-relaxed text-slate-600">
            {SITE_NAME} is a CSR and grant opportunity intelligence platform
            built for <strong>Rebuild India Foundation</strong> to serve Indian
            NGOs, nonprofit organisations, social enterprises, and development
            practitioners. It brings together publicly announced funding calls,
            government schemes, fellowships, and foundation grants into one
            structured, searchable workspace.
          </p>

          <h2 className="mt-8 text-xl font-semibold text-navy-900">
            How Opportunities Are Collected, Reviewed &amp; Published
          </h2>
          <ol className="mt-4 list-decimal space-y-2.5 pl-5 text-sm text-slate-700">
            <li>
              <strong>Official Source Monitoring:</strong> Registered
              government, ministry, statutory board, CSR, and foundation pages
              are checked while respecting robots.txt, rate limits, and
              SSRF/redirect protections.
            </li>
            <li>
              <strong>AI-Assisted Extraction &amp; Freshness Checks:</strong>{" "}
              Publicly accessible announcements and linked official PDFs are
              parsed to extract titles, funding amounts, eligibility, financial
              years, deadlines, and official application URLs.
            </li>
            <li>
              <strong>Mandatory Human Verification:</strong> Discovered items
              are staged as pending verification. Authorised administrators
              inspect the original source and must explicitly approve an
              opportunity before it can be published.
            </li>
            <li>
              <strong>NGO Matching &amp; Tracking:</strong> Verified NGO
              accounts can match published opportunities against their sector,
              geography, experience, and certification profile, save calls, and
              track application stages.
            </li>
          </ol>

          <h2 className="mt-8 text-xl font-semibold text-navy-900">
            Our Data Integrity Principles
          </h2>
          <ul className="mt-4 space-y-3 text-sm text-slate-700">
            {[
              "Zero fabricated opportunities, deadlines, funding amounts, or statistics.",
              'Unknown fields remain explicitly marked as "Not specified" rather than guessed.',
              "Every published listing links back to its official source announcement.",
              "Approval and publication are strictly separated; nothing auto-publishes.",
              "LinkedIn integration, once approved, will read posts only from Rebuild India Foundation's own Company Page.",
            ].map((item) => (
              <li key={item} className="flex items-start gap-2.5">
                <CheckCircle2
                  className="mt-0.5 h-4 w-4 shrink-0 text-forest-600"
                  aria-hidden="true"
                />
                <span>{item}</span>
              </li>
            ))}
          </ul>

          <p className="mt-6 text-xs text-slate-500">
            Note: Legal entity registration numbers, registered address, and an
            official public support email address are pending confirmation by
            Rebuild India Foundation before public launch.
          </p>

          <div className="mt-8 flex flex-wrap gap-3 border-t border-slate-200 pt-6">
            <Link
              href="/opportunities"
              className="rounded-lg bg-navy-900 px-5 py-2.5 text-sm font-semibold text-white hover:bg-navy-800"
            >
              Explore Opportunities
            </Link>
            <Link
              href="/contact"
              className="rounded-lg border border-slate-300 bg-white px-5 py-2.5 text-sm font-semibold text-navy-900 hover:bg-slate-50"
            >
              Contact Us
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
