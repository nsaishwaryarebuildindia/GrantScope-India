import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import {
  ArrowLeft,
  Building2,
  Calendar,
  CheckCircle2,
  ExternalLink,
  FileText,
  Globe,
  IndianRupee,
  MapPin,
  ShieldCheck,
} from "lucide-react";
import { EmptyState } from "@/components/opportunities/EmptyState";
import { StatusBadge } from "@/components/opportunities/StatusBadge";
import { fetchOpportunityBySlug } from "@/lib/api";
import {
  formatDate,
  formatDateTime,
  formatFundingAmount,
  formatOpportunityType,
} from "@/lib/format";

export const dynamic = "force-dynamic";

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  const res = await fetchOpportunityBySlug(slug);
  if (!res.data) {
    return { title: "Opportunity Not Found" };
  }
  return {
    title: res.data.title,
    description:
      res.data.short_description ||
      `Funding opportunity details for ${res.data.title}.`,
  };
}

export default async function OpportunityDetailPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  const res = await fetchOpportunityBySlug(slug);

  if (res.status === 404) {
    notFound();
  }

  if (res.error || !res.data) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-12 sm:px-6 lg:px-8">
        <EmptyState
          variant="error"
          title="Could not load opportunity details"
          description={res.error || "Please try again shortly."}
          actionLabel="Back to opportunities"
          actionHref="/opportunities"
        />
      </div>
    );
  }

  const opp = res.data;
  const orgName =
    opp.organisation?.name || opp.organisation_name || "Not specified";
  const locationText =
    opp.geographic_eligibility ||
    (opp.state_eligibility && opp.state_eligibility.length > 0
      ? opp.state_eligibility.join(", ")
      : "Not specified");
  const districtsText =
    opp.district_eligibility && opp.district_eligibility.length > 0
      ? opp.district_eligibility.join(", ")
      : "Not specified";
  const applyHref = opp.official_application_url || opp.original_source_url;

  return (
    <div className="bg-surface-muted/60 py-10 sm:py-12">
      <div className="mx-auto max-w-5xl px-4 sm:px-6 lg:px-8">
        <Link
          href="/opportunities"
          className="mb-6 inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-navy-900"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Back to all opportunities
        </Link>

        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
          <div className="mb-4 flex flex-wrap items-center gap-2">
            {opp.category && (
              <Link
                href={`/categories/${opp.category.slug}`}
                className="rounded-md bg-navy-900/5 px-2.5 py-1 text-xs font-semibold text-navy-900 hover:bg-navy-900/10"
              >
                {opp.category.name}
              </Link>
            )}
            {opp.sector && (
              <Link
                href={`/opportunities?sector=${encodeURIComponent(opp.sector.slug)}`}
                className="rounded-md bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-800 hover:bg-emerald-100"
              >
                {opp.sector.name}
              </Link>
            )}
            <span className="rounded-md bg-teal-50 px-2.5 py-1 text-xs font-semibold text-teal-800">
              {formatOpportunityType(opp.opportunity_type)}
            </span>
            <StatusBadge
              deadline={opp.application_deadline}
              openingDate={opp.opening_date}
            />
          </div>

          <h1 className="text-2xl font-bold tracking-tight text-navy-900 sm:text-3xl">
            {opp.title}
          </h1>

          <div className="mt-3 flex flex-wrap items-center gap-4 text-sm text-slate-700">
            <span className="inline-flex items-center gap-1.5 font-medium">
              <Building2 className="h-4 w-4 text-slate-400" aria-hidden="true" />
              {orgName}
            </span>
            {opp.organisation_website && (
              <a
                href={opp.organisation_website}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 text-teal-700 hover:underline"
              >
                <Globe className="h-4 w-4" aria-hidden="true" />
                Organisation website
              </a>
            )}
          </div>

          {/* Key facts grid */}
          <dl className="mt-6 grid grid-cols-1 gap-4 rounded-xl border border-slate-200 bg-surface-muted/70 p-4 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <dt className="flex items-center gap-1 text-xs font-medium text-slate-500">
                <IndianRupee className="h-3.5 w-3.5 text-forest-600" aria-hidden="true" />
                Funding Amount
              </dt>
              <dd className="mt-1 text-sm font-semibold text-navy-900">
                {formatFundingAmount(
                  opp.funding_amount_text,
                  opp.funding_amount_min,
                  opp.funding_amount_max,
                  opp.currency
                )}
              </dd>
            </div>
            <div>
              <dt className="flex items-center gap-1 text-xs font-medium text-slate-500">
                <Calendar className="h-3.5 w-3.5 text-amber-600" aria-hidden="true" />
                Application Deadline
              </dt>
              <dd className="mt-1 text-sm font-semibold text-navy-900">
                {formatDate(opp.application_deadline)}
              </dd>
            </div>
            <div>
              <dt className="flex items-center gap-1 text-xs font-medium text-slate-500">
                <MapPin className="h-3.5 w-3.5 text-teal-700" aria-hidden="true" />
                Geographic Coverage
              </dt>
              <dd className="mt-1 text-sm font-semibold text-navy-900">
                {locationText}
              </dd>
            </div>
            <div>
              <dt className="flex items-center gap-1 text-xs font-medium text-slate-500">
                <ShieldCheck className="h-3.5 w-3.5 text-navy-800" aria-hidden="true" />
                Last Verified
              </dt>
              <dd className="mt-1 text-sm font-semibold text-navy-900">
                {formatDateTime(opp.last_verified_at)}
              </dd>
            </div>
          </dl>

          {/* Official Source & Verification Banner */}
          <div className="mt-6 flex flex-col gap-3 rounded-xl border border-teal-200 bg-teal-50/70 p-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-start gap-2.5">
              <ShieldCheck
                className="mt-0.5 h-5 w-5 shrink-0 text-teal-700"
                aria-hidden="true"
              />
              <div>
                <p className="text-sm font-semibold text-navy-900">
                  Official Source Verification
                </p>
                <p className="text-xs text-slate-600">
                  Last verified:{" "}
                  <span className="font-medium text-navy-900">
                    {formatDateTime(opp.last_verified_at)}
                  </span>{" "}
                  · Always confirm deadlines and eligibility on the funder&apos;s
                  official page before applying.
                </p>
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <a
                href={applyHref}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-2 rounded-lg bg-forest-600 px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-forest-700"
              >
                {opp.official_application_url
                  ? "Apply on Official Portal"
                  : "View Official Source"}
                <ExternalLink className="h-4 w-4" aria-hidden="true" />
              </a>
              <a
                href={opp.original_source_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-semibold text-navy-900 hover:bg-slate-50"
              >
                Original Source
                <ExternalLink className="h-4 w-4" aria-hidden="true" />
              </a>
            </div>
          </div>

          {/* Detailed sections */}
          <div className="mt-8 space-y-6 border-t border-slate-200 pt-8">
            <section>
              <h2 className="text-lg font-semibold text-navy-900">
                Overview &amp; Description
              </h2>
              <p className="mt-2 whitespace-pre-line text-sm leading-relaxed text-slate-700">
                {opp.description || opp.short_description || "Not specified"}
              </p>
            </section>

            <section className="grid grid-cols-1 gap-6 md:grid-cols-2">
              <div className="rounded-xl border border-slate-200 p-4">
                <h2 className="flex items-center gap-1.5 text-base font-semibold text-navy-900">
                  <CheckCircle2 className="h-4 w-4 text-forest-600" aria-hidden="true" />
                  Eligible Applicants
                </h2>
                <p className="mt-2 whitespace-pre-line text-sm leading-relaxed text-slate-700">
                  {opp.eligible_applicants || "Not specified"}
                </p>
              </div>
              <div className="rounded-xl border border-slate-200 p-4">
                <h2 className="text-base font-semibold text-navy-900">
                  Registration Requirements
                </h2>
                <p className="mt-2 whitespace-pre-line text-sm leading-relaxed text-slate-700">
                  {opp.registration_requirements || "Not specified"}
                </p>
              </div>
            </section>

            <section className="grid grid-cols-1 gap-6 md:grid-cols-2">
              <div className="rounded-xl border border-slate-200 p-4">
                <h2 className="text-base font-semibold text-navy-900">
                  State &amp; District Coverage
                </h2>
                <dl className="mt-2 space-y-1.5 text-sm text-slate-700">
                  <div>
                    <dt className="inline font-medium text-slate-900">States: </dt>
                    <dd className="inline">
                      {opp.state_eligibility && opp.state_eligibility.length > 0
                        ? opp.state_eligibility.join(", ")
                        : "Not specified"}
                    </dd>
                  </div>
                  <div>
                    <dt className="inline font-medium text-slate-900">Districts: </dt>
                    <dd className="inline">{districtsText}</dd>
                  </div>
                </dl>
              </div>

              <div className="rounded-xl border border-slate-200 p-4">
                <h2 className="flex items-center gap-1.5 text-base font-semibold text-navy-900">
                  <FileText className="h-4 w-4 text-teal-700" aria-hidden="true" />
                  Required Documents
                </h2>
                {opp.required_documents && opp.required_documents.length > 0 ? (
                  <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-slate-700">
                    {opp.required_documents.map((doc) => (
                      <li key={doc}>{doc}</li>
                    ))}
                  </ul>
                ) : (
                  <p className="mt-2 text-sm text-slate-600">Not specified</p>
                )}
              </div>
            </section>

            <section className="rounded-xl border border-slate-200 bg-surface-muted/60 p-4">
              <h2 className="text-base font-semibold text-navy-900">
                Application Instructions &amp; Timeline
              </h2>
              <dl className="mt-3 grid grid-cols-1 gap-3 text-sm text-slate-700 sm:grid-cols-3">
                <div>
                  <dt className="text-xs font-medium text-slate-500">
                    Announcement Date
                  </dt>
                  <dd className="mt-0.5 font-medium text-navy-900">
                    {formatDate(opp.announcement_date)}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-slate-500">
                    Opening Date
                  </dt>
                  <dd className="mt-0.5 font-medium text-navy-900">
                    {formatDate(opp.opening_date)}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-slate-500">
                    Application Deadline
                  </dt>
                  <dd className="mt-0.5 font-medium text-navy-900">
                    {formatDate(opp.application_deadline)}
                  </dd>
                </div>
              </dl>
              <p className="mt-4 text-xs leading-relaxed text-slate-600">
                Always submit applications directly through the official
                funder&apos;s portal linked above and confirm eligibility rules,
                corrigenda, and closing dates from the original announcement.
              </p>
            </section>

            <section className="border-t border-slate-100 pt-4 text-xs text-slate-500">
              <p>
                <span className="font-medium text-slate-700">
                  Source attribution:
                </span>{" "}
                <a
                  href={opp.original_source_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="break-all text-teal-700 hover:underline"
                >
                  {opp.original_source_url}
                </a>
              </p>
            </section>
          </div>
        </div>
      </div>
    </div>
  );
}
