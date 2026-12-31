import type { Metadata } from "next";
import Link from "next/link";
import { CheckCircle2, ShieldCheck } from "lucide-react";
import { SITE_NAME } from "@/lib/constants";

export const metadata: Metadata = {
  title: "About & Methodology",
  description: `Learn how ${SITE_NAME} aggregates and verifies CSR funding, NGO grants, and government schemes in India.`,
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
            {SITE_NAME} is an AI-assisted CSR and grant opportunity intelligence
            platform focused on India. Our goal is to help NGOs, nonprofit
            organisations, social enterprises, and development practitioners
            spend less time hunting across scattered portals and more time
            building high-impact programs.
          </p>

          <h2 className="mt-8 text-xl font-semibold text-navy-900">
            Our Data Integrity Principles
          </h2>
          <ul className="mt-4 space-y-3 text-sm text-slate-700">
            {[
              "Zero fabricated opportunities, deadlines, funding amounts, or statistics.",
              "Unknown fields remain explicitly marked as \"Not specified\" rather than guessed.",
              "Every published listing links back to its official source announcement.",
              "Human review is required by default before any opportunity is published.",
              "Monitoring respects website terms, robots.txt policies, and rate limits.",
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
