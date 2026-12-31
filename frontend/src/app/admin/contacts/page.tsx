"use client";

import { useEffect, useState, useCallback } from "react";
import { AdminShell } from "@/components/admin/AdminShell";
import { API_BASE_URL } from "@/lib/constants";
import { formatDateTime } from "@/lib/format";
import type { AdminUser } from "@/lib/admin-api";

interface ContactRow {
  id: string;
  name: string;
  email: string;
  subject: string;
  message: string;
  status: string;
  created_at: string;
}

export default function AdminContactsPage() {
  return (
    <AdminShell
      title="Contact Submissions"
      subtitle="Public inquiries, source suggestions, and correction requests."
    >
      {(user) => <ContactsContent user={user} />}
    </AdminShell>
  );
}

function ContactsContent({ user }: { user: AdminUser }) {
  const canEdit = user.role === "super_admin" || user.role === "editor";
  const [rows, setRows] = useState<ContactRow[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const r = await fetch(`${API_BASE_URL}/api/v1/admin/contacts`, {
        credentials: "include",
        cache: "no-store",
      });
      if (!r.ok) throw new Error(`Failed (${r.status})`);
      setRows(await r.json());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load contact submissions.");
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function updateStatus(id: string, status: string) {
    await fetch(`${API_BASE_URL}/api/v1/admin/contacts/${id}`, {
      method: "PATCH",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status }),
    });
    await load();
  }

  if (error) {
    return (
      <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
        {error}
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {rows.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          No contact submissions yet.
        </div>
      ) : (
        rows.map((r) => (
          <div key={r.id} className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <h2 className="text-sm font-bold text-navy-900">{r.subject}</h2>
                <p className="text-xs text-slate-600">
                  {r.name} &lt;{r.email}&gt; · {formatDateTime(r.created_at)}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-xs font-semibold capitalize text-slate-700">
                  {r.status}
                </span>
                {canEdit && r.status !== "resolved" && (
                  <button
                    type="button"
                    onClick={() => updateStatus(r.id, r.status === "new" ? "reviewed" : "resolved")}
                    className="rounded-lg border border-teal-200 bg-teal-50 px-2.5 py-1 text-xs font-semibold text-teal-900 hover:bg-teal-100"
                  >
                    {r.status === "new" ? "Mark Reviewed" : "Mark Resolved"}
                  </button>
                )}
              </div>
            </div>
            <p className="mt-3 whitespace-pre-line text-sm text-slate-700">{r.message}</p>
          </div>
        ))
      )}
    </div>
  );
}
