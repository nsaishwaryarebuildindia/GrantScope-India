"use client";

import { useEffect, useState } from "react";
import { AdminShell } from "@/components/admin/AdminShell";
import type { AdminUser } from "@/lib/admin-api";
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

interface AdminNGODocumentRow {
  id: string;
  ngo_user_id: string;
  document_type: string;
  original_filename: string;
  content_type: string;
  file_size_bytes: number;
  security_scan_status: string;
  verification_status: string;
  verified_at: string | null;
  rejection_reason: string | null;
}

export default function AdminNGOsPage() {
  return (
    <AdminShell
      title="NGO Accounts"
      subtitle="Registered NGO portal organisations, certifications, and document review."
    >
      {(user) => <AdminNGOsContent user={user} />}
    </AdminShell>
  );
}

function AdminNGOsContent({ user }: { user: AdminUser }) {
  const canReview =
    user.role === "super_admin" || user.role === "editor" || user.role === "reviewer";

  const [rows, setRows] = useState<AdminNGORow[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [selectedNgoId, setSelectedNgoId] = useState<string | null>(null);
  const [docs, setDocs] = useState<AdminNGODocumentRow[]>([]);
  const [docLoading, setDocLoading] = useState(false);
  const [reviewMsg, setReviewMsg] = useState<string | null>(null);
  const [reasons, setReasons] = useState<Record<string, string>>({});

  async function loadNGOs() {
    const r = await fetch(`${API_BASE_URL}/api/v1/admin/ngos`, {
      credentials: "include",
      cache: "no-store",
    });
    if (!r.ok) throw new Error(`Failed (${r.status})`);
    setRows(await r.json());
  }

  useEffect(() => {
    loadNGOs().catch((e) => setError(e.message));
  }, []);

  async function openDocuments(ngoId: string) {
    setSelectedNgoId(ngoId);
    setDocLoading(true);
    setReviewMsg(null);
    const r = await fetch(`${API_BASE_URL}/api/v1/admin/ngos/${ngoId}/documents`, {
      credentials: "include",
      cache: "no-store",
    });
    setDocLoading(false);
    if (r.ok) setDocs(await r.json());
    else setReviewMsg(`Unable to load documents (${r.status}).`);
  }

  async function reviewDocument(doc: AdminNGODocumentRow, decision: "verified" | "rejected") {
    setReviewMsg(null);
    const reason = (reasons[doc.id] || "").trim();
    if (decision === "rejected" && reason.length < 3) {
      setReviewMsg("Enter a rejection reason (at least 3 characters).");
      return;
    }
    const r = await fetch(`${API_BASE_URL}/api/v1/admin/ngos/documents/${doc.id}/review`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        decision,
        rejection_reason: decision === "rejected" ? reason : undefined,
      }),
    });
    if (!r.ok) {
      const body = await r.json().catch(() => null);
      setReviewMsg(body?.detail || `Review failed (${r.status}).`);
      return;
    }
    setReviewMsg(`${doc.document_type.toUpperCase()} marked as ${decision}.`);
    if (selectedNgoId) await openDocuments(selectedNgoId);
    await loadNGOs();
  }

  async function openDownload(docId: string) {
    setReviewMsg(null);
    const r = await fetch(`${API_BASE_URL}/api/v1/admin/ngos/documents/${docId}/download-url`, {
      credentials: "include",
      cache: "no-store",
    });
    if (!r.ok) {
      const body = await r.json().catch(() => null);
      setReviewMsg(body?.detail || `Unable to generate download link (${r.status}).`);
      return;
    }
    const data = await r.json();
    window.open(data.download_url, "_blank", "noopener,noreferrer");
  }

  if (error) {
    return (
      <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
        {error}
      </div>
    );
  }

  const selectedNgo = rows.find((r) => r.id === selectedNgoId);

  return (
    <div className="space-y-6">
      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-xs">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Organisation</th>
              <th className="px-4 py-3">Contact Email</th>
              <th className="px-4 py-3">State</th>
              <th className="px-4 py-3">Certificates</th>
              <th className="px-4 py-3">Joined</th>
              <th className="px-4 py-3 text-right">Documents</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {rows.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-10 text-center text-slate-500">
                  No NGO accounts registered yet.
                </td>
              </tr>
            ) : (
              rows.map((r) => (
                <tr key={r.id}>
                  <td className="px-4 py-3 font-medium text-navy-900">
                    {r.organisation_name || r.full_name}
                  </td>
                  <td className="px-4 py-3 text-slate-600">{r.email}</td>
                  <td className="px-4 py-3 text-slate-600">{r.state || "Not specified"}</td>
                  <td className="px-4 py-3 text-xs text-slate-700">
                    {[r.has_12a && "12A", r.has_80g && "80G", r.has_csr1 && "CSR-1", r.has_fcra && "FCRA"]
                      .filter(Boolean)
                      .join(", ") || "None declared"}
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-500">{formatDateTime(r.created_at)}</td>
                  <td className="px-4 py-3 text-right">
                    <button
                      type="button"
                      onClick={() => openDocuments(r.id)}
                      className="text-xs font-semibold text-teal-700 hover:underline"
                    >
                      Review Documents
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {selectedNgoId && (
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-bold text-navy-900">
                Documents — {selectedNgo?.organisation_name || selectedNgo?.email}
              </h2>
              <p className="text-xs text-slate-500">
                Files are stored privately and have not undergone antivirus scanning.
              </p>
            </div>
            <button
              type="button"
              onClick={() => setSelectedNgoId(null)}
              className="text-xs font-semibold text-slate-600 hover:text-navy-900"
            >
              Close
            </button>
          </div>

          {reviewMsg && (
            <p className="rounded-lg border border-teal-200 bg-teal-50 px-3 py-2 text-xs font-medium text-teal-900">
              {reviewMsg}
            </p>
          )}

          {docLoading ? (
            <p className="text-xs text-slate-500">Loading documents...</p>
          ) : docs.length === 0 ? (
            <p className="text-sm text-slate-600">No registration documents uploaded yet.</p>
          ) : (
            <ul className="divide-y divide-slate-100">
              {docs.map((doc) => (
                <li key={doc.id} className="space-y-2 py-4 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <span className="font-bold uppercase text-navy-900">{doc.document_type}</span>
                      <span className="ml-2 text-slate-700">{doc.original_filename}</span>
                      <span className="ml-2 text-slate-500">
                        ({(doc.file_size_bytes / 1024).toFixed(1)} KB &middot; Scan:{" "}
                        {doc.security_scan_status})
                      </span>
                    </div>
                    <span className="rounded-full bg-slate-100 px-2.5 py-0.5 font-semibold capitalize text-slate-800">
                      {doc.verification_status}
                    </span>
                  </div>
                  {doc.rejection_reason && (
                    <p className="text-red-700">Rejection reason: {doc.rejection_reason}</p>
                  )}
                  {canReview && (
                    <div className="flex flex-wrap items-center gap-2 pt-1">
                      <button
                        type="button"
                        onClick={() => openDownload(doc.id)}
                        className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 font-semibold text-navy-900 hover:bg-slate-50"
                      >
                        Download
                      </button>
                      <button
                        type="button"
                        onClick={() => reviewDocument(doc, "verified")}
                        className="rounded-lg bg-forest-600 px-3 py-1.5 font-semibold text-white hover:bg-forest-700"
                      >
                        Verify
                      </button>
                      <input
                        value={reasons[doc.id] || ""}
                        onChange={(e) =>
                          setReasons((prev) => ({ ...prev, [doc.id]: e.target.value }))
                        }
                        placeholder="Rejection reason (required to reject)..."
                        className="min-w-[220px] flex-1 rounded-lg border border-slate-300 px-3 py-1.5"
                      />
                      <button
                        type="button"
                        onClick={() => reviewDocument(doc, "rejected")}
                        className="rounded-lg bg-red-600 px-3 py-1.5 font-semibold text-white hover:bg-red-700"
                      >
                        Reject
                      </button>
                    </div>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
