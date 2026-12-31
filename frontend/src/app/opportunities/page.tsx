import type { Metadata } from "next";
import { EmptyState } from "@/components/opportunities/EmptyState";
import { OpportunityCard } from "@/components/opportunities/OpportunityCard";
import { OpportunityFilters } from "@/components/opportunities/OpportunityFilters";
import { Pagination } from "@/components/opportunities/Pagination";
import {
  fetchCategories,
  fetchOpportunities,
  fetchOrganisations,
  fetchSectors,
} from "@/lib/api";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "Browse Funding Opportunities",
  description:
    "Search and filter CSR funding calls, NGO grants, government schemes, tenders, and RFPs across India.",
};

type SearchParams = Promise<Record<string, string | string[] | undefined>>;

function pick(
  params: Record<string, string | string[] | undefined>,
  key: string
): string | undefined {
  const val = params[key];
  if (Array.isArray(val)) return val[0];
  return val;
}

export default async function OpportunitiesPage({
  searchParams,
}: {
  searchParams: SearchParams;
}) {
  const sp = await searchParams;
  const q = pick(sp, "q");
  const category = pick(sp, "category");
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

  const [oppsRes, catsRes, secsRes, orgsRes] = await Promise.all([
    fetchOpportunities({
      q,
      category,
      opportunity_type: opportunityType,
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

  const categories = catsRes.data ?? [];
  const sectors = secsRes.data ?? [];
  const organisations = orgsRes.data ?? [];
  const data = oppsRes.data;

  return (
    <div className="bg-surface-muted/60 py-10 sm:py-12">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="mb-8">
          <h1 className="text-3xl font-bold tracking-tight text-navy-900">
            Funding Opportunities Directory
          </h1>
          <p className="mt-2 text-sm text-slate-600">
            Search published CSR calls, government schemes, foundation grants,
            and statutory board announcements.
          </p>
        </div>

        <OpportunityFilters
          basePath="/opportunities"
          categories={categories}
          sectors={sectors}
          organisations={organisations}
          initialValues={{
            q,
            category,
            opportunity_type: opportunityType,
            sector,
            organisation,
            state,
            deadline_before: deadlineBefore,
            status: statusParam,
            sort: sortParam,
          }}
        />

        <div className="mt-6 mb-4 flex items-center justify-between text-sm text-slate-600">
          <p>
            {data ? (
              <>
                Showing{" "}
                <span className="font-semibold text-navy-900">
                  {data.items.length}
                </span>{" "}
                of{" "}
                <span className="font-semibold text-navy-900">{data.total}</span>{" "}
                published {data.total === 1 ? "opportunity" : "opportunities"}
              </>
            ) : (
              "Unable to retrieve opportunity count"
            )}
          </p>
        </div>

        {oppsRes.error ? (
          <EmptyState
            variant="error"
            title="Unable to load opportunities"
            description={oppsRes.error}
          />
        ) : !data || data.items.length === 0 ? (
          <EmptyState
            title="No matching published opportunities found"
            description={
              q || category || sector || organisation || state || statusParam || deadlineBefore
                ? "Try clearing or broadening your search filters. All listings come strictly from verified database records."
                : "There are currently zero published opportunities in the database. Listings will appear automatically once approved and published."
            }
            actionLabel={
              q || category || sector || organisation || state || statusParam || deadlineBefore
                ? "Clear all filters"
                : undefined
            }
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
              basePath="/opportunities"
              queryParams={{
                q,
                category,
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
  );
}
