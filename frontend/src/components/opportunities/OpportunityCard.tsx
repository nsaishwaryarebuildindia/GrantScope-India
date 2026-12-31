import Link from "next/link";
import {
  ArrowUpRight,
  Building2,
  Calendar,
  IndianRupee,
  MapPin,
  ShieldCheck,
} from "lucide-react";
import { StatusBadge } from "@/components/opportunities/StatusBadge";
import {
  formatDate,
  formatFundingAmount,
  formatOpportunityType,
} from "@/lib/format";
import type { OpportunitySummary } from "@/lib/types";

interface OpportunityCardProps {
  opportunity: OpportunitySummary;
}

export function OpportunityCard({ opportunity }: OpportunityCardProps) {
  const orgName =
    opportunity.organisation?.name ||
    opportunity.organisation_name ||
    "Not specified";

  const location =
    opportunity.geographic_eligibility ||
    (opportunity.state_eligibility && opportunity.state_eligibility.length > 0
      ? opportunity.state_eligibility.join(", ")
      : "Not specified");

  return (
    <article className="group flex h-full flex-col rounded-xl border border-slate-200 bg-white p-5 transition-shadow hover:border-teal-600/40 hover:shadow-md">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          {opportunity.category && (
            <Link
              href={`/categories/${opportunity.category.slug}`}
              className="rounded-md bg-navy-900/5 px-2.5 py-1 text-xs font-medium text-navy-900 transition-colors hover:bg-navy-900/10"
            >
              {opportunity.category.name}
            </Link>
          )}
          <span className="rounded-md bg-teal-50 px-2.5 py-1 text-xs font-medium text-teal-800">
            {formatOpportunityType(opportunity.opportunity_type)}
          </span>
        </div>
        <StatusBadge
          deadline={opportunity.application_deadline}
          openingDate={opportunity.opening_date}
        />
      </div>

      <h3 className="text-lg font-semibold leading-snug text-navy-900 group-hover:text-teal-700">
        <Link href={`/opportunities/${opportunity.slug}`} className="focus:outline-none">
          {opportunity.title}
        </Link>
      </h3>

      <p className="mt-1.5 flex items-center gap-1.5 text-sm font-medium text-slate-700">
        <Building2 className="h-4 w-4 shrink-0 text-slate-400" aria-hidden="true" />
        <span className="truncate">{orgName}</span>
      </p>

      {opportunity.short_description && (
        <p className="mt-3 line-clamp-2 text-sm leading-relaxed text-slate-600">
          {opportunity.short_description}
        </p>
      )}

      <dl className="mt-4 grid grid-cols-1 gap-2 border-t border-slate-100 pt-4 text-xs text-slate-600 sm:grid-cols-2">
        <div className="flex items-center gap-1.5">
          <MapPin className="h-3.5 w-3.5 shrink-0 text-teal-700" aria-hidden="true" />
          <dt className="sr-only">Location</dt>
          <dd className="truncate">{location}</dd>
        </div>
        <div className="flex items-center gap-1.5">
          <IndianRupee
            className="h-3.5 w-3.5 shrink-0 text-forest-600"
            aria-hidden="true"
          />
          <dt className="sr-only">Funding amount</dt>
          <dd className="truncate">
            {formatFundingAmount(
              opportunity.funding_amount_text,
              null,
              null,
              opportunity.currency
            )}
          </dd>
        </div>
        <div className="flex items-center gap-1.5 sm:col-span-2">
          <Calendar className="h-3.5 w-3.5 shrink-0 text-slate-400" aria-hidden="true" />
          <dt className="font-medium text-slate-500">Deadline:</dt>
          <dd>{formatDate(opportunity.application_deadline)}</dd>
        </div>
        {opportunity.eligible_applicants && (
          <div className="sm:col-span-2">
            <dt className="inline font-medium text-slate-500">Eligibility: </dt>
            <dd className="inline line-clamp-1">{opportunity.eligible_applicants}</dd>
          </div>
        )}
      </dl>

      <div className="mt-auto flex items-center justify-between gap-2 border-t border-slate-100 pt-3">
        <div className="flex min-w-0 flex-col">
          <span className="inline-flex items-center gap-1 text-[11px] font-medium text-teal-700">
            <ShieldCheck className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            {opportunity.last_verified_at
              ? `Verified ${formatDate(opportunity.last_verified_at)}`
              : "Verification date not specified"}
          </span>
          {opportunity.original_source_url ? (
            <a
              href={opportunity.original_source_url}
              target="_blank"
              rel="noopener noreferrer"
              className="truncate text-[11px] text-slate-500 underline-offset-2 hover:text-teal-700 hover:underline"
            >
              Source: {opportunity.original_source_url.replace(/^https?:\/\//, "").split("/")[0]}
            </a>
          ) : (
            <span className="truncate text-[11px] text-slate-500">
              {opportunity.published_at
                ? `Published ${formatDate(opportunity.published_at)}`
                : "Published date not specified"}
            </span>
          )}
        </div>
        <Link
          href={`/opportunities/${opportunity.slug}`}
          className="inline-flex shrink-0 items-center gap-1 rounded-lg px-2 py-1 text-sm font-semibold text-teal-700 transition-colors hover:bg-teal-50 hover:text-navy-900"
        >
          View details
          <ArrowUpRight className="h-4 w-4" aria-hidden="true" />
        </Link>
      </div>
    </article>
  );
}
