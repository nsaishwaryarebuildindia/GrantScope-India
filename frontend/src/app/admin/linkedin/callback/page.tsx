"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { CheckCircle2, Loader2, XCircle } from "lucide-react";
import { AdminShell } from "@/components/admin/AdminShell";
import { adminApi, type AdminUser } from "@/lib/admin-api";

export default function AdminLinkedInCallbackPage() {
  return (
    <AdminShell
      title="LinkedIn Authorization"
      subtitle="Completing secure OAuth 2.0 connection for the Company Page."
    >
      {(user) => <CallbackContent user={user} />}
    </AdminShell>
  );
}

function CallbackContent({ user }: { user: AdminUser }) {
  const searchParams = useSearchParams();
  const submittedRef = useRef(false);
  const [state, setState] = useState<"loading" | "success" | "error">("loading");
  const [message, setMessage] = useState("Validating LinkedIn authorization response...");

  useEffect(() => {
    if (submittedRef.current) return;
    submittedRef.current = true;

    if (user.role !== "super_admin") {
      setState("error");
      setMessage(
        "Only a Super Admin can complete LinkedIn Company Page authorization."
      );
      return;
    }

    const oauthError = searchParams.get("error");
    if (oauthError) {
      const desc = searchParams.get("error_description");
      setState("error");
      setMessage(
        oauthError === "user_cancelled_authorize" || oauthError === "access_denied"
          ? "LinkedIn authorization was cancelled or denied."
          : desc || `LinkedIn returned an error: ${oauthError}`
      );
      return;
    }

    const code = searchParams.get("code") || "";
    const oauthState = searchParams.get("state") || "";

    if (!code || !oauthState) {
      setState("error");
      setMessage(
        "Missing authorization code or state parameter. Please restart the connection from the LinkedIn admin page."
      );
      return;
    }

    adminApi.linkedinOAuthCallback(code, oauthState).then((res) => {
      if (res.data?.connected) {
        setState("success");
        setMessage(
          `Successfully connected ${res.data.organization_name || "Rebuild India Foundation"} (${res.data.organization_urn || ""}).`
        );
      } else {
        setState("error");
        setMessage(
          res.error ||
            "Unable to complete LinkedIn authorization. The state token may be invalid, expired, or already used."
        );
      }
    });
  }, [searchParams, user.role]);

  return (
    <div className="mx-auto max-w-xl rounded-xl border border-slate-200 bg-white p-6 shadow-xs text-center space-y-4">
      {state === "loading" && (
        <>
          <Loader2 className="mx-auto h-8 w-8 animate-spin text-teal-700" />
          <p className="text-sm font-medium text-slate-700">{message}</p>
        </>
      )}

      {state === "success" && (
        <>
          <CheckCircle2 className="mx-auto h-10 w-10 text-forest-600" />
          <h2 className="text-lg font-bold text-navy-900">LinkedIn Connected</h2>
          <p className="text-xs text-slate-600">{message}</p>
          <div className="pt-2">
            <Link
              href="/admin/linkedin"
              className="inline-flex rounded-lg bg-navy-900 px-4 py-2 text-xs font-semibold text-white hover:bg-navy-800"
            >
              Return to LinkedIn Settings
            </Link>
          </div>
        </>
      )}

      {state === "error" && (
        <>
          <XCircle className="mx-auto h-10 w-10 text-red-600" />
          <h2 className="text-lg font-bold text-navy-900">
            Authorization Failed
          </h2>
          <p className="text-xs text-slate-600">{message}</p>
          <div className="pt-2">
            <Link
              href="/admin/linkedin"
              className="inline-flex rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-navy-900 hover:bg-slate-50"
            >
              Back to LinkedIn Page
            </Link>
          </div>
        </>
      )}
    </div>
  );
}
