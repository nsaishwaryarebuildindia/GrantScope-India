"use client";

import { useEffect, useState, ReactNode } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  Briefcase,
  Compass,
  GitCompareArrows,
  Globe,
  LayoutDashboard,
  LogOut,
  Mail,
  Menu,
  Settings,
  Share2,
  Users,
  X,
} from "lucide-react";
import { adminApi, type AdminUser } from "@/lib/admin-api";
import { SITE_NAME } from "@/lib/constants";

const NAV_ITEMS = [
  { href: "/admin/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/admin/opportunities", label: "Opportunities", icon: Briefcase },
  { href: "/admin/changes", label: "Change Review", icon: GitCompareArrows },
  { href: "/admin/sources", label: "Sources", icon: Globe },
  { href: "/admin/linkedin", label: "LinkedIn", icon: Share2 },
  { href: "/admin/automation", label: "Automation", icon: Activity },
  { href: "/admin/ngos", label: "NGO Accounts", icon: Compass },
  { href: "/admin/contacts", label: "Contact Inbox", icon: Mail },
  { href: "/admin/users", label: "Admin Users", icon: Users },
  { href: "/admin/settings", label: "Settings", icon: Settings },
];

interface AdminShellProps {
  title: string;
  subtitle?: string;
  children: (user: AdminUser) => ReactNode;
}

export function AdminShell({ title, subtitle, children }: AdminShellProps) {
  const pathname = usePathname();
  const router = useRouter();
  const [user, setUser] = useState<AdminUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    let active = true;
    adminApi.me().then((res) => {
      if (!active) return;
      if (res.data) {
        setUser(res.data);
        setLoading(false);
      } else {
        router.replace("/admin/login");
      }
    });
    return () => {
      active = false;
    };
  }, [router]);

  async function handleLogout() {
    await adminApi.logout();
    router.replace("/admin/login");
  }

  if (loading || !user) {
    return (
      <div className="fixed inset-0 z-50 flex items-center justify-center bg-surface-muted">
        <div className="text-center">
          <div className="mx-auto mb-3 h-8 w-8 animate-spin rounded-full border-2 border-navy-900 border-t-transparent" />
          <p className="text-sm font-medium text-slate-600">
            Verifying admin session...
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="fixed inset-0 z-50 flex overflow-hidden bg-surface-muted">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col bg-navy-950 text-slate-200 lg:flex">
        <div className="flex h-16 items-center gap-2.5 border-b border-white/10 px-5">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-teal-600 text-white">
            <Compass className="h-4 w-4" aria-hidden="true" />
          </span>
          <div className="leading-tight">
            <span className="block text-sm font-bold text-white">{SITE_NAME}</span>
            <span className="block text-[11px] text-teal-300">Admin Console</span>
          </div>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active =
              pathname === item.href || pathname.startsWith(`${item.href}/`);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                  active
                    ? "bg-teal-600 text-white"
                    : "text-slate-300 hover:bg-white/10 hover:text-white"
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                {item.label}
              </Link>
            );
          })}
        </nav>

        <div className="border-t border-white/10 p-4">
          <div className="mb-3">
            <p className="truncate text-sm font-semibold text-white">
              {user.full_name}
            </p>
            <p className="truncate text-xs text-slate-400">{user.email}</p>
            <span className="mt-1.5 inline-block rounded bg-white/10 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-teal-200">
              {user.role.replace("_", " ")}
            </span>
          </div>
          <div className="flex flex-col gap-1.5">
            <Link
              href="/"
              className="rounded-lg border border-white/15 px-3 py-1.5 text-center text-xs font-medium text-slate-200 hover:bg-white/10"
            >
              View Public Site
            </Link>
            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-white/10 px-3 py-1.5 text-xs font-semibold text-white hover:bg-red-600/80"
            >
              <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
              Sign Out
            </button>
          </div>
        </div>
      </aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/50"
            onClick={() => setMobileOpen(false)}
          />
          <div className="relative flex w-64 flex-col bg-navy-950 text-slate-200">
            <div className="flex h-16 items-center justify-between border-b border-white/10 px-4">
              <span className="text-sm font-bold text-white">{SITE_NAME} Admin</span>
              <button
                type="button"
                onClick={() => setMobileOpen(false)}
                className="rounded p-1 text-slate-300 hover:text-white"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <nav className="flex-1 space-y-1 p-3">
              {NAV_ITEMS.map((item) => {
                const Icon = item.icon;
                const active =
                  pathname === item.href || pathname.startsWith(`${item.href}/`);
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    onClick={() => setMobileOpen(false)}
                    className={`flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium ${
                      active
                        ? "bg-teal-600 text-white"
                        : "text-slate-300 hover:bg-white/10"
                    }`}
                  >
                    <Icon className="h-4 w-4" />
                    {item.label}
                  </Link>
                );
              })}
            </nav>
            <div className="border-t border-white/10 p-4">
              <button
                type="button"
                onClick={handleLogout}
                className="w-full rounded-lg bg-white/10 px-3 py-2 text-xs font-semibold text-white hover:bg-red-600/80"
              >
                Sign Out
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        <header className="flex h-16 shrink-0 items-center justify-between border-b border-slate-200 bg-white px-4 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open admin menu"
              className="rounded-lg border border-slate-200 p-2 text-slate-700 hover:bg-slate-50 lg:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div>
              <h1 className="text-lg font-bold text-navy-900">{title}</h1>
              {subtitle && (
                <p className="hidden text-xs text-slate-500 sm:block">{subtitle}</p>
              )}
            </div>
          </div>
          <span className="hidden rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-700 sm:inline-block">
            {user.email}
          </span>
        </header>

        <main className="flex-1 overflow-y-auto p-4 sm:p-6">
          <div className="mx-auto max-w-7xl">{children(user)}</div>
        </main>
      </div>
    </div>
  );
}
