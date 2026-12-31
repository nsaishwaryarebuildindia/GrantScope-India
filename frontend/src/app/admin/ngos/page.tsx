"use client";

import { useEffect, useState } from "react";
import { AdminShell } from "@/components/admin/AdminShell";
import { API_BASE_URL } from "@/lib/constants";
import { formatDateTime } from "@/lib/format";

interface AdminNGORow {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  organisation_name: string | null;
  state: string | null;
  has_12a: boolean;
  has_80g: boolean;
  has_csr1: boolean;
  has_fcra: boolean;
  created_at: string;
}

export default function AdminNGOsPage() {
  return (
    <AdminShell
      title="NGO Accounts"
      subtitle="Registered NGO portal organisations and their certification flags."
    >
      {() => <AdminNGOsContent />}
    </AdminShell>
  );
}

function AdminNGOsContent() {
  const [rows, setRows] = useState<AdminNGORow[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch(`${API_BASE_URL}/api/v1/admin/ngos`, { credentials: "include", cache: "no-store" })
      .then(async (r) => {
        if (!r.ok) throw new Error(`Failed (${r.status})`);
        setRows(await r.json());
      })
      .catch((e) => setError(e.message));
  }, []);

  if (error) {
    return <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">{error}</div>;
  }

  return (
    <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-xs">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase text-slate-500">
          <tr>
            <th className="px-4 py-3">Organisation</th>
            <th className="px-4 py-3">Contact Email</th>
            <th className="px-4 py-3">State</th>
            <th className="px-4 py-3">Certificates</th>
            <th className="px-4 py-3">Joined</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {rows.length === 0 ? (
            <tr>
              <td colSpan={5} className="px-4 py-10 text-center text-slate-500">
                No NGO accounts registered yet.
              </td>
            </tr>
          ) : (
            rows.map((r) => (
              <tr key={r.id}>
                <td className="px-4 py-3 font-medium text-navy-900">{r.organisation_name || r.full_name}</td>
                <td className="px-4 py-3 text-slate-600">{r.email}</td>
                <td className="px-4 py-3 text-slate-600">{r.state || "Not specified"}</td>
                <td className="px-4 py-3 text-xs text-slate-700">
                  {[r.has_12a && "12A", r.has_80g && "80G", r.has_csr1 && "CSR-1", r.has_fcra && "FCRA"]
                    .filter(Boolean)
                    .join(", ") || "None declared"}
                </td>
                <td className="px-4 py-3 text-xs text-slate-500">{formatDateTime(r.created_at)}</td>
              </tr>
            ))
          )}
        </tbody>
      </table>
    </div>
  );
}
