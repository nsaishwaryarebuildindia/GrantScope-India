"use client";

import { useEffect, useState, FormEvent, useCallback } from "react";
import { AdminShell } from "@/components/admin/AdminShell";
import { adminApi, type AdminUser } from "@/lib/admin-api";
import { formatDateTime } from "@/lib/format";

export default function AdminUsersPage() {
  return (
    <AdminShell
      title="Admin Users"
      subtitle="Manage role-based administrator accounts (super_admin only)."
    >
      {(user) => <UsersContent currentUser={user} />}
    </AdminShell>
  );
}

function UsersContent({ currentUser }: { currentUser: AdminUser }) {
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState("reviewer");
  const [msg, setMsg] = useState<string | null>(null);

  const load = useCallback(async () => {
    const res = await adminApi.listUsers();
    if (res.data) setUsers(res.data);
    else setError(res.error || "Unable to load admin users.");
  }, []);

  useEffect(() => {
    if (currentUser.role === "super_admin") {
      load();
    } else {
      setError("Only super_admin users can view or manage admin accounts.");
    }
  }, [currentUser.role, load]);

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    setMsg(null);
    const res = await adminApi.createUser({
      email: email.trim(),
      full_name: fullName.trim(),
      password,
      role,
    });
    if (res.error) {
      setMsg(res.error);
      return;
    }
    setEmail("");
    setFullName("");
    setPassword("");
    setMsg("Admin account created.");
    await load();
  }

  if (error && users.length === 0) {
    return (
      <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
        {error}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <form
        onSubmit={handleCreate}
        className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-3"
      >
        <h2 className="text-sm font-bold text-navy-900">Create Admin User</h2>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <input
            required
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="Email *"
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            required
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            placeholder="Full name *"
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            required
            type="password"
            minLength={12}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Password (min 12 chars) *"
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <select
            value={role}
            onChange={(e) => setRole(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          >
            <option value="viewer">Viewer</option>
            <option value="reviewer">Reviewer</option>
            <option value="editor">Editor</option>
            <option value="super_admin">Super Admin</option>
          </select>
        </div>
        {msg && <p className="text-xs font-medium text-teal-800">{msg}</p>}
        <button
          type="submit"
          className="rounded-lg bg-navy-900 px-4 py-2 text-xs font-semibold text-white hover:bg-navy-800"
        >
          Add Admin User
        </button>
      </form>

      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-xs">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Name</th>
              <th className="px-4 py-3">Email</th>
              <th className="px-4 py-3">Role</th>
              <th className="px-4 py-3">Last Login</th>
              <th className="px-4 py-3">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {users.map((u) => (
              <tr key={u.id}>
                <td className="px-4 py-3 font-medium text-navy-900">{u.full_name}</td>
                <td className="px-4 py-3 text-slate-600">{u.email}</td>
                <td className="px-4 py-3 capitalize text-slate-700">
                  {u.role.replace("_", " ")}
                </td>
                <td className="px-4 py-3 text-xs text-slate-500">
                  {formatDateTime(u.last_login_at)}
                </td>
                <td className="px-4 py-3 text-xs font-semibold">
                  {u.is_active ? "Active" : "Inactive"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
