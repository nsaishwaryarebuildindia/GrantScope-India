"use client";

import { useCallback, useEffect, useState } from "react";
import { AdminShell } from "@/components/admin/AdminShell";
import { PendingChangeCard } from "@/components/admin/PendingChangeCard";
import {
  adminApi,
  type AdminUser,
  type PendingChangeReviewItem,
} from "@/lib/admin-api";

export default function AdminChangesReviewPage() {
  return (
    <AdminShell
      title="Change Review"
      subtitle="Review detected announcement updates, deadline extensions, and corrigenda before applying them."
    >
      {(user) => <ChangesReviewContent user={user} />}
    </AdminShell>
  );
}

function ChangesReviewContent({ user }: { user: AdminUser }) {
  const canReview =
    user.role === "super_admin" ||
    user.role === "editor" ||
    user.role === "reviewer";

  const [items, setItems] = useState<PendingChangeReviewItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [banner, setBanner] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    const res = await adminApi.listPendingChanges();
    setLoading(false);
    if (res.data) {
      setItems(res.data);
    } else {
      setError(res.error || "Unable to load pending announcement changes.");
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (loading) {
    return (
      <div className="space-y-4">
        {Array.from({ length: 2 }).map((_, i) => (
          <div
            key={i}
            className="h-44 animate-pulse rounded-xl border border-slate-200 bg-white"
          />
        ))}
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
        {error}
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {banner && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-3.5 text-xs font-semibold text-emerald-900">
          {banner}
        </div>
      )}

      <div className="flex items-center justify-between">
        <p className="text-sm text-slate-600">
          <span className="font-bold text-navy-900">{items.length}</span>{" "}
          {items.length === 1 ? "opportunity has" : "opportunities have"} pending detected changes.
        </p>
        <button
          type="button"
          onClick={load}
          className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-navy-900 hover:bg-slate-50"
        >
          Refresh
        </button>
      </div>

      {items.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center">
          <h2 className="text-base font-bold text-navy-900">
            No pending announcement changes
          </h2>
          <p className="mt-1 text-xs text-slate-600">
            When source monitoring detects a modified deadline, eligibility rule, funding amount, PDF notice, or corrigendum on an existing URL, it will appear here for review before any verified record is updated.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {items.map((item) => (
            <PendingChangeCard
              key={item.verification_record_id}
              opportunityId={item.opportunity_id}
              opportunityTitle={item.opportunity_title}
              opportunityStatus={item.opportunity_status}
              originalSourceUrl={item.original_source_url}
              detectedAt={item.detected_at}
              fieldDiff={item.field_diff}
              canReview={canReview}
              onApproved={() => {
                setItems((prev) =>
                  prev.filter(
                    (p) => p.verification_record_id !== item.verification_record_id
                  )
                );
                setBanner(
                  `Approved detected changes for "${item.opportunity_title}". Existing status was preserved (no auto-publish).`
                );
              }}
              onDismissed={() => {
                setItems((prev) =>
                  prev.filter(
                    (p) => p.verification_record_id !== item.verification_record_id
                  )
                );
                setBanner(
                  `Dismissed detected changes for "${item.opportunity_title}". Original record remains unchanged.`
                );
              }}
            />
          ))}
        </div>
      )}
    </div>
  );
}
