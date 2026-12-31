import Link from "next/link";
import {
  ArrowRight,
  Building2,
  CheckCircle2,
  Clock,
  ExternalLink,
  Landmark,
  Layers,
  Leaf,
  SearchCheck,
  ShieldCheck,
  Target,
} from "lucide-react";
import { HeroSearch } from "@/components/home/HeroSearch";
import { NewsletterForm } from "@/components/home/NewsletterForm";
import { EmptyState } from "@/components/opportunities/EmptyState";
import { OpportunityCard } from "@/components/opportunities/OpportunityCard";
import { getCategoryIcon } from "@/components/ui/CategoryIcon";
import {
  fetchCategories,
  fetchClosingSoonOpportunities,
  fetchOpportunities,
  fetchSectors,
  fetchStats,
} from "@/lib/api";
import { PRIMARY_CATEGORIES, SITE_NAME } from "@/lib/constants";

export const dynamic = "force-dynamic";

export default async function HomePage() {
  const [statsRes, categoriesRes, sectorsRes, latestRes, closingSoonRes] =
    await Promise.all([
      fetchStats(),
      fetchCategories(),
      fetchSectors(),
      fetchOpportunities({ sort: "newest", page: 1, page_size: 6 }),
      fetchClosingSoonOpportunities(30, 6),
    ]);

  const stats = statsRes.data;
  const apiCategories = categoriesRes.data ?? [];
  const categories =
    apiCategories.length > 0
      ? apiCategories
      : PRIMARY_CATEGORIES.map((cat, idx) => ({
          id: cat.slug,
          name: cat.name,
          slug: cat.slug,
          description: cat.description,
          icon: cat.icon,
          display_order: idx + 1,
          is_active: true,
          opportunity_count: 0,
        }));

  const sectors = sectorsRes.data ?? [];
  const latestOpportunities = latestRes.data?.items ?? [];
  const closingSoon = closingSoonRes.data ?? [];

  const statItems = [
    {
      label: "Published Opportunities",
      value: stats ? String(stats.total_published_opportunities) : "—",
    },
    {
      label: "Open Opportunities",
      value: stats ? String(stats.open_opportunities) : "—",
    },
    {
      label: "Funding Organisations",
      value: stats ? String(stats.funding_organisations) : "—",
    },
    {
      label: "Added in Last 30 Days",
      value: stats ? String(stats.opportunities_added_recently) : "—",
    },
  ];

  return (
    <div>
      {/* Hero */}
      <section className="border-b border-slate-200 bg-surface-muted">
        <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 sm:py-16 lg:px-8">
          <div className="grid grid-cols-1 items-center gap-10 lg:grid-cols-12">
            <div className="lg:col-span-7">
              <span className="inline-flex items-center gap-1.5 rounded-full border border-teal-200 bg-teal-50 px-3 py-1 text-xs font-semibold text-teal-800">
                <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                Source-Attributed Funding Intelligence for India
              </span>
              <h1 className="mt-4 text-3xl font-bold tracking-tight text-navy-900 sm:text-5xl sm:leading-tight">
                Discover verified CSR funding, NGO grants &amp; government schemes
              </h1>
              <p className="mt-4 max-w-2xl text-base leading-relaxed text-slate-600 sm:text-lg">
                {SITE_NAME} centralizes public funding calls, tenders, RFPs, and
                statutory board schemes so nonprofits, social enterprises, and
                development teams can focus on high-impact proposals.
              </p>

              <div className="mt-8">
                <HeroSearch />
              </div>
            </div>

            {/* Lightweight institutional intelligence overview visual */}
            <div className="lg:col-span-5">
              <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
                <div className="flex items-center justify-between border-b border-slate-100 pb-4">
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-wider text-teal-700">
                      Intelligence Coverage
                    </p>
                    <h2 className="mt-0.5 text-base font-bold text-navy-900">
                      India Funding Ecosystem
                    </h2>
                  </div>
                  <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-800">
                    <span className="h-1.5 w-1.5 rounded-full bg-emerald-600" />
                    Database Live
                  </span>
                </div>

                <ul className="mt-4 space-y-2.5 text-sm">
                  {[
                    {
                      icon: Building2,
                      title: "Corporate CSR Disclosures",
                      meta: "RFPs, partnerships & foundations",
                    },
                    {
                      icon: Landmark,
                      title: "Ministries & Govt Schemes",
                      meta: "Central & state grant portals",
                    },
                    {
                      icon: Leaf,
                      title: "Statutory Commodity Boards",
                      meta: "Coffee, Spices & Plantation boards",
                    },
                  ].map((source) => {
                    const Icon = source.icon;
                    return (
                      <li
                        key={source.title}
                        className="flex items-center gap-3 rounded-xl border border-slate-100 bg-surface-muted/70 px-3.5 py-2.5"
                      >
                        <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-white text-navy-900 shadow-xs border border-slate-200">
                          <Icon className="h-4 w-4 text-teal-700" aria-hidden="true" />
                        </span>
                        <div className="min-w-0">
                          <p className="truncate font-semibold text-navy-900">
                            {source.title}
                          </p>
                          <p className="truncate text-xs text-slate-500">
                            {source.meta}
                          </p>
                        </div>
                      </li>
                    );
                  })}
                </ul>

                <div className="mt-4 grid grid-cols-3 gap-2 border-t border-slate-100 pt-4 text-center">
                  <div className="rounded-lg bg-slate-50 px-2 py-2">
                    <p className="text-base font-bold text-navy-900">
                      {categories.length}
                    </p>
                    <p className="text-[11px] font-medium text-slate-500">
                      Categories
                    </p>
                  </div>
                  <div className="rounded-lg bg-slate-50 px-2 py-2">
                    <p className="text-base font-bold text-navy-900">
                      {sectors.length > 0 ? sectors.length : "—"}
                    </p>
                    <p className="text-[11px] font-medium text-slate-500">
                      Sectors
                    </p>
                  </div>
                  <div className="rounded-lg bg-emerald-50/70 px-2 py-2">
                    <p className="text-base font-bold text-forest-700">100%</p>
                    <p className="text-[11px] font-medium text-emerald-800">
                      Source-linked
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Live Database Statistics */}
      <section
        aria-label="Platform statistics"
        className="border-b border-slate-200 bg-white"
      >
        <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
          {statsRes.error && (
            <p className="mb-4 rounded-lg border border-amber-200 bg-amber-50 px-4 py-2 text-xs text-amber-800">
              Live statistics are temporarily unavailable ({statsRes.error}).
              Counts are never fabricated.
            </p>
          )}
          <div className="grid grid-cols-2 gap-6 lg:grid-cols-4">
            {statItems.map((item) => (
              <div
                key={item.label}
                className="rounded-xl border border-slate-200 bg-surface-muted/60 px-5 py-4"
              >
                <p className="text-2xl font-bold tracking-tight text-navy-900 sm:text-3xl">
                  {item.value}
                </p>
                <p className="mt-1 text-xs font-medium text-slate-600 sm:text-sm">
                  {item.label}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Browse by Category */}
      <section className="bg-white py-14 sm:py-16">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="mb-8 flex flex-col items-start justify-between gap-3 sm:flex-row sm:items-end">
            <div>
              <h2 className="text-2xl font-bold tracking-tight text-navy-900">
                Browse by funding category
              </h2>
              <p className="mt-1.5 text-sm text-slate-600">
                Explore dedicated pages across CSR, government ministries,
                foundations, and India&apos;s statutory boards.
              </p>
            </div>
            <Link
              href="/opportunities"
              className="inline-flex items-center gap-1 text-sm font-semibold text-teal-700 hover:text-navy-900"
            >
              All opportunities
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
            {categories.map((cat) => {
              const Icon = getCategoryIcon(cat.icon);
              return (
                <Link
                  key={cat.slug}
                  href={`/categories/${cat.slug}`}
                  className="group flex flex-col rounded-xl border border-slate-200 bg-white p-4 transition-all hover:border-teal-600/50 hover:shadow-sm"
                >
                  <div className="mb-3 flex items-center justify-between">
                    <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-navy-900/5 text-navy-900 transition-colors group-hover:bg-teal-50 group-hover:text-teal-700">
                      <Icon className="h-4 w-4" aria-hidden="true" />
                    </span>
                    <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600">
                      {cat.opportunity_count}
                    </span>
                  </div>
                  <h3 className="text-sm font-semibold text-navy-900 group-hover:text-teal-700">
                    {cat.name}
                  </h3>
                  {cat.description && (
                    <p className="mt-1.5 line-clamp-2 text-xs leading-relaxed text-slate-500">
                      {cat.description}
                    </p>
                  )}
                </Link>
              );
            })}
          </div>
        </div>
      </section>

      {/* Recently Published Opportunities */}
      <section className="border-t border-slate-200 bg-surface-muted py-14 sm:py-16">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="mb-8 flex flex-col items-start justify-between gap-3 sm:flex-row sm:items-end">
            <div>
              <h2 className="text-2xl font-bold tracking-tight text-navy-900">
                Recently published opportunities
              </h2>
              <p className="mt-1.5 text-sm text-slate-600">
                The latest verified funding calls retrieved directly from the
                opportunity database.
              </p>
            </div>
            <Link
              href="/opportunities?sort=newest"
              className="inline-flex items-center gap-1 text-sm font-semibold text-teal-700 hover:text-navy-900"
            >
              View all latest
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          </div>

          {latestRes.error ? (
            <EmptyState
              variant="error"
              title="Could not load opportunities"
              description={latestRes.error}
              actionLabel="Retry in directory"
              actionHref="/opportunities"
            />
          ) : latestOpportunities.length === 0 ? (
            <EmptyState
              title="Building our verified funding database"
              description={`${SITE_NAME} is actively setting up its verified, source-attributed opportunity index. Rather than displaying fabricated listings or sample deadlines, this feed only shows real opportunities after source verification and human approval.`}
              actionLabel="Subscribe for launch alerts"
              actionHref="#funding-alerts"
            />
          ) : (
            <div className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
              {latestOpportunities.map((opp) => (
                <OpportunityCard key={opp.id} opportunity={opp} />
              ))}
            </div>
          )}
        </div>
      </section>

      {/* Upcoming Deadlines */}
      <section className="border-t border-slate-200 bg-white py-14 sm:py-16">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="mb-8 flex flex-col items-start justify-between gap-3 sm:flex-row sm:items-end">
            <div>
              <h2 className="flex items-center gap-2 text-2xl font-bold tracking-tight text-navy-900">
                <Clock className="h-6 w-6 text-amber-600" aria-hidden="true" />
                Upcoming deadlines (next 30 days)
              </h2>
              <p className="mt-1.5 text-sm text-slate-600">
                Open funding calls with approaching submission dates.
              </p>
            </div>
            <Link
              href="/opportunities?status=closing_soon&sort=closing_soon"
              className="inline-flex items-center gap-1 text-sm font-semibold text-teal-700 hover:text-navy-900"
            >
              View closing soon
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          </div>

          {closingSoonRes.error ? (
            <EmptyState
              variant="error"
              title="Could not load upcoming deadlines"
              description={closingSoonRes.error}
            />
          ) : closingSoon.length === 0 ? (
            <EmptyState
              title="No upcoming deadlines in the next 30 days"
              description="There are currently no published opportunities closing within 30 days. Check the full directory or subscribe to alerts below."
              actionLabel="Browse directory"
              actionHref="/opportunities"
            />
          ) : (
            <div className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
              {closingSoon.map((opp) => (
                <OpportunityCard key={opp.id} opportunity={opp} />
              ))}
            </div>
          )}
        </div>
      </section>

      {/* Funding Sector Highlights */}
      <section className="border-t border-slate-200 bg-surface-muted py-14 sm:py-16">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="mb-8 flex flex-col items-start justify-between gap-3 sm:flex-row sm:items-end">
            <div>
              <h2 className="flex items-center gap-2 text-2xl font-bold tracking-tight text-navy-900">
                <Layers className="h-5 w-5 text-forest-600" aria-hidden="true" />
                Funding-sector highlights
              </h2>
              <p className="mt-1.5 text-sm text-slate-600">
                Filter opportunities by cross-cutting development sectors.
              </p>
            </div>
          </div>

          {sectorsRes.error ? (
            <EmptyState
              variant="error"
              title="Could not load sectors"
              description={sectorsRes.error}
            />
          ) : sectors.length === 0 ? (
            <EmptyState
              title="No sectors returned from database"
              description="Run the backend seed script (python -m app.seed) to populate the standard development sectors."
            />
          ) : (
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
              {sectors.map((sec) => (
                <Link
                  key={sec.slug}
                  href={`/opportunities?sector=${encodeURIComponent(sec.slug)}`}
                  className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-4 transition-colors hover:border-forest-600/40 hover:bg-emerald-50/30"
                >
                  <span className="text-sm font-semibold text-navy-900">
                    {sec.name}
                  </span>
                  <span className="mt-2 text-xs text-slate-500">
                    {sec.opportunity_count} published
                  </span>
                </Link>
              ))}
            </div>
          )}
        </div>
      </section>

      {/* How the Platform Works — 4 Steps */}
      <section className="border-t border-slate-200 bg-white py-14 sm:py-16">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="mx-auto mb-10 max-w-2xl text-center">
            <h2 className="text-2xl font-bold tracking-tight text-navy-900">
              How {SITE_NAME} works
            </h2>
            <p className="mt-2 text-sm text-slate-600">
              A transparent four-step workflow designed for accuracy, official
              attribution, and faster grant discovery.
            </p>
          </div>

          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {[
              {
                icon: SearchCheck,
                step: "Step 1",
                title: "Discover",
                description:
                  "Track official government ministries, CSR disclosures, foundation portals, and statutory boards using permitted methods.",
              },
              {
                icon: CheckCircle2,
                step: "Step 2",
                title: "Verify",
                description:
                  "Confirm announcements, deadlines, eligibility, and official URLs. Unknown fields stay marked \"Not specified\"—never guessed.",
              },
              {
                icon: Target,
                step: "Step 3",
                title: "Match",
                description:
                  "Filter opportunities by category, development sector, funding organisation, geography, and application status.",
              },
              {
                icon: ExternalLink,
                step: "Step 4",
                title: "Apply",
                description:
                  "Go directly to the funder's official application portal with full source attribution and deadline visibility.",
              },
            ].map((item) => {
              const Icon = item.icon;
              return (
                <div
                  key={item.title}
                  className="flex flex-col rounded-xl border border-slate-200 bg-surface-muted/50 p-5"
                >
                  <div className="mb-3 flex items-center justify-between">
                    <span className="inline-flex h-10 w-10 items-center justify-center rounded-lg bg-navy-900 text-white">
                      <Icon className="h-5 w-5" aria-hidden="true" />
                    </span>
                    <span className="rounded-full border border-slate-200 bg-white px-2.5 py-0.5 text-[11px] font-semibold text-teal-700">
                      {item.step}
                    </span>
                  </div>
                  <h3 className="text-base font-semibold text-navy-900">
                    {item.title}
                  </h3>
                  <p className="mt-2 text-sm leading-relaxed text-slate-600">
                    {item.description}
                  </p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* Newsletter */}
      <section
        id="funding-alerts"
        className="border-t border-slate-200 bg-surface-muted py-14 sm:py-16"
      >
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <NewsletterForm />
        </div>
      </section>
    </div>
  );
}
