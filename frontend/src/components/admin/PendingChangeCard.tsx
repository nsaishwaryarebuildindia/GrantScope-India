"use client";

import { useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  CheckCircle2,
  ExternalLink,
  FileText,
  GitCompareArrows,
  XCircle,
} from "lucide-react";
import {
  adminApi,
  type AdminOpportunityDetailResponse,
  type ChangeFieldDiff,
} from "@/lib/admin-api";
import { formatDateTime } from "@/lib/format";

interface PendingChangeCardProps {
  opportunityId: string;
  opportunityTitle: string;
  opportunityStatus: string;
  originalSourceUrl: string;
  detectedAt: string;
  fieldDiff: ChangeFieldDiff;
  canReview: boolean;
  showDetailLink?: boolean;
  onApproved?: (updated: AdminOpportunityDetailResponse) => void;
  onDismissed?: (opportunityId: string, updated: AdminOpportunityDetailResponse) => void;
}

const FIELD_LABELS: Record<string, string> = {
  application_deadline: "Application Deadline",
  opening_date: "Opening Date",
  announcement_date: "Announcement Date",
  eligible_applicants: "Eligibility Criteria",
  funding_amount_text: "Funding Amount",
  registration_requirements: "Registration Requirements",
  short_description: "Summary / Description",
  inspected_pdfs: "Linked PDFs",
};

const HIGHLIGHT_FIELDS = new Set([
  "application_deadline",
  "eligible_applicants",
  "funding_amount_text",
  "inspected_pdfs",
]);

function formatDiffValue(val: unknown): string {
  if (val === null || val === undefined || val === "") return "Not specified";
  if (Array.isArray(val)) return val.length > 0 ? val.join("\n") : "None";
  return String(val);
}

export function PendingChangeCard({
  opportunityId,
  opportunityTitle,
  opportunityStatus,
  originalSourceUrl,
  detectedAt,
  fieldDiff,
  canReview,
  showDetailLink = true,
  onApproved,
  onDismissed,
}: PendingChangeCardProps) {
  const [confirmMode, setConfirmMode] = useState<"none" | "approve" | "dismiss">("none");
  const [notes, setNotes] = useState("");
  const [dismissReason, setDismissReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const changes = fieldDiff.changes ?? {};
  const changedKeys = Object.keys(changes);
  const newPdfLinks = fieldDiff.new_pdf_links ?? [];

  async function handleConfirmApprove() {
    setBusy(true);
    setMessage(null);
    const res = await adminApi.approveOpportunityChange(opportunityId, {
      notes: notes.trim() || undefined,
      source_authentic: true,
      deadline_verified: Boolean(changes.application_deadline),
    });
    setBusy(false);
    if (res.data) {
      setConfirmMode("none");
      setNotes("");
      setMessage({
        type: "success",
        text: "Changes approved and applied to the opportunity record. No auto-publishing performed.",
      });
      onApproved?.(res.data);
    } else {
      setMessage({
        type: "error",
        text: res.error || "Unable to approve detected changes.",
      });
    }
  }

  async function handleConfirmDismiss() {
    const cleanReason = dismissReason.trim();
    if (cleanReason.length < 3) {
      setMessage({
        type: "error",
        text: "Please enter a brief reason (at least 3 characters) before dismissing.",
      });
      return;
    }
    setBusy(true);
    setMessage(null);
    const res = await adminApi.dismissOpportunityChange(opportunityId, cleanReason);
    setBusy(false);
    if (res.data) {
      setConfirmMode("none");
      setDismissReason("");
      setMessage({
        type: "success",
        text: "Detected changes dismissed. The original opportunity record remains unchanged.",
      });
      onDismissed?.(opportunityId, res.data);
    } else {
      setMessage({
        type: "error",
        text: res.error || "Unable to dismiss detected changes.",
      });
    }
  }

  return (
    <section className="rounded-xl border border-amber-300 bg-white p-5 shadow-xs space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1 rounded-full border border-amber-300 bg-amber-50 px-2.5 py-0.5 text-[11px] font-semibold text-amber-900">
              <GitCompareArrows className="h-3.5 w-3.5" aria-hidden="true" />
              Change Detected
            </span>
            {fieldDiff.corrigendum_detected && (
              <span className="inline-flex items-center gap-1 rounded-full border border-red-200 bg-red-50 px-2.5 py-0.5 text-[11px] font-semibold text-red-800">
                <AlertTriangle className="h-3 w-3" aria-hidden="true" />
                Corrigendum / Revised Notice
              </span>
            )}
            {fieldDiff.deadline_change_type && (
              <span className="rounded-full border border-teal-200 bg-teal-50 px-2.5 py-0.5 text-[11px] font-semibold text-teal-900 capitalize">
                Deadline {fieldDiff.deadline_change_type}
              </span>
            )}
            <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-[11px] font-medium text-slate-600 capitalize">
              Status: {opportunityStatus.replace(/_/g, " ")}
            </span>
          </div>
          <h3 className="text-base font-bold text-navy-900">{opportunityTitle}</h3>
          <p className="text-xs text-slate-500">
            Detected on {formatDateTime(fieldDiff.detected_at || detectedAt)}
            {fieldDiff.summary ? ` — ${fieldDiff.summary}` : ""}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <a
            href={originalSourceUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 font-semibold text-teal-700 hover:bg-teal-50"
          >
            Source <ExternalLink className="h-3.5 w-3.5" />
          </a>
          {showDetailLink && (
            <Link
              href={`/admin/opportunities/${opportunityId}`}
              className="rounded-lg border border-slate-200 px-2.5 py-1.5 font-semibold text-navy-900 hover:bg-slate-50"
            >
              Open Opportunity
            </Link>
          )}
        </div>
      </div>

      {/* Side-by-side comparison table */}
      {changedKeys.length > 0 ? (
        <div className="overflow-x-auto rounded-lg border border-slate-200">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-[11px] font-semibold uppercase tracking-wide text-slate-600">
              <tr>
                <th className="w-44 px-3 py-2">Field</th>
                <th className="px-3 py-2">Original (Current)</th>
                <th className="px-3 py-2">Proposed (Detected)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {changedKeys.map((key) => {
                const entry = changes[key];
                const isPriority = HIGHLIGHT_FIELDS.has(key);
                return (
                  <tr
                    key={key}
                    className={isPriority ? "bg-amber-50/50" : "bg-white"}
                  >
                    <td className="px-3 py-2.5 align-top font-semibold text-navy-900">
                      <span className="inline-flex items-center gap-1.5">
                        {FIELD_LABELS[key] ?? key.replace(/_/g, " ")}
                        {isPriority && (
                          <span className="rounded bg-amber-200/70 px-1.5 py-0.5 text-[9px] font-bold uppercase text-amber-950">
                            Key
                          </span>
                        )}
                      </span>
                    </td>
                    <td className="whitespace-pre-line break-all px-3 py-2.5 align-top text-slate-600">
                      {formatDiffValue(entry?.old)}
                    </td>
                    <td className="whitespace-pre-line break-all px-3 py-2.5 align-top font-medium text-teal-900">
                      {formatDiffValue(entry?.new)}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="rounded-lg border border-slate-100 bg-slate-50 p-3 text-xs text-slate-600">
          Corrigendum or revision wording was detected on the source page without structured field differences. Please inspect the source directly before approving or dismissing.
        </p>
      )}

      {/* Newly detected PDF links */}
      {newPdfLinks.length > 0 && (
        <div className="rounded-lg border border-teal-200 bg-teal-50/60 p-3 text-xs">
          <p className="mb-1.5 flex items-center gap-1.5 font-semibold text-teal-900">
            <FileText className="h-3.5 w-3.5" aria-hidden="true" />
            New Linked PDF(s) Detected
          </p>
          <ul className="space-y-1">
            {newPdfLinks.map((pdfUrl) => (
              <li key={pdfUrl}>
                <a
                  href={pdfUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 break-all font-medium text-teal-800 hover:underline"
                >
                  {pdfUrl} <ExternalLink className="h-3 w-3 shrink-0" />
                </a>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Action buttons or read-only notice */}
      {canReview ? (
        <div className="space-y-3 border-t border-slate-100 pt-3">
          {confirmMode === "none" && (
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                disabled={busy}
                onClick={() => {
                  setMessage(null);
                  setConfirmMode("approve");
                }}
                className="inline-flex items-center gap-1.5 rounded-lg bg-forest-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-forest-700 disabled:opacity-50"
              >
                <CheckCircle2 className="h-4 w-4" />
                Approve Changes
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => {
                  setMessage(null);
                  setConfirmMode("dismiss");
                }}
                className="inline-flex items-center gap-1.5 rounded-lg border border-red-200 bg-white px-3.5 py-2 text-xs font-semibold text-red-700 hover:bg-red-50 disabled:opacity-50"
              >
                <XCircle className="h-4 w-4" />
                Dismiss Changes
              </button>
              <span className="text-[11px] text-slate-500">
                Existing verified record stays unchanged until you confirm approval.
              </span>
            </div>
          )}

          {confirmMode === "approve" && (
            <div className="rounded-lg border border-emerald-200 bg-emerald-50/70 p-3.5 space-y-2.5">
              <p className="text-xs font-semibold text-emerald-950">
                Confirm approval: Apply the proposed changes to &ldquo;{opportunityTitle}&rdquo;? This will update the record and log an audit entry, without auto-publishing.
              </p>
              <input
                type="text"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Optional verification notes..."
                className="w-full rounded-lg border border-emerald-300 bg-white px-3 py-1.5 text-xs"
              />
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={busy}
                  onClick={handleConfirmApprove}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-forest-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-forest-700 disabled:opacity-60"
                >
                  {busy ? "Applying..." : "Confirm Approve"}
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => setConfirmMode("none")}
                  className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
              </div>
            </div>
          )}

          {confirmMode === "dismiss" && (
            <div className="rounded-lg border border-red-200 bg-red-50/70 p-3.5 space-y-2.5">
              <p className="text-xs font-semibold text-red-950">
                Confirm dismissal: Reject these detected changes and keep the original opportunity record untouched?
              </p>
              <input
                type="text"
                value={dismissReason}
                onChange={(e) => setDismissReason(e.target.value)}
                placeholder="Reason for dismissing (required, min 3 chars)..."
                className="w-full rounded-lg border border-red-300 bg-white px-3 py-1.5 text-xs"
              />
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={busy || dismissReason.trim().length < 3}
                  onClick={handleConfirmDismiss}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-red-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-red-700 disabled:opacity-50"
                >
                  {busy ? "Dismissing..." : "Confirm Dismiss"}
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => setConfirmMode("none")}
                  className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
              </div>
            </div>
          )}
        </div>
      ) : (
        <p className="border-t border-slate-100 pt-2.5 text-xs text-slate-500">
          Read-only access: only reviewer, editor, or super admin roles can approve or dismiss detected changes.
        </p>
      )}

      {message && (
        <p
          className={`rounded-lg px-3 py-2 text-xs font-semibold ${
            message.type === "success"
              ? "bg-emerald-50 text-emerald-900 border border-emerald-200"
              : "bg-red-50 text-red-800 border border-red-200"
          }`}
        >
          {message.text}
        </p>
      )}
    </section>
  );
}
