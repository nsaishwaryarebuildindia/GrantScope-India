"use client";

import { useEffect, useState, FormEvent, useCallback } from "react";
import { Plus } from "lucide-react";
import { AdminShell } from "@/components/admin/AdminShell";
import { adminApi, type AdminUser, type SourceRecord } from "@/lib/admin-api";
import { formatDateTime } from "@/lib/format";

export default function AdminSourcesPage() {
  return (
    <AdminShell
      title="Source Management"
      subtitle="Register and manage official websites, feeds, and portals."
    >
      {(user) => <SourcesContent user={user} />}
    </AdminShell>
  );
}

function SourcesContent({ user }: { user: AdminUser }) {
  const canEdit = user.role === "super_admin" || user.role === "editor";
  const [sources, setSources] = useState<SourceRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showAdd, setShowAdd] = useState(false);

  const [name, setName] = useState("");
  const [url, setUrl] = useState("");
  const [type, setType] = useState("govt_website");
  const [method, setMethod] = useState("http_html");
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    const res = await adminApi.listSources();
    setLoading(false);
    if (res.data) setSources(res.data);
    else setError(res.error || "Unable to load sources.");
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function handleAdd(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    setMsg(null);
    const res = await adminApi.createSource({
      source_name: name.trim(),
      source_url: url.trim(),
      source_type: type,
      monitoring_method: method,
    });
    setSaving(false);
    if (res.error) {
      setMsg(res.error);
      return;
    }
    setName("");
    setUrl("");
    setShowAdd(false);
    await load();
  }

  async function toggleActive(src: SourceRecord) {
    await adminApi.updateSource(src.id, { is_active: !src.is_active });
    await load();
  }

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <p className="text-sm text-slate-600">
          Automated scraping and AI extraction are intentionally disabled until Stages 4–5.
        </p>
        {canEdit && (
          <button
            type="button"
            onClick={() => setShowAdd((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-navy-900 px-4 py-2 text-sm font-semibold text-white hover:bg-navy-800"
          >
            <Plus className="h-4 w-4" />
            Add Source
          </button>
        )}
      </div>

      {showAdd && canEdit && (
        <form
          onSubmit={handleAdd}
          className="rounded-xl border border-teal-200 bg-white p-5 space-y-3"
        >
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <input
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Source name *"
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              required
              type="url"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="https://official-source.gov.in/..."
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <select
              value={type}
              onChange={(e) => setType(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="govt_website">Government Website</option>
              <option value="ministry">Ministry</option>
              <option value="grant_portal">Grant Portal</option>
              <option value="corporate_csr">Corporate CSR</option>
              <option value="foundation">Foundation</option>
              <option value="rss_feed">RSS Feed</option>
              <option value="atom_feed">Atom Feed</option>
            </select>
            <select
              value={method}
              onChange={(e) => setMethod(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="http_html">HTTP / HTML</option>
              <option value="rss">RSS / Atom</option>
              <option value="pdf">PDF</option>
              <option value="playwright">Playwright (permitted)</option>
              <option value="api">Authorized API</option>
            </select>
          </div>
          {msg && <p className="text-xs font-medium text-red-700">{msg}</p>}
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowAdd(false)}
              className="rounded-lg border border-slate-300 px-4 py-2 text-xs font-semibold"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="rounded-lg bg-forest-600 px-4 py-2 text-xs font-semibold text-white"
            >
              {saving ? "Saving..." : "Register Source"}
            </button>
          </div>
        </form>
      )}

      {error && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
          {error}
        </div>
      )}

      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-xs">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-500">
            <tr>
              <th className="px-4 py-3">Source Name</th>
              <th className="px-4 py-3">Type / Method</th>
              <th className="px-4 py-3">Last Checked</th>
              <th className="px-4 py-3">Status</th>
              {canEdit && <th className="px-4 py-3 text-right">Action</th>}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {loading ? (
              <tr>
                <td colSpan={5} className="px-4 py-8 text-center text-slate-500">
                  Loading sources...
                </td>
              </tr>
            ) : sources.length === 0 ? (
              <tr>
                <td colSpan={5} className="px-4 py-10 text-center text-slate-500">
                  No official sources registered yet.
                </td>
              </tr>
            ) : (
              sources.map((src) => (
                <tr key={src.id}>
                  <td className="px-4 py-3">
                    <p className="font-medium text-navy-900">{src.source_name}</p>
                    <p className="truncate text-xs text-slate-500">{src.source_url}</p>
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-600">
                    {src.source_type} / {src.monitoring_method}
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-600">
                    <p>{formatDateTime(src.last_checked_at)}</p>
                    {src.consecutive_failures > 0 && (
                      <p className="font-semibold text-red-700">
                        {src.consecutive_failures} failure{src.consecutive_failures === 1 ? "" : "s"}
                      </p>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`inline-flex rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
                        src.is_active
                          ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                          : "border-slate-200 bg-slate-100 text-slate-600"
                      }`}
                    >
                      {src.is_active ? "Active" : "Paused"}
                    </span>
                  </td>
                  {canEdit && (
                    <td className="px-4 py-3 text-right space-x-3">
                      <button
                        type="button"
                        onClick={async () => {
                          await fetch(
                            `${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}/api/v1/admin/sources/${src.id}/run`,
                            { method: "POST", credentials: "include" }
                          );
                          await load();
                        }}
                        className="text-xs font-semibold text-navy-900 hover:underline"
                      >
                        Run Check
                      </button>
                      <button
                        type="button"
                        onClick={() => toggleActive(src)}
                        className="text-xs font-semibold text-teal-700 hover:underline"
                      >
                        {src.is_active ? "Disable" : "Enable"}
                      </button>
                      <button
                        type="button"
                        onClick={async () => {
                          if (!window.confirm(`Delete source "${src.source_name}"?`)) return;
                          await fetch(
                            `${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}/api/v1/admin/sources/${src.id}`,
                            { method: "DELETE", credentials: "include" }
                          );
                          await load();
                        }}
                        className="text-xs font-semibold text-red-700 hover:underline"
                      >
                        Delete
                      </button>
                    </td>
                  )}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
