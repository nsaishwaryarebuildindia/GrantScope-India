"use client";

import { useState, FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Compass, Lock, ShieldCheck } from "lucide-react";
import { adminApi } from "@/lib/admin-api";
import { SITE_NAME } from "@/lib/constants";

export default function AdminLoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);

    const res = await adminApi.login(email.trim(), password);
    setLoading(false);

    if (res.error || !res.data) {
      setError(res.error || "Sign-in failed. Check your credentials.");
      return;
    }

    router.replace("/admin/dashboard");
  }

  return (
    <div className="fixed inset-0 z-50 flex flex-col items-center justify-center bg-surface-muted px-4">
      <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <div className="mb-6 flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-navy-900 text-white">
            <Compass className="h-5 w-5" aria-hidden="true" />
          </span>
          <div>
            <h1 className="text-lg font-bold text-navy-900">{SITE_NAME}</h1>
            <p className="text-xs font-medium text-teal-700">
              Secure Admin Sign-In
            </p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label
              htmlFor="admin-email"
              className="mb-1 block text-xs font-semibold text-slate-700"
            >
              Admin Email
            </label>
            <input
              id="admin-email"
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="admin@organisation.org"
              className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm text-navy-900 placeholder:text-slate-400 focus:border-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-600/20"
            />
          </div>

          <div>
            <label
              htmlFor="admin-password"
              className="mb-1 block text-xs font-semibold text-slate-700"
            >
              Password
            </label>
            <input
              id="admin-password"
              type="password"
              required
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter your password"
              className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm text-navy-900 placeholder:text-slate-400 focus:border-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-600/20"
            />
          </div>

          {error && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs font-medium text-red-800">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-navy-900 px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-navy-800 disabled:opacity-60"
          >
            <Lock className="h-4 w-4" aria-hidden="true" />
            {loading ? "Signing in..." : "Sign In to Admin Dashboard"}
          </button>
        </form>

        <div className="mt-6 flex items-start gap-2 rounded-lg border border-slate-100 bg-surface-muted p-3 text-xs text-slate-600">
          <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-teal-700" />
          <p>
            No default admin credentials exist. Accounts must be provisioned via{" "}
            <code className="rounded bg-slate-200/70 px-1 py-0.5 text-[11px]">
              python -m app.create_admin
            </code>
            .
          </p>
        </div>

        <p className="mt-5 text-center text-xs text-slate-500">
          <Link href="/" className="font-medium text-teal-700 hover:underline">
            &larr; Return to public website
          </Link>
        </p>
      </div>
    </div>
  );
}
