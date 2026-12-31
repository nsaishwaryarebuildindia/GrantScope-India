"use client";

import { useEffect, useState, useCallback } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, CheckCircle2, ExternalLink, Pencil, XCircle } from "lucide-react";
import { AdminShell } from "@/components/admin/AdminShell";
import { PendingChangeCard } from "@/components/admin/PendingChangeCard";
import {
  adminApi,
  type AdminOpportunityDetailResponse,
  type AdminUser,
} from "@/lib/admin-api";
import { formatDate, formatDateTime, formatFundingAmount, formatOpportunityType } from "@/lib/format";

export default function AdminOpportunityReviewPage() {
  const params = useParams<{ id: string }>();
  const oppId = params?.id ?? "";

  return (
    <AdminShell
      title="Review Opportunity"
      subtitle="Verify source details, approve, reject, or publish."
    >
      {(user) => <OpportunityReviewContent oppId={oppId} user={user} />}
    </AdminShell>
  );
}

function OpportunityReviewContent({
  oppId,
  user,
}: {
  oppId: string;
  user: AdminUser;
}) {
  const canReview =
    user.role === "super_admin" ||
    user.role === "editor" ||
    user.role === "reviewer";
  const canPublish = user.role === "super_admin" || user.role === "editor";

  const [data, setData] = useState<AdminOpportunityDetailResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [actionMsg, setActionMsg] = useState<string | null>(null);
  const [notes, setNotes] = useState("");
  const [rejectReason, setRejectReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [editing, setEditing] = useState(false);
  const [editForm, setEditForm] = useState({
    title: "",
    opportunity_type: "other",
    funding_amount_text: "",
    funding_amount_min: "",
    funding_amount_max: "",
    opening_date: "",
    application_deadline: "",
    eligible_applicants: "",
    registration_requirements: "",
    official_application_url: "",
    original_source_url: "",
  });

  const load = useCallback(async () => {
    if (!oppId) return;
    const res = await adminApi.getOpportunity(oppId);
    if (res.data) {
      setData(res.data);
      const o = res.data.opportunity;
      setEditForm({
        title: o.title || "",
        opportunity_type: o.opportunity_type || "other",
        funding_amount_text: o.funding_amount_text || "",
        funding_amount_min:
          o.funding_amount_min !== null && o.funding_amount_min !== undefined
            ? String(o.funding_amount_min)
            : "",
        funding_amount_max:
          o.funding_amount_max !== null && o.funding_amount_max !== undefined
            ? String(o.funding_amount_max)
            : "",
        opening_date: o.opening_date || "",
        application_deadline: o.application_deadline || "",
        eligible_applicants: o.eligible_applicants || "",
        registration_requirements: o.registration_requirements || "",
        official_application_url: o.official_application_url || "",
        original_source_url: o.original_source_url || "",
      });
    } else setError(res.error || "Unable to load opportunity.");
  }, [oppId]);

  useEffect(() => {
    load();
  }, [load]);

  async function saveEdits() {
    if (!data) return;
    setBusy(true);
    setActionMsg(null);
    const payload: Record<string, unknown> = {
      title: editForm.title.trim(),
      opportunity_type: editForm.opportunity_type,
      funding_amount_text: editForm.funding_amount_text.trim() || null,
      funding_amount_min: editForm.funding_amount_min.trim()
        ? Number(editForm.funding_amount_min)
        : null,
      funding_amount_max: editForm.funding_amount_max.trim()
        ? Number(editForm.funding_amount_max)
        : null,
      opening_date: editForm.opening_date.trim() || null,
      application_deadline: editForm.application_deadline.trim() || null,
      eligible_applicants: editForm.eligible_applicants.trim() || null,
      registration_requirements: editForm.registration_requirements.trim() || null,
      official_application_url: editForm.official_application_url.trim() || null,
      original_source_url: editForm.original_source_url.trim(),
    };
    const res = await adminApi.updateOpportunity(data.opportunity.id, payload);
    setBusy(false);
    if (res.data) {
      setData(res.data);
      setEditing(false);
      setActionMsg("Opportunity details updated.");
    } else {
      setActionMsg(res.error || "Failed to update opportunity details.");
    }
  }

  async function runAction(fn: () => Promise<{ data: AdminOpportunityDetailResponse | null; error: string | null }>, okLabel: string) {
    setBusy(true);
    setActionMsg(null);
    const res = await fn();
    setBusy(false);
    if (res.data) {
      setData(res.data);
      setActionMsg(okLabel);
    } else {
      setActionMsg(res.error || "Action failed.");
    }
  }

  if (error) {
    return (
      <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
        {error}
      </div>
    );
  }
  if (!data) {
    return <p className="text-sm text-slate-500">Loading opportunity...</p>;
  }

  const opp = data.opportunity;
  const pendingChange = data.verification_history.find(
    (rec) =>
      rec.decision === "needs_changes" &&
      rec.field_diff &&
      rec.field_diff.resolution !== "approved" &&
      rec.field_diff.resolution !== "dismissed"
  );

  return (
    <div className="space-y-6">
      <Link
        href="/admin/opportunities"
        className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600 hover:text-navy-900"
      >
        <ArrowLeft className="h-4 w-4" />
        Back to opportunities
      </Link>

      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="text-xl font-bold text-navy-900">{opp.title}</h2>
            <p className="mt-1 text-sm text-slate-600">
              {opp.organisation?.name || opp.organisation_name || "Not specified"}
            </p>
          </div>
          <div className="flex flex-wrap gap-2 text-xs font-semibold">
            <span className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 capitalize">
              Status: {opp.status.replace(/_/g, " ")}
            </span>
            <span className="rounded-full border border-teal-200 bg-teal-50 px-3 py-1 capitalize text-teal-900">
              Approval: {opp.admin_approval_status.replace(/_/g, " ")}
            </span>
          </div>
        </div>

        <dl className="grid grid-cols-1 gap-3 border-t border-slate-100 pt-4 text-sm sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <dt className="text-xs text-slate-500">Opportunity Type</dt>
            <dd className="font-medium text-navy-900">
              {formatOpportunityType(opp.opportunity_type)}
            </dd>
          </div>
          <div>
            <dt className="text-xs text-slate-500">Funding Amount</dt>
            <dd className="font-medium text-navy-900 break-words">
              {formatFundingAmount(
                opp.funding_amount_text,
                opp.funding_amount_min,
                opp.funding_amount_max,
                opp.currency
              )}
            </dd>
          </div>
          <div>
            <dt className="text-xs text-slate-500">Deadline</dt>
            <dd className="font-medium text-navy-900">
              {formatDate(opp.application_deadline)}
            </dd>
          </div>
          <div>
            <dt className="text-xs text-slate-500">Last Verified</dt>
            <dd className="font-medium text-navy-900">
              {formatDateTime(opp.last_verified_at)}
            </dd>
          </div>
          <div>
            <dt className="text-xs text-slate-500">Financial Year</dt>
            <dd className="font-medium text-navy-900">
              {opp.financial_year || "Not specified"}
            </dd>
          </div>
          <div className="sm:col-span-2 lg:col-span-3">
            <dt className="text-xs text-slate-500">Eligible Applicants</dt>
            <dd className="mt-0.5 whitespace-pre-line break-words text-sm text-navy-900">
              {opp.eligible_applicants || "Not specified"}
            </dd>
          </div>
          <div className="sm:col-span-2 lg:col-span-4">
            <dt className="text-xs text-slate-500">Registration Requirements</dt>
            <dd className="mt-0.5 whitespace-pre-line break-words text-sm text-navy-900">
              {opp.registration_requirements || "Not specified"}
            </dd>
          </div>
        </dl>

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4 text-xs">
          <div className="flex flex-wrap gap-3">
            <a
              href={opp.original_source_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 break-all font-semibold text-teal-700 hover:underline"
            >
              Inspect Original Source <ExternalLink className="h-3.5 w-3.5 shrink-0" />
            </a>
            {opp.official_application_url && (
              <a
                href={opp.official_application_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 break-all font-semibold text-navy-900 hover:underline"
              >
                Application URL <ExternalLink className="h-3.5 w-3.5 shrink-0" />
              </a>
            )}
          </div>
          {canPublish && (
            <button
              type="button"
              onClick={() => setEditing((v) => !v)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 font-semibold text-navy-900 hover:bg-slate-50"
            >
              <Pencil className="h-3.5 w-3.5" />
              {editing ? "Close Editor" : "Edit Extracted Details"}
            </button>
          )}
        </div>
      </div>

      {/* Inline Editor for Extracted Details */}
      {canPublish && editing && (
        <div className="rounded-xl border border-teal-200 bg-white p-6 shadow-xs space-y-4">
          <h3 className="text-sm font-bold text-navy-900">
            Edit Extracted Opportunity Details
          </h3>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <label className="text-xs font-medium text-slate-700 sm:col-span-2">
              Title
              <input
                value={editForm.title}
                onChange={(e) => setEditForm((f) => ({ ...f, title: e.target.value }))}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </label>
            <label className="text-xs font-medium text-slate-700">
              Opportunity Type
              <select
                value={editForm.opportunity_type}
                onChange={(e) =>
                  setEditForm((f) => ({ ...f, opportunity_type: e.target.value }))
                }
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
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
            </label>
            <label className="text-xs font-medium text-slate-700">
              Funding Amount Text
              <input
                value={editForm.funding_amount_text}
                onChange={(e) =>
                  setEditForm((f) => ({ ...f, funding_amount_text: e.target.value }))
                }
                placeholder="e.g. Rs. 10 lakh per year"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </label>
            <label className="text-xs font-medium text-slate-700">
              Minimum Funding (INR)
              <input
                type="number"
                min="0"
                value={editForm.funding_amount_min}
                onChange={(e) =>
                  setEditForm((f) => ({ ...f, funding_amount_min: e.target.value }))
                }
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </label>
            <label className="text-xs font-medium text-slate-700">
              Maximum Funding (INR)
              <input
                type="number"
                min="0"
                value={editForm.funding_amount_max}
                onChange={(e) =>
                  setEditForm((f) => ({ ...f, funding_amount_max: e.target.value }))
                }
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </label>
            <label className="text-xs font-medium text-slate-700">
              Opening Date
              <input
                type="date"
                value={editForm.opening_date}
                onChange={(e) =>
                  setEditForm((f) => ({ ...f, opening_date: e.target.value }))
                }
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </label>
            <label className="text-xs font-medium text-slate-700">
              Application Deadline
              <input
                type="date"
                value={editForm.application_deadline}
                onChange={(e) =>
                  setEditForm((f) => ({ ...f, application_deadline: e.target.value }))
                }
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </label>
            <label className="text-xs font-medium text-slate-700 sm:col-span-2">
              Official Application URL
              <input
                type="url"
                value={editForm.official_application_url}
                onChange={(e) =>
                  setEditForm((f) => ({
                    ...f,
                    official_application_url: e.target.value,
                  }))
                }
                placeholder="https://..."
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </label>
            <label className="text-xs font-medium text-slate-700 sm:col-span-2">
              Original Source URL
              <input
                type="url"
                value={editForm.original_source_url}
                onChange={(e) =>
                  setEditForm((f) => ({ ...f, original_source_url: e.target.value }))
                }
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </label>
            <label className="text-xs font-medium text-slate-700 sm:col-span-2">
              Eligible Applicants
              <textarea
                rows={2}
                value={editForm.eligible_applicants}
                onChange={(e) =>
                  setEditForm((f) => ({ ...f, eligible_applicants: e.target.value }))
                }
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </label>
            <label className="text-xs font-medium text-slate-700 sm:col-span-2">
              Registration Requirements
              <textarea
                rows={2}
                value={editForm.registration_requirements}
                onChange={(e) =>
                  setEditForm((f) => ({
                    ...f,
                    registration_requirements: e.target.value,
                  }))
                }
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </label>
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setEditing(false)}
              className="rounded-lg border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700"
            >
              Cancel
            </button>
            <button
              type="button"
              disabled={busy || editForm.title.trim().length < 3}
              onClick={saveEdits}
              className="rounded-lg bg-teal-700 px-4 py-2 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
            >
              {busy ? "Saving..." : "Save Changes"}
            </button>
          </div>
        </div>
      )}

      {/* Pending Detected Change Review */}
      {pendingChange?.field_diff && (
        <PendingChangeCard
          opportunityId={opp.id}
          opportunityTitle={opp.title}
          opportunityStatus={opp.status}
          originalSourceUrl={opp.original_source_url}
          detectedAt={pendingChange.created_at}
          fieldDiff={pendingChange.field_diff}
          canReview={canReview}
          showDetailLink={false}
          onApproved={(updated) => {
            setData(updated);
            setActionMsg("Detected changes approved and applied. Opportunity and audit history refreshed.");
          }}
          onDismissed={(_id, updated) => {
            setData(updated);
            setActionMsg("Detected changes dismissed. Original opportunity preserved.");
          }}
        />
      )}

      {/* Review & Publishing Actions */}
      {(canReview || canPublish) && (
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs space-y-4">
          <h3 className="text-sm font-bold text-navy-900">
            Verification &amp; Publishing Controls
          </h3>
          <textarea
            rows={2}
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Verification notes (optional for approval)..."
            className="w-full rounded-lg border border-slate-300 p-2.5 text-sm"
          />

          <div className="flex flex-wrap gap-2">
            {canReview && (
              <button
                type="button"
                disabled={busy}
                onClick={() =>
                  runAction(
                    () =>
                      adminApi.approveOpportunity(opp.id, {
                        notes: notes || undefined,
                        source_authentic: true,
                        deadline_verified: true,
                      }),
                    "Opportunity approved."
                  )
                }
                className="inline-flex items-center gap-1.5 rounded-lg bg-forest-600 px-4 py-2 text-xs font-semibold text-white hover:bg-forest-700 disabled:opacity-60"
              >
                <CheckCircle2 className="h-4 w-4" />
                Approve
              </button>
            )}
            {canPublish && opp.status !== "published" && (
              <button
                type="button"
                disabled={busy || opp.admin_approval_status !== "approved"}
                onClick={() =>
                  runAction(() => adminApi.publishOpportunity(opp.id), "Opportunity published.")
                }
                className="rounded-lg bg-navy-900 px-4 py-2 text-xs font-semibold text-white hover:bg-navy-800 disabled:cursor-not-allowed disabled:opacity-50"
              >
                Publish to Public Site
              </button>
            )}
            {canPublish && opp.status === "published" && (
              <button
                type="button"
                disabled={busy}
                onClick={() =>
                  runAction(
                    () => adminApi.unpublishOpportunity(opp.id),
                    "Opportunity unpublished."
                  )
                }
                className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-navy-900 hover:bg-slate-50"
              >
                Unpublish
              </button>
            )}
          </div>

          {canReview && (
            <div className="flex flex-col gap-2 border-t border-slate-100 pt-4 sm:flex-row">
              <input
                value={rejectReason}
                onChange={(e) => setRejectReason(e.target.value)}
                placeholder="Reason for rejection (required to reject)..."
                className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-xs"
              />
              <button
                type="button"
                disabled={busy || rejectReason.trim().length < 3}
                onClick={() =>
                  runAction(
                    () => adminApi.rejectOpportunity(opp.id, rejectReason.trim()),
                    "Opportunity rejected."
                  )
                }
                className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-red-600 px-4 py-2 text-xs font-semibold text-white hover:bg-red-700 disabled:opacity-50"
              >
                <XCircle className="h-4 w-4" />
                Reject
              </button>
            </div>
          )}

          {actionMsg && (
            <p className="text-xs font-semibold text-teal-800">{actionMsg}</p>
          )}
        </div>
      )}

      {/* Verification History */}
      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
        <h3 className="mb-3 text-sm font-bold text-navy-900">
          Verification History
        </h3>
        {data.verification_history.length === 0 ? (
          <p className="text-xs text-slate-500">No verification records yet.</p>
        ) : (
          <ul className="space-y-2.5 text-xs">
            {data.verification_history.map((rec) => (
              <li
                key={rec.id}
                className="rounded-lg border border-slate-100 bg-surface-muted/70 p-3"
              >
                <div className="flex items-center justify-between font-semibold text-navy-900">
                  <span className="capitalize">
                    {rec.decision.replace(/_/g, " ")} ({rec.verifier_type})
                  </span>
                  <span className="font-normal text-slate-500">
                    {formatDateTime(rec.created_at)}
                  </span>
                </div>
                {rec.notes && (
                  <p className="mt-1 text-slate-600">{rec.notes}</p>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
