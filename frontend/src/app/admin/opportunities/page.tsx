"use client";

import { useEffect, useState, FormEvent, useCallback } from "react";
import Link from "next/link";
import { Plus, Search } from "lucide-react";
import { AdminShell } from "@/components/admin/AdminShell";
import { adminApi, type AdminUser } from "@/lib/admin-api";
import { formatDate } from "@/lib/format";
import type { OpportunitySummary } from "@/lib/types";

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
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showCreate, setShowCreate] = useState(false);

  const [newTitle, setNewTitle] = useState("");
  const [newOrg, setNewOrg] = useState("");
  const [newSourceUrl, setNewSourceUrl] = useState("");
  const [newType, setNewType] = useState("csr_funding");
  const [creating, setCreating] = useState(false);
  const [createMsg, setCreateMsg] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    const res = await adminApi.listOpportunities({
      q: q.trim() || undefined,
      status: statusFilter || undefined,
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
  }, [q, statusFilter]);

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
      <div className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-1 flex-col gap-2 sm:flex-row sm:items-center">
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
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none"
          >
            <option value="">All statuses</option>
            <option value="discovered">Discovered</option>
            <option value="needs_verification">Needs verification</option>
            <option value="approved">Approved</option>
            <option value="published">Published</option>
            <option value="rejected">Rejected</option>
            <option value="expired">Expired</option>
          </select>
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
                <th className="px-4 py-3">Organisation</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Deadline</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan={5} className="px-4 py-8 text-center text-slate-500">
                    Loading opportunities...
                  </td>
                </tr>
              ) : items.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-4 py-10 text-center text-slate-500">
                    No opportunities found in the database.
                  </td>
                </tr>
              ) : (
                items.map((opp) => (
                  <tr key={opp.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 font-medium text-navy-900">
                      {opp.title}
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
