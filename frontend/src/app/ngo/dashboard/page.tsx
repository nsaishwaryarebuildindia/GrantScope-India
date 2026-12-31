"use client";

import { useEffect, useState, FormEvent, useCallback } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Bell, Bookmark, CheckCircle2, ClipboardList, LogOut, Sparkles, UserCheck } from "lucide-react";
import {
  ngoApi,
  type ApplicationRow,
  type MatchRecommendation,
  type NGODocument,
  type NGONotification,
  type NGOUser,
  type SavedOppRow,
} from "@/lib/ngo-api";
import { formatDateTime } from "@/lib/format";

type TabKey = "matches" | "profile" | "saved" | "applications" | "notifications";

export default function NGODashboardPage() {
  const router = useRouter();
  const [user, setUser] = useState<NGOUser | null>(null);
  const [tab, setTab] = useState<TabKey>("matches");
  const [recs, setRecs] = useState<MatchRecommendation[]>([]);
  const [saved, setSaved] = useState<SavedOppRow[]>([]);
  const [apps, setApps] = useState<ApplicationRow[]>([]);
  const [notifs, setNotifs] = useState<NGONotification[]>([]);
  const [loading, setLoading] = useState(true);

  // Profile form fields
  const [orgName, setOrgName] = useState("");
  const [orgType, setOrgType] = useState("ngo");
  const [regType, setRegType] = useState("");
  const [regNumber, setRegNumber] = useState("");
  const [yearEst, setYearEst] = useState("");
  const [stateVal, setStateVal] = useState("");
  const [districtsText, setDistrictsText] = useState("");
  const [sectorsText, setSectorsText] = useState("");
  const [budgetBand, setBudgetBand] = useState("");
  const [websiteUrl, setWebsiteUrl] = useState("");
  const [capabilities, setCapabilities] = useState("");
  const [has12a, setHas12a] = useState(false);
  const [has80g, setHas80g] = useState(false);
  const [hasCsr1, setHasCsr1] = useState(false);
  const [hasFcra, setHasFcra] = useState(false);
  const [profileMsg, setProfileMsg] = useState<string | null>(null);
  const [actionMsg, setActionMsg] = useState<string | null>(null);
  const [appDrafts, setAppDrafts] = useState<Record<string, { status: string; notes: string }>>({});
  const [prefFunding, setPrefFunding] = useState(true);
  const [prefApps, setPrefApps] = useState(true);
  const [prefMsg, setPrefMsg] = useState<string | null>(null);
  const [verifyMsg, setVerifyMsg] = useState<string | null>(null);
  const [docs, setDocs] = useState<NGODocument[]>([]);
  const [docMsg, setDocMsg] = useState<string | null>(null);
  const [docBusy, setDocBusy] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    const me = await ngoApi.me();
    if (!me.data) {
      router.replace("/ngo/login");
      return;
    }
    setUser(me.data);
    setPrefFunding(me.data.notify_funding_alerts);
    setPrefApps(me.data.notify_application_updates);
    if (me.data.profile) {
      const p = me.data.profile;
      setOrgName(p.organisation_name);
      setOrgType(p.organisation_type || "ngo");
      setRegType(p.registration_type ?? "");
      setRegNumber(p.registration_number ?? "");
      setYearEst(p.year_established ? String(p.year_established) : "");
      setStateVal(p.state ?? "");
      setDistrictsText((p.districts ?? []).join(", "));
      setSectorsText((p.focus_sectors ?? []).join(", "));
      setBudgetBand(p.annual_budget_band ?? "");
      setWebsiteUrl(p.website_url ?? "");
      setCapabilities(p.capabilities_summary ?? "");
      setHas12a(p.has_12a);
      setHas80g(p.has_80g);
      setHasCsr1(p.has_csr1);
      setHasFcra(p.has_fcra);
    }
    if (me.data.is_email_verified) {
      const [rRes, sRes, aRes, nRes] = await Promise.all([
        ngoApi.recommendations(),
        ngoApi.saved(),
        ngoApi.applications(),
        ngoApi.notifications(),
      ]);
      if (rRes.data) setRecs(rRes.data);
      if (sRes.data) setSaved(sRes.data);
      if (aRes.data) {
        setApps(aRes.data);
        const drafts: Record<string, { status: string; notes: string }> = {};
        aRes.data.forEach((row) => {
          drafts[row.opportunity.id] = { status: row.status, notes: row.notes ?? "" };
        });
        setAppDrafts(drafts);
      }
      if (nRes.data) setNotifs(nRes.data);
    } else {
      setRecs([]);
      setSaved([]);
      setApps([]);
      const nRes = await ngoApi.notifications();
      if (nRes.data) setNotifs(nRes.data);
    }
    const dRes = await ngoApi.documents();
    if (dRes.data) setDocs(dRes.data);
    setLoading(false);
  }, [router]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  async function saveProfile(e: FormEvent) {
    e.preventDefault();
    setProfileMsg(null);
    const res = await ngoApi.updateProfile({
      organisation_name: orgName.trim(),
      organisation_type: orgType.trim() || "ngo",
      registration_type: regType.trim() || null,
      registration_number: regNumber.trim() || null,
      year_established: yearEst.trim() ? Number(yearEst) : null,
      state: stateVal.trim() || null,
      districts: districtsText
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean),
      focus_sectors: sectorsText
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean),
      annual_budget_band: budgetBand.trim() || null,
      website_url: websiteUrl.trim() || null,
      capabilities_summary: capabilities.trim() || null,
      has_12a: has12a,
      has_80g: has80g,
      has_csr1: hasCsr1,
      has_fcra: hasFcra,
    });
    if (res.error) setProfileMsg(res.error);
    else {
      setProfileMsg("Profile saved. Match scores updated.");
      await loadAll();
    }
  }

  async function handleLogout() {
    await ngoApi.logout();
    router.replace("/ngo/login");
  }

  if (loading || !user) {
    return (
      <div className="mx-auto max-w-5xl px-4 py-16 text-center text-sm text-slate-600">
        Loading NGO dashboard...
      </div>
    );
  }

  const unread = notifs.filter((n) => !n.is_read).length;

  return (
    <div className="bg-surface-muted/60 py-10">
      <div className="mx-auto max-w-6xl space-y-6 px-4 sm:px-6 lg:px-8">
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-teal-700">
              NGO Workspace
            </p>
            <h1 className="mt-1 text-2xl font-bold text-navy-900">
              {user.profile?.organisation_name || user.full_name}
            </h1>
            <p className="text-sm text-slate-600">{user.email}</p>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3.5 py-2 text-xs font-semibold text-navy-900 hover:bg-slate-50"
          >
            <LogOut className="h-3.5 w-3.5" />
            Sign Out
          </button>
        </div>

        {!user.is_email_verified && (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
            <div>
              <p className="font-semibold">Email verification required for funding alerts</p>
              <p className="mt-0.5">
                Verify <strong>{user.email}</strong> to activate matched funding opportunity notifications.
              </p>
              {verifyMsg && <p className="mt-1 font-semibold text-teal-800">{verifyMsg}</p>}
            </div>
            <button
              type="button"
              onClick={async () => {
                setVerifyMsg(null);
                const res = await ngoApi.resendVerification(user.email);
                setVerifyMsg(res.data?.message || res.error || "Verification link requested.");
              }}
              className="rounded-lg bg-amber-700 px-3 py-1.5 font-semibold text-white hover:bg-amber-800"
            >
              Resend Verification Email
            </button>
          </div>
        )}

        {/* Tabs */}
        <div className="flex flex-wrap gap-2">
          {[
            { id: "matches" as TabKey, label: "Matches", icon: Sparkles },
            { id: "profile" as TabKey, label: "Organisation Profile", icon: UserCheck },
            { id: "saved" as TabKey, label: `Saved (${saved.length})`, icon: Bookmark },
            { id: "applications" as TabKey, label: `Applications (${apps.length})`, icon: ClipboardList },
            { id: "notifications" as TabKey, label: `Notifications (${unread})`, icon: Bell },
          ].map((t) => {
            const Icon = t.icon;
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => setTab(t.id)}
                className={`inline-flex items-center gap-1.5 rounded-lg border px-3.5 py-2 text-xs font-semibold ${
                  tab === t.id
                    ? "border-navy-900 bg-navy-900 text-white"
                    : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {t.label}
              </button>
            );
          })}
        </div>

        {actionMsg && (
          <p className="rounded-lg border border-teal-200 bg-teal-50 px-3 py-2 text-xs font-medium text-teal-900">
            {actionMsg}
          </p>
        )}

        {tab === "matches" && !user.is_email_verified && (
          <div className="rounded-xl border border-amber-200 bg-amber-50 p-6 text-sm text-amber-900 space-y-2">
            <p className="font-bold">Verify your email to unlock funding matches</p>
            <p className="text-xs">
              Recommendations, saved opportunities, and application tracking require a verified email address. You can still complete your organisation profile while waiting for verification.
            </p>
            <button
              type="button"
              onClick={async () => {
                setVerifyMsg(null);
                const res = await ngoApi.resendVerification(user.email);
                setVerifyMsg(res.data?.message || res.error || "Verification link requested.");
              }}
              className="rounded-lg bg-amber-700 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-amber-800"
            >
              Resend Verification Email
            </button>
          </div>
        )}

        {tab === "matches" && user.is_email_verified && (
          <div className="space-y-3">
            {recs.length === 0 ? (
              <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-600">
                No published opportunities are available to match yet. Complete your organisation profile so match scores compute automatically when opportunities are published.
              </div>
            ) : (
              recs.map((rec) => (
                <div key={rec.opportunity.id} className="rounded-xl border border-slate-200 bg-white p-5">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <Link
                        href={`/opportunities/${rec.opportunity.slug}`}
                        className="text-base font-bold text-navy-900 hover:text-teal-700"
                      >
                        {rec.opportunity.title}
                      </Link>
                      <p className="text-xs text-slate-500">
                        Status: {rec.eligibility_status.replace(/_/g, " ")}
                      </p>
                    </div>
                    <span className="rounded-full bg-teal-50 border border-teal-200 px-3 py-1 text-xs font-bold text-teal-900">
                      {rec.match_score}% match
                    </span>
                  </div>
                  {rec.reasons.length > 0 && (
                    <ul className="mt-3 space-y-1 text-xs text-emerald-800">
                      {rec.reasons.map((r) => (
                        <li key={r} className="flex items-center gap-1.5">
                          <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
                          {r}
                        </li>
                      ))}
                    </ul>
                  )}
                  {rec.insufficient_info.length > 0 && (
                    <p className="mt-2 text-xs text-amber-800">
                      Needs manual check: {rec.insufficient_info.join(" ")}
                    </p>
                  )}
                  <div className="mt-3 flex flex-wrap gap-2 border-t border-slate-100 pt-3">
                    <button
                      type="button"
                      onClick={async () => {
                        setActionMsg(null);
                        const res = await ngoApi.saveOpportunity(rec.opportunity.id);
                        setActionMsg(res.error || "Opportunity saved.");
                        if (!res.error) await loadAll();
                      }}
                      className="rounded-lg border border-slate-300 px-3 py-1 text-xs font-semibold text-navy-900 hover:bg-slate-50"
                    >
                      Save Opportunity
                    </button>
                    <button
                      type="button"
                      onClick={async () => {
                        setActionMsg(null);
                        const res = await ngoApi.upsertApplication(rec.opportunity.id, "interested");
                        setActionMsg(res.error || "Added to Applications tracker.");
                        if (!res.error) await loadAll();
                      }}
                      className="rounded-lg bg-navy-900 px-3 py-1 text-xs font-semibold text-white hover:bg-navy-800"
                    >
                      Track Application
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        )}

        {tab === "profile" && (
          <div className="space-y-6">
          <form onSubmit={saveProfile} className="rounded-xl border border-slate-200 bg-white p-6 space-y-4">
            <h2 className="text-base font-bold text-navy-900">Organisation Profile &amp; Registrations</h2>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <input value={orgName} onChange={(e) => setOrgName(e.target.value)} required placeholder="Organisation name *" className="rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              <select value={orgType} onChange={(e) => setOrgType(e.target.value)} className="rounded-lg border border-slate-300 px-3 py-2 text-sm">
                <option value="ngo">NGO / Nonprofit</option>
                <option value="trust">Public Charitable Trust</option>
                <option value="society">Registered Society</option>
                <option value="section_8">Section 8 Company</option>
                <option value="social_enterprise">Social Enterprise</option>
              </select>
              <input value={regType} onChange={(e) => setRegType(e.target.value)} placeholder="Legal structure / registration act" className="rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              <input value={regNumber} onChange={(e) => setRegNumber(e.target.value)} placeholder="Registration number" className="rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              <input type="number" min="1800" max="2100" value={yearEst} onChange={(e) => setYearEst(e.target.value)} placeholder="Year established (e.g. 2016)" className="rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              <input value={budgetBand} onChange={(e) => setBudgetBand(e.target.value)} placeholder="Annual budget band (e.g. Rs. 50L - 2Cr)" className="rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              <input value={stateVal} onChange={(e) => setStateVal(e.target.value)} placeholder="Primary operating state (e.g. Karnataka)" className="rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              <input value={districtsText} onChange={(e) => setDistrictsText(e.target.value)} placeholder="Districts / locations (comma-separated)" className="rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              <input value={sectorsText} onChange={(e) => setSectorsText(e.target.value)} placeholder="Focus sector slugs (comma-separated, e.g. education-literacy)" className="sm:col-span-2 rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              <input type="url" value={websiteUrl} onChange={(e) => setWebsiteUrl(e.target.value)} placeholder="Official website URL (https://...)" className="sm:col-span-2 rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              <textarea rows={3} value={capabilities} onChange={(e) => setCapabilities(e.target.value)} placeholder="Brief summary of experience, target beneficiaries, and capabilities..." className="sm:col-span-2 rounded-lg border border-slate-300 px-3 py-2 text-sm" />
            </div>
            <div className="flex flex-wrap gap-4 text-sm text-slate-700">
              {[
                { label: "12A Certified", checked: has12a, set: setHas12a },
                { label: "80G Certified", checked: has80g, set: setHas80g },
                { label: "CSR-1 Registered", checked: hasCsr1, set: setHasCsr1 },
                { label: "FCRA Registered", checked: hasFcra, set: setHasFcra },
              ].map((c) => (
                <label key={c.label} className="inline-flex items-center gap-2">
                  <input type="checkbox" checked={c.checked} onChange={(e) => c.set(e.target.checked)} />
                  {c.label}
                </label>
              ))}
            </div>
            {profileMsg && <p className="text-xs font-semibold text-teal-800">{profileMsg}</p>}
            <button type="submit" className="rounded-lg bg-forest-600 px-5 py-2 text-sm font-semibold text-white hover:bg-forest-700">
              Save Profile
            </button>
          </form>

          <div className="rounded-xl border border-slate-200 bg-white p-6 space-y-4">
            <div>
              <h2 className="text-base font-bold text-navy-900">Registration Documents</h2>
              <p className="mt-1 text-xs text-slate-600">
                Upload PDF, JPEG, or PNG certificates (max 5 MB each). Files are stored privately and reviewed by administrators before marking certificates verified.
              </p>
              <p className="mt-1 rounded-lg border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs text-amber-900">
                Security notice: uploaded files undergo format and structural validation only and have <strong>not</strong> undergone antivirus scanning.
              </p>
            </div>
            {docMsg && (
              <p className="rounded-lg border border-teal-200 bg-teal-50 px-3 py-2 text-xs font-medium text-teal-900">
                {docMsg}
              </p>
            )}
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              {[
                { key: "12a", label: "12A Registration Certificate" },
                { key: "80g", label: "80G Certificate" },
                { key: "csr1", label: "CSR-1 Registration Certificate" },
                { key: "fcra", label: "FCRA Certificate" },
              ].map((slot) => {
                const doc = docs.find((d) => d.document_type === slot.key);
                const isBusy = docBusy === slot.key;
                return (
                  <div
                    key={slot.key}
                    className="rounded-lg border border-slate-200 bg-slate-50/50 p-4 space-y-2.5"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <h3 className="text-sm font-semibold text-navy-900">{slot.label}</h3>
                      <span
                        className={`rounded-full px-2 py-0.5 text-[11px] font-semibold capitalize ${
                          doc?.verification_status === "verified"
                            ? "bg-emerald-100 text-emerald-800"
                            : doc?.verification_status === "rejected"
                              ? "bg-red-100 text-red-800"
                              : doc
                                ? "bg-amber-100 text-amber-800"
                                : "bg-slate-200 text-slate-600"
                        }`}
                      >
                        {doc ? doc.verification_status : "Not uploaded"}
                      </span>
                    </div>
                    {doc && (
                      <div className="text-xs text-slate-600 space-y-1">
                        <p className="truncate font-medium text-slate-800">{doc.original_filename}</p>
                        <p>
                          {(doc.file_size_bytes / 1024).toFixed(1)} KB &middot; Scan:{" "}
                          <span className="capitalize">{doc.security_scan_status}</span>
                        </p>
                        {doc.rejection_reason && (
                          <p className="rounded border border-red-200 bg-red-50 px-2 py-1 text-red-800">
                            Reason: {doc.rejection_reason}
                          </p>
                        )}
                      </div>
                    )}
                    <div className="flex flex-wrap items-center gap-2 pt-1">
                      <label className="cursor-pointer rounded-lg bg-navy-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-navy-800">
                        {isBusy ? "Uploading..." : doc ? "Replace" : "Upload"}
                        <input
                          type="file"
                          accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
                          className="hidden"
                          disabled={isBusy}
                          onChange={async (e) => {
                            const file = e.target.files?.[0];
                            e.target.value = "";
                            if (!file) return;
                            setDocBusy(slot.key);
                            setDocMsg(null);
                            const res = await ngoApi.uploadDocument(slot.key, file);
                            setDocBusy(null);
                            if (res.error) setDocMsg(res.error);
                            else {
                              setDocMsg(`${slot.label} uploaded and queued for admin verification.`);
                              await loadAll();
                            }
                          }}
                        />
                      </label>
                      {doc && (
                        <>
                          <button
                            type="button"
                            onClick={async () => {
                              setDocMsg(null);
                              const res = await ngoApi.documentDownloadUrl(slot.key);
                              if (res.error || !res.data) {
                                setDocMsg(res.error || "Unable to generate download link.");
                                return;
                              }
                              window.open(res.data.download_url, "_blank", "noopener,noreferrer");
                            }}
                            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-navy-900 hover:bg-slate-50"
                          >
                            Download
                          </button>
                          <button
                            type="button"
                            onClick={async () => {
                              setDocMsg(null);
                              const res = await ngoApi.deleteDocument(slot.key);
                              if (res.error) setDocMsg(res.error);
                              else {
                                setDocMsg(`${slot.label} deleted.`);
                                await loadAll();
                              }
                            }}
                            className="text-xs font-medium text-red-700 hover:underline"
                          >
                            Delete
                          </button>
                        </>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
          </div>
        )}

        {tab === "saved" && !user.is_email_verified && (
          <div className="rounded-xl border border-amber-200 bg-amber-50 p-6 text-sm text-amber-900">
            Please verify your email address to save and view bookmarked opportunities.
          </div>
        )}

        {tab === "saved" && user.is_email_verified && (
          <div className="rounded-xl border border-slate-200 bg-white p-6">
            {saved.length === 0 ? (
              <p className="text-sm text-slate-600">No saved opportunities yet.</p>
            ) : (
              <ul className="divide-y divide-slate-100 text-sm">
                {saved.map((row) => (
                  <li key={row.id} className="flex items-center justify-between py-3">
                    <Link href={`/opportunities/${row.opportunity.slug}`} className="font-semibold text-navy-900 hover:text-teal-700">
                      {row.opportunity.title}
                    </Link>
                    <button
                      type="button"
                      onClick={async () => { await ngoApi.removeSaved(row.opportunity.id); await loadAll(); }}
                      className="text-xs font-medium text-red-700 hover:underline"
                    >
                      Remove
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}

        {tab === "applications" && !user.is_email_verified && (
          <div className="rounded-xl border border-amber-200 bg-amber-50 p-6 text-sm text-amber-900">
            Please verify your email address to track grant applications.
          </div>
        )}

        {tab === "applications" && user.is_email_verified && (
          <div className="rounded-xl border border-slate-200 bg-white p-6">
            {apps.length === 0 ? (
              <p className="text-sm text-slate-600">No tracked applications yet.</p>
            ) : (
              <ul className="divide-y divide-slate-100 text-sm">
                {apps.map((row) => {
                  const draft = appDrafts[row.opportunity.id] ?? {
                    status: row.status,
                    notes: row.notes ?? "",
                  };
                  return (
                    <li key={row.id} className="space-y-2 py-4">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <Link
                          href={`/opportunities/${row.opportunity.slug}`}
                          className="font-semibold text-navy-900 hover:text-teal-700"
                        >
                          {row.opportunity.title}
                        </Link>
                        {row.submitted_at && (
                          <span className="text-xs text-slate-500">
                            Submitted: {formatDateTime(row.submitted_at)}
                          </span>
                        )}
                      </div>
                      <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
                        <select
                          aria-label={`Application status for ${row.opportunity.title}`}
                          value={draft.status}
                          onChange={(e) =>
                            setAppDrafts((d) => ({
                              ...d,
                              [row.opportunity.id]: { ...draft, status: e.target.value },
                            }))
                          }
                          className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                        >
                          <option value="interested">Interested</option>
                          <option value="preparing">Preparing</option>
                          <option value="applied">Applied</option>
                          <option value="submitted">Submitted</option>
                          <option value="under_review">Under review</option>
                          <option value="awarded">Awarded</option>
                          <option value="rejected">Rejected</option>
                          <option value="withdrawn">Withdrawn</option>
                        </select>
                        <input
                          value={draft.notes}
                          onChange={(e) =>
                            setAppDrafts((d) => ({
                              ...d,
                              [row.opportunity.id]: { ...draft, notes: e.target.value },
                            }))
                          }
                          placeholder="Notes or reference ID..."
                          className="flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
                        />
                        <button
                          type="button"
                          onClick={async () => {
                            setActionMsg(null);
                            const res = await ngoApi.upsertApplication(
                              row.opportunity.id,
                              draft.status,
                              draft.notes.trim() || undefined
                            );
                            setActionMsg(res.error || "Application updated.");
                            if (!res.error) await loadAll();
                          }}
                          className="rounded-lg bg-teal-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-teal-800"
                        >
                          Update
                        </button>
                        <button
                          type="button"
                          onClick={async () => {
                            setActionMsg(null);
                            const res = await ngoApi.removeApplication(row.opportunity.id);
                            setActionMsg(res.error || "Application removed.");
                            if (!res.error) await loadAll();
                          }}
                          className="text-xs font-medium text-red-700 hover:underline"
                        >
                          Remove
                        </button>
                      </div>
                    </li>
                  );
                })}
              </ul>
            )}
          </div>
        )}

        {tab === "notifications" && (
          <div className="space-y-4">
            <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
              <h2 className="text-sm font-bold text-navy-900">Email Notification Preferences</h2>
              <div className="space-y-2 text-sm text-slate-700">
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={prefFunding}
                    onChange={(e) => setPrefFunding(e.target.checked)}
                  />
                  Funding opportunity email alerts (requires verified email)
                </label>
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={prefApps}
                    onChange={(e) => setPrefApps(e.target.checked)}
                  />
                  Application status update emails
                </label>
                <label className="flex items-center gap-2 text-slate-500">
                  <input type="checkbox" checked disabled />
                  Important account and security emails (always enabled)
                </label>
              </div>
              {prefMsg && <p className="text-xs font-semibold text-teal-800">{prefMsg}</p>}
              <button
                type="button"
                onClick={async () => {
                  setPrefMsg(null);
                  const res = await ngoApi.updatePreferences({
                    notify_funding_alerts: prefFunding,
                    notify_application_updates: prefApps,
                  });
                  setPrefMsg(res.error || "Notification preferences saved.");
                  if (res.data) setUser(res.data);
                }}
                className="rounded-lg bg-navy-900 px-4 py-1.5 text-xs font-semibold text-white hover:bg-navy-800"
              >
                Save Preferences
              </button>
            </div>
            <div className="space-y-2.5">
            {notifs.length === 0 ? (
              <div className="rounded-xl border border-slate-200 bg-white p-6 text-sm text-slate-600">
                No notifications yet.
              </div>
            ) : (
              notifs.map((n) => (
                <div key={n.id} className={`rounded-xl border p-4 ${n.is_read ? "border-slate-200 bg-white" : "border-teal-200 bg-teal-50/50"}`}>
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-sm font-semibold text-navy-900">{n.title}</p>
                    <span className="text-xs text-slate-500">{formatDateTime(n.delivered_at)}</span>
                  </div>
                  <p className="mt-1 text-xs text-slate-700">{n.message}</p>
                  {!n.is_read && (
                    <button
                      type="button"
                      onClick={async () => { await ngoApi.markRead(n.id); await loadAll(); }}
                      className="mt-2 text-xs font-semibold text-teal-700 hover:underline"
                    >
                      Mark as read
                    </button>
                  )}
                </div>
              ))
            )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
