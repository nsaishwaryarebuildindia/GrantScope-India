"use client";

import { useState, FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Building2, LogIn, UserPlus } from "lucide-react";
import { ngoApi } from "@/lib/ngo-api";
import { SITE_NAME } from "@/lib/constants";

export default function NGOLoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "register" | "forgot">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [orgName, setOrgName] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setInfo(null);

    if (mode === "login") {
      const res = await ngoApi.login(email.trim(), password);
      setLoading(false);
      if (res.error) {
        setError(res.error);
        return;
      }
      router.replace("/ngo/dashboard");
    } else if (mode === "forgot") {
      const res = await ngoApi.forgotPassword(email.trim());
      setLoading(false);
      if (res.error) {
        setError(res.error);
        return;
      }
      setInfo(
        res.data?.message ||
          "If an active account exists for this email, password reset instructions have been sent."
      );
    } else {
      const res = await ngoApi.register({
        email: email.trim(),
        full_name: fullName.trim(),
        organisation_name: orgName.trim(),
        password,
      });
      setLoading(false);
      if (res.error) {
        setError(res.error);
        return;
      }
      router.replace("/ngo/dashboard");
    }
  }

  return (
    <div className="bg-surface-muted/70 py-14 px-4">
      <div className="mx-auto max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <div className="mb-5 flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-forest-600 text-white">
            <Building2 className="h-5 w-5" />
          </span>
          <div>
            <h1 className="text-lg font-bold text-navy-900">
              {SITE_NAME} NGO Portal
            </h1>
            <p className="text-xs text-slate-500">
              Tailored grant matching, saved calls &amp; tracking
            </p>
          </div>
        </div>

        <div className="mb-5 grid grid-cols-2 rounded-lg border border-slate-200 bg-slate-50 p-1 text-xs font-semibold">
          <button
            type="button"
            onClick={() => { setMode("login"); setError(null); }}
            className={`rounded-md py-1.5 ${mode === "login" ? "bg-white text-navy-900 shadow-xs" : "text-slate-600"}`}
          >
            Sign In
          </button>
          <button
            type="button"
            onClick={() => { setMode("register"); setError(null); }}
            className={`rounded-md py-1.5 ${mode === "register" ? "bg-white text-navy-900 shadow-xs" : "text-slate-600"}`}
          >
            Register NGO
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-3.5">
          {mode === "register" && (
            <>
              <input
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Your full name *"
                className="w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm"
              />
              <input
                required
                value={orgName}
                onChange={(e) => setOrgName(e.target.value)}
                placeholder="Organisation name *"
                className="w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm"
              />
            </>
          )}
          <input
            required
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="Work email *"
            className="w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm"
          />
          {mode !== "forgot" && (
            <input
              required
              type="password"
              minLength={mode === "register" ? 10 : 1}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder={mode === "register" ? "Password (min 10 chars) *" : "Password *"}
              className="w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm"
            />
          )}
          {mode === "login" && (
            <div className="flex justify-end">
              <button
                type="button"
                onClick={() => {
                  setMode("forgot");
                  setError(null);
                  setInfo(null);
                }}
                className="text-xs font-medium text-teal-700 hover:underline"
              >
                Forgot password?
              </button>
            </div>
          )}
          {error && (
            <p className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs font-medium text-red-800">
              {error}
            </p>
          )}
          {info && (
            <p className="rounded-lg border border-teal-200 bg-teal-50 px-3 py-2 text-xs font-medium text-teal-900">
              {info}
            </p>
          )}
          <button
            type="submit"
            disabled={loading}
            className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-navy-900 px-4 py-2.5 text-sm font-semibold text-white hover:bg-navy-800 disabled:opacity-60"
          >
            {mode === "login" ? <LogIn className="h-4 w-4" /> : mode === "register" ? <UserPlus className="h-4 w-4" /> : null}
            {loading
              ? "Please wait..."
              : mode === "login"
                ? "Sign In"
                : mode === "forgot"
                  ? "Send Reset Instructions"
                  : "Create NGO Account"}
          </button>
          {mode === "forgot" && (
            <button
              type="button"
              onClick={() => {
                setMode("login");
                setError(null);
                setInfo(null);
              }}
              className="w-full text-center text-xs font-medium text-slate-600 hover:text-navy-900"
            >
              Back to Sign In
            </button>
          )}
        </form>

        <p className="mt-5 text-center text-xs text-slate-500">
          <Link href="/opportunities" className="font-medium text-teal-700 hover:underline">
            Browse public opportunities without an account &rarr;
          </Link>
        </p>
      </div>
    </div>
  );
}
