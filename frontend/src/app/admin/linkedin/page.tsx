"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  CheckCircle2,
  ExternalLink,
  Link2,
  RefreshCw,
  Unlink,
  XCircle,
} from "lucide-react";
import { AdminShell } from "@/components/admin/AdminShell";
import {
  adminApi,
  type AdminUser,
  type LinkedInIngestedPost,
  type LinkedInStatusResponse,
  type LinkedInSyncHistoryItem,
} from "@/lib/admin-api";
import { formatDateTime } from "@/lib/format";

export default function AdminLinkedInPage() {
  return (
    <AdminShell
      title="LinkedIn Company Page"
      subtitle="Connect and monitor Rebuild India Foundation's official LinkedIn Company Page through approved APIs."
    >
      {(user) => <LinkedInContent user={user} />}
    </AdminShell>
  );
}

const STATUS_BADGE: Record<string, { label: string; classes: string }> = {
  connected: {
    label: "Connected",
    classes: "border-emerald-200 bg-emerald-50 text-emerald-900",
  },
  token_expired: {
    label: "Token Expired",
    classes: "border-amber-200 bg-amber-50 text-amber-900",
  },
  error: {
    label: "Error",
    classes: "border-red-200 bg-red-50 text-red-800",
  },
  disconnected: {
    label: "Disconnected",
    classes: "border-slate-200 bg-slate-100 text-slate-700",
  },
};

function LinkedInContent({ user }: { user: AdminUser }) {
  const canManageConnection = user.role === "super_admin";
  const canSync = user.role === "super_admin" || user.role === "editor";

  const [statusData, setStatusData] = useState<LinkedInStatusResponse | null>(null);
  const [posts, setPosts] = useState<LinkedInIngestedPost[]>([]);
  const [history, setHistory] = useState<LinkedInSyncHistoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [confirmDisconnect, setConfirmDisconnect] = useState(false);
  const [feedback, setFeedback] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    const [sRes, pRes, hRes] = await Promise.all([
      adminApi.linkedinStatus(),
      adminApi.linkedinPosts(30),
      adminApi.linkedinHistory(20),
    ]);
    setLoading(false);
    if (sRes.data) {
      setStatusData(sRes.data);
    } else {
      setLoadError(sRes.error || "Unable to load LinkedIn integration status.");
    }
    if (pRes.data) {
      setPosts(pRes.data);
    }
    if (hRes.data) {
      setHistory(hRes.data);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  async function handleConnect() {
    setBusy(true);
    setFeedback(null);
    const res = await adminApi.linkedinOAuthStart();
    setBusy(false);
    if (res.data?.authorization_url) {
      window.location.assign(res.data.authorization_url);
      return;
    }
    setFeedback({
      type: "error",
      text: res.error || "Unable to start LinkedIn OAuth flow.",
    });
  }

  async function handleDisconnect() {
    setBusy(true);
    setFeedback(null);
    const res = await adminApi.linkedinDisconnect();
    setBusy(false);
    setConfirmDisconnect(false);
    if (res.data) {
      setStatusData(res.data);
      setFeedback({
        type: "success",
        text: "LinkedIn Company Page disconnected and stored tokens cleared.",
      });
    } else {
      setFeedback({
        type: "error",
        text: res.error || "Unable to disconnect LinkedIn Company Page.",
      });
    }
  }

  async function handleSyncNow() {
    setBusy(true);
    setFeedback(null);
    const res = await adminApi.linkedinSync(20);
    setBusy(false);
    if (res.data) {
      setFeedback({
        type: "success",
        text: `Sync complete: ${res.data.received} received, ${res.data.staged} staged for verification, ${res.data.duplicate} duplicates, ${res.data.non_funding_skipped} non-funding skipped.`,
      });
      await loadAll();
    } else {
      setFeedback({
        type: "error",
        text: res.error || "Manual sync failed.",
      });
      await loadAll();
    }
  }

  if (loading) {
    return (
      <div className="space-y-4">
        <div className="h-36 animate-pulse rounded-xl border border-slate-200 bg-white" />
        <div className="h-48 animate-pulse rounded-xl border border-slate-200 bg-white" />
      </div>
    );
  }

  if (loadError || !statusData) {
    return (
      <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
        {loadError || "Unable to load LinkedIn status."}
      </div>
    );
  }

  const badge = STATUS_BADGE[statusData.status] ?? STATUS_BADGE.disconnected;
  const readyToConnect = statusData.configured && statusData.encryption_configured;
  const totalPosts = statusData.post_counts.total ?? posts.length;

  return (
    <div className="space-y-6">
      {feedback && (
        <div
          className={`flex items-start gap-2 rounded-xl border p-3.5 text-xs font-semibold ${
            feedback.type === "success"
              ? "border-emerald-200 bg-emerald-50 text-emerald-900"
              : "border-red-200 bg-red-50 text-red-800"
          }`}
        >
          {feedback.type === "success" ? (
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
          ) : (
            <XCircle className="mt-0.5 h-4 w-4 shrink-0" />
          )}
          <span>{feedback.text}</span>
        </div>
      )}

      {/* Configuration Readiness Notice */}
      {!readyToConnect && (
        <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-950">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
          <div className="space-y-1">
            <p className="font-semibold">
              LinkedIn Developer App credentials are not configured yet.
            </p>
            <p className="text-amber-900">
              OAuth configuration:{" "}
              <span className="font-semibold">
                {statusData.configured ? "Configured" : "Not configured"}
              </span>{" "}
              · Token encryption key:{" "}
              <span className="font-semibold">
                {statusData.encryption_configured ? "Configured" : "Not configured"}
              </span>
              . No secrets are stored in the frontend or browser storage.
            </p>
          </div>
        </div>
      )}

      {/* Connection Status Card */}
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs space-y-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-base font-bold text-navy-900">
                {statusData.organization_name || "Rebuild India Foundation"}
              </h2>
              <span
                className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${badge.classes}`}
              >
                {badge.label}
              </span>
            </div>
            <p className="mt-1 text-xs text-slate-500">
              {statusData.organization_urn || "Organization URN will appear once connected."}
            </p>
          </div>

          <button
            type="button"
            disabled={busy}
            onClick={loadAll}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-navy-900 hover:bg-slate-50 disabled:opacity-50"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        </div>

        <dl className="grid grid-cols-1 gap-4 border-t border-slate-100 pt-4 text-sm sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <dt className="text-xs text-slate-500">Ingested Posts</dt>
            <dd className="mt-1 text-lg font-bold text-navy-900">{totalPosts}</dd>
          </div>
          <div>
            <dt className="text-xs text-slate-500">Last Successful Sync</dt>
            <dd className="mt-1 text-sm font-semibold text-navy-900">
              {statusData.last_successful_sync_at
                ? formatDateTime(statusData.last_successful_sync_at)
                : "Never"}
            </dd>
          </div>
          <div>
            <dt className="text-xs text-slate-500">Staged Opportunities</dt>
            <dd className="mt-1 text-lg font-bold text-teal-800">
              {statusData.post_counts.staged ?? 0}
            </dd>
          </div>
          <div>
            <dt className="text-xs text-slate-500">Token Expires</dt>
            <dd className="mt-1 text-sm font-semibold text-navy-900">
              {statusData.token_expires_at
                ? formatDateTime(statusData.token_expires_at)
                : "Not connected"}
            </dd>
          </div>
        </dl>

        {statusData.last_error && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-800">
            <span className="font-semibold">Last Error: </span>
            {statusData.last_error}
          </div>
        )}

        {/* RBAC-gated controls */}
        <div className="flex flex-wrap items-center gap-2 border-t border-slate-100 pt-4">
          {canManageConnection && !statusData.connected && (
            <button
              type="button"
              disabled={busy || !readyToConnect}
              onClick={handleConnect}
              className="inline-flex items-center gap-1.5 rounded-lg bg-navy-900 px-4 py-2 text-xs font-semibold text-white hover:bg-navy-800 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Link2 className="h-4 w-4" />
              Connect LinkedIn
            </button>
          )}

          {canSync && (
            <button
              type="button"
              disabled={busy || !statusData.connected}
              onClick={handleSyncNow}
              className="inline-flex items-center gap-1.5 rounded-lg bg-teal-700 px-4 py-2 text-xs font-semibold text-white hover:bg-teal-800 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <RefreshCw className={`h-4 w-4 ${busy ? "animate-spin" : ""}`} />
              Sync Now
            </button>
          )}

          {canManageConnection && statusData.connected && (
            <button
              type="button"
              disabled={busy}
              onClick={() => setConfirmDisconnect(true)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-red-200 bg-white px-4 py-2 text-xs font-semibold text-red-700 hover:bg-red-50 disabled:opacity-50"
            >
              <Unlink className="h-4 w-4" />
              Disconnect
            </button>
          )}

          {!canManageConnection && !canSync && (
            <p className="text-xs text-slate-500">
              Read-only access: only authorized admin roles can manage the LinkedIn connection or trigger manual sync.
            </p>
          )}
        </div>

        {/* Disconnect Confirmation Box */}
        {confirmDisconnect && (
          <div className="rounded-lg border border-red-200 bg-red-50/70 p-4 space-y-3">
            <p className="text-xs font-semibold text-red-950">
              Confirm disconnect: This will clear the encrypted LinkedIn tokens and pause Company Page syncing. Previously ingested posts and opportunities will be preserved.
            </p>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={busy}
                onClick={handleDisconnect}
                className="rounded-lg bg-red-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-red-700 disabled:opacity-50"
              >
                {busy ? "Disconnecting..." : "Confirm Disconnect"}
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => setConfirmDisconnect(false)}
                className="rounded-lg border border-slate-300 bg-white px-3.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                Cancel
              </button>
            </div>
          </div>
        )}
      </section>

      {/* Recent Ingested Posts */}
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs space-y-4">
        <div>
          <h2 className="text-sm font-bold text-navy-900">
            Recent Ingested LinkedIn Posts ({posts.length})
          </h2>
          <p className="text-xs text-slate-500">
            Only posts published by the connected Company Page are read. Funding candidates remain in needs verification until admin approval.
          </p>
        </div>

        {posts.length === 0 ? (
          <div className="rounded-lg border border-dashed border-slate-200 bg-surface-muted/50 p-6 text-center text-xs text-slate-600">
            No LinkedIn posts have been ingested yet.
          </div>
        ) : (
          <div className="overflow-x-auto rounded-lg border border-slate-200">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-[11px] font-semibold uppercase tracking-wide text-slate-600">
                <tr>
                  <th className="px-3 py-2.5">Post URN</th>
                  <th className="px-3 py-2.5">Status</th>
                  <th className="px-3 py-2.5">Published</th>
                  <th className="px-3 py-2.5">Opportunity</th>
                  <th className="px-3 py-2.5">Source</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {posts.map((post) => (
                  <tr key={post.id} className="hover:bg-slate-50/60">
                    <td className="px-3 py-2.5 font-mono text-[11px] text-navy-900">
                      {post.post_urn}
                    </td>
                    <td className="px-3 py-2.5">
                      <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-[11px] font-semibold capitalize text-slate-700">
                        {post.extraction_status.replace(/_/g, " ")}
                      </span>
                    </td>
                    <td className="px-3 py-2.5 text-slate-600">
                      {formatDateTime(post.published_at_linkedin || post.created_at)}
                    </td>
                    <td className="px-3 py-2.5">
                      {post.opportunity_id ? (
                        <Link
                          href={`/admin/opportunities/${post.opportunity_id}`}
                          className="font-semibold text-teal-700 hover:underline"
                        >
                          Review
                        </Link>
                      ) : (
                        <span className="text-slate-400">—</span>
                      )}
                    </td>
                    <td className="px-3 py-2.5">
                      {post.post_url ? (
                        <a
                          href={post.post_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1 font-medium text-teal-700 hover:underline"
                        >
                          View <ExternalLink className="h-3 w-3" />
                        </a>
                      ) : (
                        <span className="text-slate-400">—</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Sync History */}
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs space-y-4">
        <div>
          <h2 className="text-sm font-bold text-navy-900">
            Sync &amp; Connection History ({history.length})
          </h2>
          <p className="text-xs text-slate-500">
            Persisted audit entries for connections, disconnections, successful syncs, and failures.
          </p>
        </div>

        {history.length === 0 ? (
          <div className="rounded-lg border border-dashed border-slate-200 bg-surface-muted/50 p-6 text-center text-xs text-slate-600">
            No sync history recorded yet.
          </div>
        ) : (
          <ul className="divide-y divide-slate-100 text-xs">
            {history.map((item) => (
              <li key={item.id} className="py-3 space-y-1">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold text-navy-900">
                    {item.event_type.replace(/_/g, " ")}
                  </span>
                  <span className="text-slate-500">{formatDateTime(item.created_at)}</span>
                </div>
                <p className="text-slate-700">{item.message}</p>
                {item.details && typeof item.details.received === "number" && (
                  <p className="text-[11px] text-slate-500">
                    Checked: {item.details.received} · Staged: {item.details.staged ?? 0} ·
                    Duplicates: {item.details.duplicate ?? 0} · Non-funding:{" "}
                    {item.details.non_funding_skipped ?? 0} · Failed:{" "}
                    {item.details.failed ?? 0}
                  </p>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
