"use client";

import { useEffect, useState, FormEvent, useCallback } from "react";
import Link from "next/link";
import { Plus, Search, X } from "lucide-react";
import { AdminShell } from "@/components/admin/AdminShell";
import { adminApi, type AdminUser, type SourceRecord } from "@/lib/admin-api";
import { fetchCategories, fetchSectors } from "@/lib/api";
import { formatDate, formatOpportunityType } from "@/lib/format";
import type { CategoryRead, OpportunitySummary, SectorRead } from "@/lib/types";

export default function AdminOpportunitiesPage() {
  return (
    <AdminShell
      title="Opportunity Management"
      subtitle="Create, review, approve, reject, and publish opportunities."
    >
      {(user) => <OpportunitiesContent user={user} />}
    </AdminShell>
  );
}

function OpportunitiesContent({ user }: { user: AdminUser }) {
  const canEdit = user.role === "super_admin" || user.role === "editor";
  const [items, setItems] = useState<OpportunitySummary[]>([]);
  const [total, setTotal] = useState(0);
  const [q, setQ] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [approvalFilter, setApprovalFilter] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [sourceFilter, setSourceFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [sectorFilter, setSectorFilter] = useState("");
  const [sources, setSources] = useState<SourceRecord[]>([]);
  const [categories, setCategories] = useState<CategoryRead[]>([]);
  const [sectors, setSectors] = useState<SectorRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showCreate, setShowCreate] = useState(false);

  const [newTitle, setNewTitle] = useState("");
  const [newOrg, setNewOrg] = useState("");
  const [newSourceUrl, setNewSourceUrl] = useState("");
  const [newType, setNewType] = useState("csr_funding");
  const [creating, setCreating] = useState(false);
  const [createMsg, setCreateMsg] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    Promise.all([
      adminApi.listSources(),
      fetchCategories(),
      fetchSectors(),
    ]).then(([srcRes, catRes, secRes]) => {
      if (!active) return;
      if (srcRes.data) setSources(srcRes.data);
      if (catRes.data) setCategories(catRes.data);
      if (secRes.data) setSectors(secRes.data);
    });
    return () => {
      active = false;
    };
  }, []);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    const res = await adminApi.listOpportunities({
      q: q.trim() || undefined,
      status: statusFilter || undefined,
      approval_status: approvalFilter || undefined,
      opportunity_type: typeFilter || undefined,
      source_id: sourceFilter || undefined,
      category: categoryFilter || undefined,
      sector: sectorFilter || undefined,
      page: 1,
      page_size: 25,
    });
    setLoading(false);
    if (res.data) {
      setItems(res.data.items);
      setTotal(res.data.total);
    } else {
      setError(res.error || "Failed to load opportunities.");
    }
  }, [q, statusFilter, approvalFilter, typeFilter, sourceFilter, categoryFilter, sectorFilter]);

  const hasActiveFilters = Boolean(
    q.trim() ||
      statusFilter ||
      approvalFilter ||
      typeFilter ||
      sourceFilter ||
      categoryFilter ||
      sectorFilter
  );

  function clearFilters() {
    setQ("");
    setStatusFilter("");
    setApprovalFilter("");
    setTypeFilter("");
    setSourceFilter("");
    setCategoryFilter("");
    setSectorFilter("");
  }

  useEffect(() => {
    load();
  }, [load]);

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    setCreating(true);
    setCreateMsg(null);
    const res = await adminApi.createOpportunity({
      title: newTitle.trim(),
      organisation_name_raw: newOrg.trim() || undefined,
      original_source_url: newSourceUrl.trim(),
      opportunity_type: newType,
    });
    setCreating(false);
    if (res.error) {
      setCreateMsg(res.error);
      return;
    }
    setNewTitle("");
    setNewOrg("");
    setNewSourceUrl("");
    setShowCreate(false);
    await load();
  }

  return (
    <div className="space-y-5">
      <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-4">
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="search"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Search title or organisation..."
              className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-teal-600 focus:outline-none"
            />
          </div>
          {canEdit && (
            <button
              type="button"
              onClick={() => setShowCreate((v) => !v)}
              className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-navy-900 px-4 py-2 text-sm font-semibold text-white hover:bg-navy-800"
            >
              <Plus className="h-4 w-4" />
              Add Opportunity
            </button>
          )}
        </div>
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-5">
          <select
            aria-label="Filter by status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-xs focus:border-teal-600 focus:outline-none"
          >
            <option value="">All statuses</option>
            <option value="discovered">Discovered</option>
            <option value="needs_verification">Needs verification</option>
            <option value="approved">Approved</option>
            <option value="upcoming">Upcoming</option>
            <option value="published">Published</option>
            <option value="rejected">Rejected</option>
            <option value="expired">Expired</option>
          </select>
          <select
            aria-label="Filter by approval status"
            value={approvalFilter}
            onChange={(e) => setApprovalFilter(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-xs focus:border-teal-600 focus:outline-none"
          >
            <option value="">All approval states</option>
            <option value="pending">Pending approval</option>
            <option value="approved">Approved</option>
            <option value="changes_requested">Changes requested</option>
            <option value="rejected">Rejected</option>
          </select>
          <select
            aria-label="Filter by funding type"
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-xs focus:border-teal-600 focus:outline-none"
          >
            <option value="">All funding types</option>
            <option value="csr_funding">CSR Funding</option>
            <option value="government_grant">Government Grant</option>
            <option value="foundation_grant">Foundation Grant</option>
            <option value="fellowship">Fellowship</option>
            <option value="tender">Tender</option>
            <option value="rfp">RFP</option>
            <option value="call_for_proposals">Call for Proposals</option>
            <option value="subsidy">Subsidy</option>
            <option value="other">Other</option>
          </select>
          <select
            aria-label="Filter by source"
            value={sourceFilter}
            onChange={(e) => setSourceFilter(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-xs focus:border-teal-600 focus:outline-none"
          >
            <option value="">All sources</option>
            {sources.map((src) => (
              <option key={src.id} value={src.id}>
                {src.source_name}
              </option>
            ))}
          </select>
          <div className="flex gap-2">
            <select
              aria-label="Filter by category"
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              className="w-1/2 rounded-lg border border-slate-300 px-2 py-2 text-xs focus:border-teal-600 focus:outline-none"
            >
              <option value="">Category</option>
              {categories.map((cat) => (
                <option key={cat.id} value={cat.slug}>
                  {cat.name}
                </option>
              ))}
            </select>
            <select
              aria-label="Filter by sector"
              value={sectorFilter}
              onChange={(e) => setSectorFilter(e.target.value)}
              className="w-1/2 rounded-lg border border-slate-300 px-2 py-2 text-xs focus:border-teal-600 focus:outline-none"
            >
              <option value="">Sector</option>
              {sectors.map((sec) => (
                <option key={sec.id} value={sec.slug}>
                  {sec.name}
                </option>
              ))}
            </select>
          </div>
        </div>
        {hasActiveFilters && (
          <div className="flex justify-end">
            <button
              type="button"
              onClick={clearFilters}
              className="inline-flex items-center gap-1 text-xs font-semibold text-teal-700 hover:underline"
            >
              <X className="h-3.5 w-3.5" />
              Clear filters
            </button>
          </div>
        )}
      </div>

      {showCreate && canEdit && (
        <form
          onSubmit={handleCreate}
          className="rounded-xl border border-teal-200 bg-white p-5 shadow-xs space-y-4"
        >
          <h2 className="text-sm font-bold text-navy-900">
            Create Opportunity Draft (requires approval before publishing)
          </h2>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <input
              required
              value={newTitle}
              onChange={(e) => setNewTitle(e.target.value)}
              placeholder="Opportunity title *"
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              value={newOrg}
              onChange={(e) => setNewOrg(e.target.value)}
              placeholder="Funding organisation"
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              required
              type="url"
              value={newSourceUrl}
              onChange={(e) => setNewSourceUrl(e.target.value)}
              placeholder="Official source URL (https://...) *"
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <select
              value={newType}
              onChange={(e) => setNewType(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="csr_funding">CSR Funding</option>
              <option value="government_grant">Government Grant</option>
              <option value="foundation_grant">Foundation Grant</option>
              <option value="fellowship">Fellowship</option>
              <option value="tender">Tender</option>
              <option value="rfp">RFP</option>
              <option value="call_for_proposals">Call for Proposals</option>
              <option value="subsidy">Subsidy</option>
              <option value="other">Other</option>
            </select>
          </div>
          {createMsg && (
            <p className="text-xs font-medium text-red-700">{createMsg}</p>
          )}
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowCreate(false)}
              className="rounded-lg border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={creating}
              className="rounded-lg bg-forest-600 px-4 py-2 text-xs font-semibold text-white hover:bg-forest-700 disabled:opacity-60"
            >
              {creating ? "Saving..." : "Save Draft"}
            </button>
          </div>
        </form>
      )}

      {error && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
          {error}
        </div>
      )}

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
        <div className="border-b border-slate-100 px-4 py-3 text-xs font-medium text-slate-500">
          {total} total {total === 1 ? "record" : "records"}
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">Title</th>
                <th className="px-4 py-3">Type</th>
                <th className="px-4 py-3">Organisation</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Deadline</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-slate-500">
                    Loading opportunities...
                  </td>
                </tr>
              ) : items.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-10 text-center text-slate-500">
                    No opportunities found in the database.
                  </td>
                </tr>
              ) : (
                items.map((opp) => (
                  <tr key={opp.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 font-medium text-navy-900">
                      {opp.title}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">
                      {formatOpportunityType(opp.opportunity_type)}
                    </td>
                    <td className="px-4 py-3 text-slate-600">
                      {opp.organisation?.name || opp.organisation_name || "Not specified"}
                    </td>
                    <td className="px-4 py-3">
                      <span className="inline-flex rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-xs font-medium capitalize text-slate-700">
                        {opp.status.replace(/_/g, " ")}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-slate-600">
                      {formatDate(opp.application_deadline)}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <Link
                        href={`/admin/opportunities/${opp.id}`}
                        className="text-xs font-semibold text-teal-700 hover:underline"
                      >
                        Review &rarr;
                      </Link>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
