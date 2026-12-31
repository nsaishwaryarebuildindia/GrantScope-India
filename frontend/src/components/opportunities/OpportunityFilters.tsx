"use client";

import { useState, FormEvent } from "react";
import { Filter, RotateCcw, Search, X } from "lucide-react";
import type { CategoryRead, OrganisationRead, SectorRead } from "@/lib/types";

interface OpportunityFiltersProps {
  basePath?: string;
  categories: CategoryRead[];
  sectors: SectorRead[];
  organisations: OrganisationRead[];
  lockedCategory?: string;
  initialValues: {
    q?: string;
    category?: string;
    opportunity_type?: string;
    sector?: string;
    organisation?: string;
    status?: string;
    deadline_before?: string;
    state?: string;
    sort?: string;
  };
}

const OPPORTUNITY_TYPE_OPTIONS = [
  { value: "csr_funding", label: "CSR Funding" },
  { value: "government_grant", label: "Government Grant" },
  { value: "foundation_grant", label: "Foundation Grant" },
  { value: "call_for_proposals", label: "Call for Proposals" },
  { value: "rfp", label: "RFP" },
  { value: "tender", label: "Tender" },
  { value: "fellowship", label: "Fellowship" },
  { value: "subsidy", label: "Subsidy" },
];

const STATUS_LABELS: Record<string, string> = {
  open: "Open",
  upcoming: "Upcoming",
  closing_soon: "Closing soon",
  expired: "Closed / Expired",
};

const SORT_LABELS: Record<string, string> = {
  closing_soon: "Closing soon",
  oldest: "Oldest first",
  organisation_name: "Organisation (A–Z)",
  funding_amount: "Funding amount",
  relevance: "Relevance",
};

export function OpportunityFilters({
  basePath = "/opportunities",
  categories,
  sectors,
  organisations,
  lockedCategory,
  initialValues,
}: OpportunityFiltersProps) {
  const [q, setQ] = useState(initialValues.q ?? "");
  const [category, setCategory] = useState(
    lockedCategory ?? initialValues.category ?? ""
  );
  const [opportunityType, setOpportunityType] = useState(
    initialValues.opportunity_type ?? ""
  );
  const [sector, setSector] = useState(initialValues.sector ?? "");
  const [organisation, setOrganisation] = useState(
    initialValues.organisation ?? ""
  );
  const [status, setStatus] = useState(initialValues.status ?? "");
  const [deadlineBefore, setDeadlineBefore] = useState(
    initialValues.deadline_before ?? ""
  );
  const [stateFilter, setStateFilter] = useState(initialValues.state ?? "");
  const [sort, setSort] = useState(initialValues.sort ?? "newest");

  function pushParams(overrides: Partial<OpportunityFiltersProps["initialValues"]>) {
    const merged = {
      q,
      category: lockedCategory ? undefined : category,
      opportunity_type: opportunityType,
      sector,
      organisation,
      status,
      deadline_before: deadlineBefore,
      state: stateFilter,
      sort,
      ...overrides,
    };
    const sp = new URLSearchParams();
    if (merged.q?.trim()) sp.set("q", merged.q.trim());
    if (!lockedCategory && merged.category) sp.set("category", merged.category);
    if (merged.opportunity_type) sp.set("opportunity_type", merged.opportunity_type);
    if (merged.sector) sp.set("sector", merged.sector);
    if (merged.organisation) sp.set("organisation", merged.organisation);
    if (merged.status) sp.set("status", merged.status);
    if (merged.deadline_before) sp.set("deadline_before", merged.deadline_before);
    if (merged.state?.trim()) sp.set("state", merged.state.trim());
    if (merged.sort && merged.sort !== "newest") sp.set("sort", merged.sort);
    const qs = sp.toString();
    const target = qs ? `${basePath}?${qs}` : basePath;
    // Full navigation ensures query params and active filter chips always stay in sync
    // across dynamic App Router pages in Next.js 15 production mode.
    window.location.assign(target);
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    pushParams({});
  }

  function resetFilters() {
    setQ("");
    if (!lockedCategory) setCategory("");
    setOpportunityType("");
    setSector("");
    setOrganisation("");
    setStatus("");
    setDeadlineBefore("");
    setStateFilter("");
    setSort("newest");
    window.location.assign(basePath);
  }

  // Build active filter pills from the currently applied URL values.
  const activeChips: { key: string; label: string; onRemove: () => void }[] = [];
  if (initialValues.q?.trim()) {
    activeChips.push({
      key: "q",
      label: `Search: "${initialValues.q.trim()}"`,
      onRemove: () => {
        setQ("");
        pushParams({ q: "" });
      },
    });
  }
  if (!lockedCategory && initialValues.category) {
    const name =
      categories.find((c) => c.slug === initialValues.category)?.name ??
      initialValues.category;
    activeChips.push({
      key: "category",
      label: `Category: ${name}`,
      onRemove: () => {
        setCategory("");
        pushParams({ category: "" });
      },
    });
  }
  if (initialValues.opportunity_type) {
    const label =
      OPPORTUNITY_TYPE_OPTIONS.find((t) => t.value === initialValues.opportunity_type)?.label ??
      initialValues.opportunity_type;
    activeChips.push({
      key: "opportunity_type",
      label: `Type: ${label}`,
      onRemove: () => {
        setOpportunityType("");
        pushParams({ opportunity_type: "" });
      },
    });
  }
  if (initialValues.sector) {
    const name =
      sectors.find((s) => s.slug === initialValues.sector)?.name ??
      initialValues.sector;
    activeChips.push({
      key: "sector",
      label: `Sector: ${name}`,
      onRemove: () => {
        setSector("");
        pushParams({ sector: "" });
      },
    });
  }
  if (initialValues.organisation) {
    const name =
      organisations.find((o) => o.slug === initialValues.organisation)?.name ??
      initialValues.organisation;
    activeChips.push({
      key: "organisation",
      label: `Organisation: ${name}`,
      onRemove: () => {
        setOrganisation("");
        pushParams({ organisation: "" });
      },
    });
  }
  if (initialValues.status) {
    activeChips.push({
      key: "status",
      label: `Status: ${STATUS_LABELS[initialValues.status] ?? initialValues.status}`,
      onRemove: () => {
        setStatus("");
        pushParams({ status: "" });
      },
    });
  }
  if (initialValues.deadline_before) {
    activeChips.push({
      key: "deadline_before",
      label: `Before: ${initialValues.deadline_before}`,
      onRemove: () => {
        setDeadlineBefore("");
        pushParams({ deadline_before: "" });
      },
    });
  }
  if (initialValues.state?.trim()) {
    activeChips.push({
      key: "state",
      label: `Location: ${initialValues.state.trim()}`,
      onRemove: () => {
        setStateFilter("");
        pushParams({ state: "" });
      },
    });
  }
  if (initialValues.sort && initialValues.sort !== "newest") {
    activeChips.push({
      key: "sort",
      label: `Sort: ${SORT_LABELS[initialValues.sort] ?? initialValues.sort}`,
      onRemove: () => {
        setSort("newest");
        pushParams({ sort: "newest" });
      },
    });
  }

  return (
    <div className="space-y-3">
      <form
        onSubmit={handleSubmit}
        className="rounded-xl border border-slate-200 bg-white p-3.5 shadow-sm sm:p-4"
      >
        {/* Top compact row: search + sort + submit */}
        <div className="flex flex-col gap-2.5 md:flex-row md:items-center">
          <div className="relative flex-1">
            <label htmlFor="filter-q" className="sr-only">
              Keyword search
            </label>
            <Search
              className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
              aria-hidden="true"
            />
            <input
              id="filter-q"
              type="search"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Search title, description, organisation, or sector..."
              className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm text-navy-900 placeholder:text-slate-400 focus:border-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-600/20"
            />
          </div>

          <div className="flex items-center gap-2">
            <label htmlFor="filter-sort" className="sr-only">
              Sort opportunities
            </label>
            <select
              id="filter-sort"
              value={sort}
              onChange={(e) => {
                setSort(e.target.value);
                pushParams({ sort: e.target.value });
              }}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-navy-900 focus:border-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-600/20 md:w-48"
            >
              <option value="newest">Sort: Newest</option>
              <option value="relevance">Sort: Relevance</option>
              <option value="closing_soon">Sort: Closing soon</option>
              <option value="funding_amount">Sort: Funding amount</option>
              <option value="oldest">Sort: Oldest</option>
              <option value="organisation_name">Sort: Organisation (A–Z)</option>
            </select>

            <button
              type="submit"
              className="inline-flex shrink-0 items-center justify-center rounded-lg bg-navy-900 px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-navy-800"
            >
              Apply
            </button>
          </div>
        </div>

        {/* Compact secondary filter grid */}
        <div className="mt-3 grid grid-cols-1 gap-2 border-t border-slate-100 pt-3 sm:grid-cols-2 lg:grid-cols-6">
          {!lockedCategory && (
            <div>
              <label htmlFor="filter-category" className="sr-only">
                Category
              </label>
              <select
                id="filter-category"
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="w-full rounded-lg border border-slate-200 bg-surface-muted/60 px-2.5 py-1.5 text-xs font-medium text-navy-900 focus:border-teal-600 focus:bg-white focus:outline-none"
              >
                <option value="">All categories</option>
                {categories.map((cat) => (
                  <option key={cat.slug} value={cat.slug}>
                    {cat.name}
                  </option>
                ))}
              </select>
            </div>
          )}

          <div>
            <label htmlFor="filter-type" className="sr-only">
              Opportunity type
            </label>
            <select
              id="filter-type"
              value={opportunityType}
              onChange={(e) => setOpportunityType(e.target.value)}
              className="w-full rounded-lg border border-slate-200 bg-surface-muted/60 px-2.5 py-1.5 text-xs font-medium text-navy-900 focus:border-teal-600 focus:bg-white focus:outline-none"
            >
              <option value="">All types</option>
              {OPPORTUNITY_TYPE_OPTIONS.map((t) => (
                <option key={t.value} value={t.value}>
                  {t.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="filter-sector" className="sr-only">
              Sector
            </label>
            <select
              id="filter-sector"
              value={sector}
              onChange={(e) => setSector(e.target.value)}
              className="w-full rounded-lg border border-slate-200 bg-surface-muted/60 px-2.5 py-1.5 text-xs font-medium text-navy-900 focus:border-teal-600 focus:bg-white focus:outline-none"
            >
              <option value="">All sectors</option>
              {sectors.map((sec) => (
                <option key={sec.slug} value={sec.slug}>
                  {sec.name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="filter-org" className="sr-only">
              Funding organisation
            </label>
            <select
              id="filter-org"
              value={organisation}
              onChange={(e) => setOrganisation(e.target.value)}
              className="w-full rounded-lg border border-slate-200 bg-surface-muted/60 px-2.5 py-1.5 text-xs font-medium text-navy-900 focus:border-teal-600 focus:bg-white focus:outline-none"
            >
              <option value="">All organisations</option>
              {organisations.map((org) => (
                <option key={org.slug} value={org.slug}>
                  {org.name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="filter-status" className="sr-only">
              Application status
            </label>
            <select
              id="filter-status"
              value={status}
              onChange={(e) => setStatus(e.target.value)}
              className="w-full rounded-lg border border-slate-200 bg-surface-muted/60 px-2.5 py-1.5 text-xs font-medium text-navy-900 focus:border-teal-600 focus:bg-white focus:outline-none"
            >
              <option value="">All statuses</option>
              <option value="open">Open</option>
              <option value="upcoming">Upcoming</option>
              <option value="closing_soon">Closing soon (30d)</option>
              <option value="expired">Closed / Expired</option>
            </select>
          </div>

          <div>
            <label htmlFor="filter-deadline" className="sr-only">
              Deadline on or before
            </label>
            <input
              id="filter-deadline"
              type="date"
              value={deadlineBefore}
              onChange={(e) => setDeadlineBefore(e.target.value)}
              title="Deadline on or before"
              className="w-full rounded-lg border border-slate-200 bg-surface-muted/60 px-2.5 py-1.5 text-xs font-medium text-navy-900 focus:border-teal-600 focus:bg-white focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="filter-state" className="sr-only">
              State or geography
            </label>
            <input
              id="filter-state"
              type="text"
              value={stateFilter}
              onChange={(e) => setStateFilter(e.target.value)}
              placeholder="State / Pan-India"
              className="w-full rounded-lg border border-slate-200 bg-surface-muted/60 px-2.5 py-1.5 text-xs font-medium text-navy-900 placeholder:text-slate-400 focus:border-teal-600 focus:bg-white focus:outline-none"
            />
          </div>
        </div>
      </form>

      {/* Active filter pills */}
      {activeChips.length > 0 && (
        <div
          aria-label="Active filters"
          className="flex flex-wrap items-center gap-2 text-xs"
        >
          <span className="inline-flex items-center gap-1 font-medium text-slate-500">
            <Filter className="h-3.5 w-3.5 text-teal-700" aria-hidden="true" />
            Active:
          </span>
          {activeChips.map((chip) => (
            <button
              key={chip.key}
              type="button"
              onClick={chip.onRemove}
              className="inline-flex items-center gap-1.5 rounded-full border border-teal-200 bg-teal-50 px-2.5 py-1 font-medium text-teal-900 transition-colors hover:border-teal-300 hover:bg-teal-100"
            >
              <span>{chip.label}</span>
              <X className="h-3 w-3" aria-hidden="true" />
              <span className="sr-only">Remove {chip.label}</span>
            </button>
          ))}
          <button
            type="button"
            onClick={resetFilters}
            className="inline-flex items-center gap-1 rounded-full px-2 py-1 font-medium text-slate-600 hover:bg-slate-200/70 hover:text-navy-900"
          >
            <RotateCcw className="h-3 w-3" aria-hidden="true" />
            Clear all
          </button>
        </div>
      )}
    </div>
  );
}
