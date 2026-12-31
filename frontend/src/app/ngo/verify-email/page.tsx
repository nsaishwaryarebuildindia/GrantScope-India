"use client";

import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { CheckCircle2, MailCheck, XCircle } from "lucide-react";
import { ngoApi } from "@/lib/ngo-api";

function VerifyEmailContent() {
  const searchParams = useSearchParams();
  const token = searchParams.get("token") ?? "";
  const [status, setStatus] = useState<"loading" | "ok" | "error">("loading");
  const [message, setMessage] = useState("Verifying your email address...");

  useEffect(() => {
    let active = true;
    if (!token) {
      setStatus("error");
      setMessage("Verification token is missing from the link.");
      return;
    }
    ngoApi.verifyEmail(token).then((res) => {
      if (!active) return;
      if (res.data) {
        setStatus("ok");
        setMessage(res.data.message);
      } else {
        setStatus("error");
        setMessage(res.error || "Invalid or expired verification link.");
      }
    });
    return () => {
      active = false;
    };
  }, [token]);

  return (
    <div className="mx-auto max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8 space-y-4 text-center">
      <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-slate-100">
        {status === "ok" ? (
          <CheckCircle2 className="h-6 w-6 text-emerald-700" />
        ) : status === "error" ? (
          <XCircle className="h-6 w-6 text-red-600" />
        ) : (
          <MailCheck className="h-6 w-6 text-teal-700" />
        )}
      </div>
      <h1 className="text-lg font-bold text-navy-900">Email Verification</h1>
      <p
        className={`rounded-lg border px-3 py-2 text-sm ${
          status === "ok"
            ? "border-emerald-200 bg-emerald-50 text-emerald-900"
            : status === "error"
              ? "border-red-200 bg-red-50 text-red-800"
              : "border-slate-200 bg-slate-50 text-slate-700"
        }`}
      >
        {message}
      </p>
      <Link
        href="/ngo/dashboard"
        className="inline-flex w-full items-center justify-center rounded-lg bg-navy-900 px-4 py-2.5 text-sm font-semibold text-white hover:bg-navy-800"
      >
        Go to NGO Dashboard
      </Link>
    </div>
  );
}

export default function NGOVerifyEmailPage() {
  return (
    <div className="bg-surface-muted/70 px-4 py-14">
      <Suspense
        fallback={
          <div className="mx-auto max-w-md rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-600">
            Loading...
          </div>
        }
      >
        <VerifyEmailContent />
      </Suspense>
    </div>
  );
}
