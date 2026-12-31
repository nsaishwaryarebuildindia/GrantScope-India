"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { AdminShell } from "@/components/admin/AdminShell";
import { PendingChangeCard } from "@/components/admin/PendingChangeCard";
import {
  adminApi,
  type AdminOverviewStats,
  type AdminUser,
  type PendingChangeReviewItem,
} from "@/lib/admin-api";

export default function AdminDashboardPage() {
  return (
    <AdminShell
      title="Admin Dashboard"
      subtitle="Live overview of opportunities, verification queue, sources, and automation jobs."
    >
      {(user) => <DashboardContent user={user} />}
    </AdminShell>
  );
}

function DashboardContent({ user }: { user: AdminUser }) {
  const canReview =
    user.role === "super_admin" ||
    user.role === "editor" ||
    user.role === "reviewer";

  const [stats, setStats] = useState<AdminOverviewStats | null>(null);
  const [pendingChanges, setPendingChanges] = useState<PendingChangeReviewItem[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [changeNotice, setChangeNotice] = useState<string | null>(null);

  const loadChanges = useCallback(async () => {
    const res = await adminApi.listPendingChanges();
    if (res.data) setPendingChanges(res.data);
  }, []);

  useEffect(() => {
    adminApi.overview().then((res) => {
      if (res.data) setStats(res.data);
      else setError(res.error || "Unable to load overview statistics.");
    });
    loadChanges();
  }, [loadChanges]);

  if (error) {
    return (
      <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
        {error}
      </div>
    );
  }

  if (!stats) {
    return (
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {Array.from({ length: 8 }).map((_, i) => (
          <div
            key={i}
            className="h-24 animate-pulse rounded-xl border border-slate-200 bg-white"
          />
        ))}
      </div>
    );
  }

  const cards = [
    { label: "Total Opportunities", value: stats.total_opportunities, href: "/admin/opportunities" },
    { label: "Published", value: stats.published_opportunities, href: "/admin/opportunities?status=published" },
    { label: "Pending Approvals", value: stats.pending_approvals, href: "/admin/opportunities?status=needs_verification" },
    { label: "Discovered", value: stats.discovered_opportunities, href: "/admin/opportunities?status=discovered" },
    { label: "Expiring Soon (30d)", value: stats.expiring_soon, href: "/admin/opportunities" },
    { label: "Expired", value: stats.expired_opportunities, href: "/admin/opportunities?status=expired" },
    { label: "Active Sources", value: `${stats.active_sources} / ${stats.total_sources}`, href: "/admin/sources" },
    { label: "Failed Jobs", value: stats.failed_jobs, href: "/admin/automation" },
  ];

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {cards.map((card) => (
          <Link
            key={card.label}
            href={card.href}
            className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs transition-colors hover:border-teal-600/40"
          >
            <p className="text-xs font-medium text-slate-500">{card.label}</p>
            <p className="mt-2 text-2xl font-bold text-navy-900">{card.value}</p>
          </Link>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <Link
          href="/admin/opportunities"
          className="rounded-xl border border-slate-200 bg-white p-5 hover:border-teal-600/40"
        >
          <h2 className="text-sm font-semibold text-navy-900">
            Review &amp; Approve Opportunities
          </h2>
          <p className="mt-1 text-xs text-slate-600">
            Create drafts, verify source details, approve, reject, and publish.
          </p>
        </Link>
        <Link
          href="/admin/sources"
          className="rounded-xl border border-slate-200 bg-white p-5 hover:border-teal-600/40"
        >
          <h2 className="text-sm font-semibold text-navy-900">
            Manage Official Sources
          </h2>
          <p className="mt-1 text-xs text-slate-600">
            Add government, CSR, foundation, and statutory board URLs.
          </p>
        </Link>
        <Link
          href="/admin/automation"
          className="rounded-xl border border-slate-200 bg-white p-5 hover:border-teal-600/40"
        >
          <h2 className="text-sm font-semibold text-navy-900">
            Automation &amp; Audit Logs
          </h2>
          <p className="mt-1 text-xs text-slate-600">
            Inspect job status and administrative audit logs.
          </p>
        </Link>
      </div>

      {/* Change Review Section */}
      <div className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-bold text-navy-900">
              Change Review ({pendingChanges.length})
            </h2>
            <p className="text-xs text-slate-600">
              Opportunities with newly detected updates awaiting explicit admin approval or dismissal.
            </p>
          </div>
          <Link
            href="/admin/changes"
            className="text-xs font-semibold text-teal-700 hover:underline"
          >
            Open full Change Review &rarr;
          </Link>
        </div>

        {changeNotice && (
          <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-2 text-xs font-semibold text-emerald-900">
            {changeNotice}
          </div>
        )}

        {pendingChanges.length === 0 ? (
          <div className="rounded-xl border border-slate-200 bg-white p-5 text-xs text-slate-600">
            No pending announcement changes detected. Existing verified opportunities remain unchanged.
          </div>
        ) : (
          <div className="space-y-4">
            {pendingChanges.slice(0, 3).map((item) => (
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
                  setPendingChanges((prev) =>
                    prev.filter(
                      (p) => p.verification_record_id !== item.verification_record_id
                    )
                  );
                  setChangeNotice(
                    `Approved detected changes for "${item.opportunity_title}".`
                  );
                }}
                onDismissed={() => {
                  setPendingChanges((prev) =>
                    prev.filter(
                      (p) => p.verification_record_id !== item.verification_record_id
                    )
                  );
                  setChangeNotice(
                    `Dismissed detected changes for "${item.opportunity_title}".`
                  );
                }}
              />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
