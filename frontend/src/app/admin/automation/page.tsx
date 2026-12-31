"use client";

import { useEffect, useState } from "react";
import { AdminShell } from "@/components/admin/AdminShell";
import {
  adminApi,
  type AutomationLog,
  type AutomationOverview,
  type ExtractionJob,
} from "@/lib/admin-api";
import { formatDateTime } from "@/lib/format";

export default function AdminAutomationPage() {
  return (
    <AdminShell
      title="Automation Monitoring"
      subtitle="Read-only monitoring of discovery jobs, extraction jobs, and audit logs (scraping/AI start in Stages 4–5)."
    >
      {() => <AutomationContent />}
    </AdminShell>
  );
}

function AutomationContent() {
  const [overview, setOverview] = useState<AutomationOverview | null>(null);
  const [jobs, setJobs] = useState<ExtractionJob[]>([]);
  const [logs, setLogs] = useState<AutomationLog[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [ingestUrl, setIngestUrl] = useState("");
  const [ingestHtml, setIngestHtml] = useState("");
  const [ingestResult, setIngestResult] = useState<string | null>(null);
  const [ingesting, setIngesting] = useState(false);
  const [schedulerStatus, setSchedulerStatus] = useState<{
    enabled: boolean;
    running: boolean;
    interval_seconds: number;
    active_source_locks: number;
  } | null>(null);
  const [schedulerMsg, setSchedulerMsg] = useState<string | null>(null);

  async function refresh() {
    Promise.all([
      adminApi.automationOverview(),
      adminApi.automationJobs(),
      adminApi.automationLogs(),
      fetch(
        `${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}/api/v1/admin/automation/scheduler/status`,
        { credentials: "include", cache: "no-store" }
      ).then((r) => (r.ok ? r.json() : null)),
    ]).then(([ov, jb, lg, sched]) => {
      if (ov.data) setOverview(ov.data);
      if (jb.data) setJobs(jb.data);
      if (lg.data) setLogs(lg.data);
      if (sched) setSchedulerStatus(sched);
      if (ov.error) setError(ov.error);
    });
  }

  useEffect(() => {
    refresh();
  }, []);

  async function handleIngestHtml(e: React.FormEvent) {
    e.preventDefault();
    setIngesting(true);
    setIngestResult(null);
    const res = await fetch(
      `${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}/api/v1/admin/automation/ingest-html`,
      {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: ingestUrl.trim(), html: ingestHtml }),
      }
    );
    const body = await res.json().catch(() => ({}));
    setIngesting(false);
    setIngestResult(res.ok ? `Result: ${body.status || "ok"}` : body.detail || `Error ${res.status}`);
    await refresh();
  }

  if (error) {
    return (
      <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
        {error}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {[
          { label: "Queued Jobs", value: overview?.queued_jobs ?? "—" },
          { label: "Processing", value: overview?.processing_jobs ?? "—" },
          { label: "Failed Jobs", value: overview?.failed_jobs ?? "—" },
          { label: "Pending Verification", value: overview?.pending_verification ?? "—" },
        ].map((item) => (
          <div
            key={item.label}
            className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs"
          >
            <p className="text-xs font-medium text-slate-500">{item.label}</p>
            <p className="mt-1 text-2xl font-bold text-navy-900">{item.value}</p>
          </div>
        ))}
      </div>

      <div className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-5 shadow-xs sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-sm font-bold text-navy-900">Recurring Scheduler</h2>
          <p className="mt-0.5 text-xs text-slate-600">
            {schedulerStatus
              ? `Enabled: ${schedulerStatus.enabled ? "Yes" : "No (set SCHEDULER_ENABLED=true)"} · Running: ${schedulerStatus.running ? "Yes" : "No"} · Interval: ${schedulerStatus.interval_seconds}s · Active locks: ${schedulerStatus.active_source_locks}`
              : "Loading scheduler status..."}
          </p>
        </div>
        <div className="flex items-center gap-3">
          {schedulerMsg && (
            <span className="text-xs font-semibold text-teal-800">{schedulerMsg}</span>
          )}
          <button
            type="button"
            onClick={async () => {
              setSchedulerMsg(null);
              const r = await fetch(
                `${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}/api/v1/admin/automation/scheduler/run-due`,
                { method: "POST", credentials: "include" }
              );
              const body = await r.json().catch(() => ({}));
              setSchedulerMsg(
                r.ok
                  ? `Checked ${body.checked_count ?? 0} due source(s)`
                  : body.detail || `Error ${r.status}`
              );
              await refresh();
            }}
            className="rounded-lg bg-forest-600 px-4 py-2 text-xs font-semibold text-white hover:bg-forest-700"
          >
            Run Due Sources
          </button>
        </div>
      </div>

      <form
        onSubmit={handleIngestHtml}
        className="rounded-xl border border-teal-200 bg-white p-5 shadow-xs space-y-3"
      >
        <h2 className="text-sm font-bold text-navy-900">
          Manual HTML Document Ingestion (Extraction + Dedup + Mock AI Staging)
        </h2>
        <p className="text-xs text-slate-600">
          Runs SSRF validation, HTML text extraction, SHA-256 deduplication, and Mock AI analysis. Always stages drafts for approval — never auto-publishes.
        </p>
        <input
          required
          type="url"
          value={ingestUrl}
          onChange={(e) => setIngestUrl(e.target.value)}
          placeholder="Official announcement URL (https://...)"
          className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
        />
        <textarea
          required
          rows={3}
          value={ingestHtml}
          onChange={(e) => setIngestHtml(e.target.value)}
          placeholder="Paste HTML content to extract and analyze..."
          className="w-full rounded-lg border border-slate-300 p-2.5 text-xs font-mono"
        />
        <div className="flex items-center justify-between gap-3">
          <button
            type="submit"
            disabled={ingesting}
            className="rounded-lg bg-navy-900 px-4 py-2 text-xs font-semibold text-white hover:bg-navy-800 disabled:opacity-60"
          >
            {ingesting ? "Processing..." : "Run Pipeline"}
          </button>
          {ingestResult && (
            <span className="text-xs font-semibold text-teal-800">{ingestResult}</span>
          )}
        </div>
      </form>

      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <h2 className="mb-3 text-sm font-bold text-navy-900">Extraction Jobs</h2>
        {jobs.length === 0 ? (
          <p className="text-xs text-slate-500">
            No extraction jobs recorded yet. Live monitoring and AI extraction are scheduled for Stages 4–5.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 text-slate-500">
                <tr>
                  <th className="py-2 pr-4">Target URL</th>
                  <th className="py-2 pr-4">Type</th>
                  <th className="py-2 pr-4">Status</th>
                  <th className="py-2">Created</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {jobs.map((job) => (
                  <tr key={job.id}>
                    <td className="py-2 pr-4 truncate max-w-xs">{job.target_url}</td>
                    <td className="py-2 pr-4">{job.job_type}</td>
                    <td className="py-2 pr-4">{job.status}</td>
                    <td className="py-2">{formatDateTime(job.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <h2 className="mb-3 text-sm font-bold text-navy-900">
          Execution &amp; Audit Logs
        </h2>
        {logs.length === 0 ? (
          <p className="text-xs text-slate-500">No logs recorded yet.</p>
        ) : (
          <ul className="space-y-2 text-xs">
            {logs.map((log) => (
              <li
                key={log.id}
                className="flex flex-col gap-1 rounded-lg border border-slate-100 bg-surface-muted/60 p-3 sm:flex-row sm:items-center sm:justify-between"
              >
                <div>
                  <span className="mr-2 rounded bg-navy-900/5 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-navy-900">
                    {log.event_type}
                  </span>
                  <span className="text-slate-700">{log.message}</span>
                </div>
                <span className="shrink-0 text-slate-500">
                  {formatDateTime(log.created_at)}
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
