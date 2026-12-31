import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import { EmptyState } from "@/components/opportunities/EmptyState";
import { OpportunityCard } from "@/components/opportunities/OpportunityCard";
import { OpportunityFilters } from "@/components/opportunities/OpportunityFilters";
import { Pagination } from "@/components/opportunities/Pagination";
import { getCategoryIcon } from "@/components/ui/CategoryIcon";
import {
  fetchCategories,
  fetchCategoryBySlug,
  fetchOpportunities,
  fetchOrganisations,
  fetchSectors,
} from "@/lib/api";
import { PRIMARY_CATEGORIES } from "@/lib/constants";

export const dynamic = "force-dynamic";

type SearchParams = Promise<Record<string, string | string[] | undefined>>;

function pick(
  params: Record<string, string | string[] | undefined>,
  key: string
): string | undefined {
  const val = params[key];
  return Array.isArray(val) ? val[0] : val;
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  const fallback = PRIMARY_CATEGORIES.find((c) => c.slug === slug);
  const res = await fetchCategoryBySlug(slug);
  const name = res.data?.name || fallback?.name;
  if (!name) return { title: "Category Not Found" };
  return {
    title: `${name} Opportunities`,
    description:
      res.data?.description ||
      fallback?.description ||
      `Browse verified ${name} funding opportunities in India.`,
  };
}

export default async function CategoryPage({
  params,
  searchParams,
}: {
  params: Promise<{ slug: string }>;
  searchParams: SearchParams;
}) {
  const { slug } = await params;
  const sp = await searchParams;
  const fallback = PRIMARY_CATEGORIES.find((c) => c.slug === slug);

  const q = pick(sp, "q");
  const opportunityType = pick(sp, "opportunity_type");
  const sector = pick(sp, "sector");
  const organisation = pick(sp, "organisation");
  const state = pick(sp, "state");
  const deadlineBefore = pick(sp, "deadline_before");
  const statusParam = pick(sp, "status") as
    | "open"
    | "upcoming"
    | "closing_soon"
    | "expired"
    | "published"
    | undefined;
  const sortParam = (pick(sp, "sort") || "newest") as
    | "newest"
    | "oldest"
    | "closing_soon"
    | "organisation_name"
    | "funding_amount"
    | "relevance";
  const page = Math.max(1, Number(pick(sp, "page")) || 1);

  const [catRes, oppsRes, catsRes, secsRes, orgsRes] = await Promise.all([
    fetchCategoryBySlug(slug),
    fetchOpportunities({
      category: slug,
      opportunity_type: opportunityType,
      q,
      sector,
      organisation,
      state,
      deadline_before: deadlineBefore,
      status: statusParam,
      sort: sortParam,
      page,
      page_size: 12,
    }),
    fetchCategories(),
    fetchSectors(),
    fetchOrganisations(),
  ]);

  if (catRes.status === 404 && !fallback) {
    notFound();
  }

  const categoryName = catRes.data?.name || fallback?.name || slug;
  const categoryDesc =
    catRes.data?.description ||
    fallback?.description ||
    "Browse verified funding opportunities in this category.";
  const Icon = getCategoryIcon(catRes.data?.icon || fallback?.icon);
  const data = oppsRes.data;

  return (
    <div className="bg-surface-muted/60 py-10 sm:py-12">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <Link
          href="/"
          className="mb-4 inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-navy-900"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Back to home
        </Link>

        <div className="mb-8 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
            <div className="flex items-start gap-4">
              <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-navy-900 text-white">
                <Icon className="h-6 w-6" aria-hidden="true" />
              </span>
              <div>
                <h1 className="text-2xl font-bold tracking-tight text-navy-900 sm:text-3xl">
                  {categoryName}
                </h1>
                <p className="mt-2 max-w-2xl text-sm leading-relaxed text-slate-600">
                  {categoryDesc}
                </p>
              </div>
            </div>
            <div className="shrink-0 rounded-lg border border-slate-200 bg-surface-muted px-4 py-2 text-center">
              <p className="text-xl font-bold text-navy-900">
                {catRes.data ? catRes.data.opportunity_count : "—"}
              </p>
              <p className="text-xs text-slate-600">Published</p>
            </div>
          </div>
        </div>

        <OpportunityFilters
          basePath={`/categories/${slug}`}
          lockedCategory={slug}
          categories={catsRes.data ?? []}
          sectors={secsRes.data ?? []}
          organisations={orgsRes.data ?? []}
          initialValues={{
            q,
            opportunity_type: opportunityType,
            sector,
            organisation,
            state,
            deadline_before: deadlineBefore,
            status: statusParam,
            sort: sortParam,
          }}
        />

        <div className="mt-6">
          {oppsRes.error ? (
            <EmptyState
              variant="error"
              title="Unable to load category opportunities"
              description={oppsRes.error}
            />
          ) : !data || data.items.length === 0 ? (
            <EmptyState
              title={`No published opportunities in ${categoryName} yet`}
              description="We never fabricate grant listings. Verified opportunities assigned to this category will appear here automatically once approved and published."
              actionLabel="Browse all categories"
              actionHref="/opportunities"
            />
          ) : (
            <>
              <div className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
                {data.items.map((opp) => (
                  <OpportunityCard key={opp.id} opportunity={opp} />
                ))}
              </div>
              <Pagination
                page={data.page}
                totalPages={data.total_pages}
                basePath={`/categories/${slug}`}
                queryParams={{
                  q,
                  opportunity_type: opportunityType,
                  sector,
                  organisation,
                  state,
                  deadline_before: deadlineBefore,
                  status: statusParam,
                  sort: sortParam,
                }}
              />
            </>
          )}
        </div>
      </div>
    </div>
  );
}
