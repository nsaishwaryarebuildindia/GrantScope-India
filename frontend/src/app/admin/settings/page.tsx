"use client";

import { useEffect, useState } from "react";
import { ShieldCheck } from "lucide-react";
import { AdminShell } from "@/components/admin/AdminShell";
import { adminApi, type SafeSettings } from "@/lib/admin-api";

export default function AdminSettingsPage() {
  return (
    <AdminShell
      title="System Settings"
      subtitle="Read-only safe configuration status (secrets are never exposed)."
    >
      {() => <SettingsContent />}
    </AdminShell>
  );
}

function SettingsContent() {
  const [settings, setSettings] = useState<SafeSettings | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    adminApi.settings().then((res) => {
      if (res.data) setSettings(res.data);
      else setError(res.error || "Unable to load settings.");
    });
  }, []);

  if (error) {
    return (
      <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
        {error}
      </div>
    );
  }
  if (!settings) {
    return <p className="text-sm text-slate-500">Loading settings...</p>;
  }

  const rows = [
    { label: "Site Name", value: settings.site_name },
    { label: "Environment", value: settings.environment },
    { label: "SECRET_KEY Configured", value: settings.secret_key_configured ? "Yes" : "No (set env var)" },
    { label: "Access Token Expiry", value: `${settings.access_token_expire_minutes} minutes` },
    { label: "AI Provider", value: settings.ai_provider },
    { label: "Gemini API Configured", value: settings.gemini_configured ? "Yes" : "No (Stage 5)" },
    { label: "Auto-Publish Trusted Sources", value: settings.auto_publish_trusted_sources ? "Enabled" : "Disabled (admin approval required)" },
    { label: "Respect robots.txt", value: settings.worker_respect_robots_txt ? "Yes" : "No" },
    { label: "Worker Timeout", value: `${settings.worker_request_timeout_seconds}s` },
    { label: "Worker Rate-Limit Delay", value: `${settings.worker_rate_limit_delay_seconds}s` },
  ];

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
      <div className="mb-4 flex items-center gap-2 text-sm font-bold text-navy-900">
        <ShieldCheck className="h-4 w-4 text-teal-700" />
        Active Environment Flags
      </div>
      <dl className="divide-y divide-slate-100 text-sm">
        {rows.map((row) => (
          <div key={row.label} className="flex items-center justify-between py-3">
            <dt className="text-slate-600">{row.label}</dt>
            <dd className="font-semibold text-navy-900">{row.value}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
