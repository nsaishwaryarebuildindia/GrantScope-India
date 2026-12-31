"use client";

import { useEffect, useState, FormEvent, useCallback } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Bell, Bookmark, CheckCircle2, ClipboardList, LogOut, Sparkles, UserCheck } from "lucide-react";
import {
  ngoApi,
  type ApplicationRow,
  type MatchRecommendation,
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
  const [stateVal, setStateVal] = useState("");
  const [sectorsText, setSectorsText] = useState("");
  const [has12a, setHas12a] = useState(false);
  const [has80g, setHas80g] = useState(false);
  const [hasCsr1, setHasCsr1] = useState(false);
  const [hasFcra, setHasFcra] = useState(false);
  const [profileMsg, setProfileMsg] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    const me = await ngoApi.me();
    if (!me.data) {
      router.replace("/ngo/login");
      return;
    }
    setUser(me.data);
    if (me.data.profile) {
      setOrgName(me.data.profile.organisation_name);
      setStateVal(me.data.profile.state ?? "");
      setSectorsText((me.data.profile.focus_sectors ?? []).join(", "));
      setHas12a(me.data.profile.has_12a);
      setHas80g(me.data.profile.has_80g);
      setHasCsr1(me.data.profile.has_csr1);
      setHasFcra(me.data.profile.has_fcra);
    }
    const [rRes, sRes, aRes, nRes] = await Promise.all([
      ngoApi.recommendations(),
      ngoApi.saved(),
      ngoApi.applications(),
      ngoApi.notifications(),
    ]);
    if (rRes.data) setRecs(rRes.data);
    if (sRes.data) setSaved(sRes.data);
    if (aRes.data) setApps(aRes.data);
    if (nRes.data) setNotifs(nRes.data);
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
      state: stateVal.trim() || null,
      focus_sectors: sectorsText
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean),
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

        {tab === "matches" && (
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
                </div>
              ))
            )}
          </div>
        )}

        {tab === "profile" && (
          <form onSubmit={saveProfile} className="rounded-xl border border-slate-200 bg-white p-6 space-y-4">
            <h2 className="text-base font-bold text-navy-900">Organisation Profile &amp; Registrations</h2>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <input value={orgName} onChange={(e) => setOrgName(e.target.value)} placeholder="Organisation name *" className="rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              <input value={stateVal} onChange={(e) => setStateVal(e.target.value)} placeholder="Operating state (e.g. Karnataka)" className="rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              <input value={sectorsText} onChange={(e) => setSectorsText(e.target.value)} placeholder="Focus sector slugs (comma-separated, e.g. education-literacy)" className="sm:col-span-2 rounded-lg border border-slate-300 px-3 py-2 text-sm" />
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
        )}

        {tab === "saved" && (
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

        {tab === "applications" && (
          <div className="rounded-xl border border-slate-200 bg-white p-6">
            {apps.length === 0 ? (
              <p className="text-sm text-slate-600">No tracked applications yet.</p>
            ) : (
              <ul className="divide-y divide-slate-100 text-sm">
                {apps.map((row) => (
                  <li key={row.id} className="flex items-center justify-between py-3">
                    <Link href={`/opportunities/${row.opportunity.slug}`} className="font-semibold text-navy-900 hover:text-teal-700">
                      {row.opportunity.title}
                    </Link>
                    <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold capitalize text-slate-700">
                      {row.status}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}

        {tab === "notifications" && (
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
        )}
      </div>
    </div>
  );
}
