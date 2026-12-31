import { API_BASE_URL } from "@/lib/constants";
import type { OpportunitySummary } from "@/lib/types";

export interface NGOProfile {
  id: string;
  organisation_name: string;
  organisation_type: string;
  registration_type: string | null;
  registration_number: string | null;
  year_established: number | null;
  state: string | null;
  districts: string[] | null;
  focus_sectors: string[] | null;
  capabilities_summary: string | null;
  annual_budget_band: string | null;
  website_url: string | null;
  has_12a: boolean;
  has_80g: boolean;
  has_csr1: boolean;
  has_fcra: boolean;
}

export interface NGOUser {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  profile: NGOProfile | null;
}

export interface MatchRecommendation {
  opportunity: OpportunitySummary;
  match_score: number;
  eligibility_status: string;
  reasons: string[];
  insufficient_info: string[];
}

export interface SavedOppRow {
  id: string;
  notes: string | null;
  saved_at: string;
  opportunity: OpportunitySummary;
}

export interface ApplicationRow {
  id: string;
  status: string;
  notes: string | null;
  submitted_at: string | null;
  opportunity: OpportunitySummary;
}

export interface NGONotification {
  id: string;
  category: string;
  title: string;
  message: string;
  channel: string;
  delivery_status: string;
  is_read: boolean;
  delivered_at: string;
}

export interface ApiResult<T> {
  data: T | null;
  error: string | null;
  status: number;
}

const V1 = `${API_BASE_URL}/api/v1`;

async function ngoFetch<T>(path: string, init?: RequestInit): Promise<ApiResult<T>> {
  try {
    const res = await fetch(`${V1}${path}`, {
      ...init,
      credentials: "include",
      headers: {
        Accept: "application/json",
        ...(init?.body ? { "Content-Type": "application/json" } : {}),
        ...init?.headers,
      },
      cache: "no-store",
    });
    if (!res.ok) {
      let msg = `Request failed (${res.status})`;
      try {
        const body = await res.json();
        if (typeof body?.detail === "string") msg = body.detail;
        else if (body?.error?.message) msg = String(body.error.message);
      } catch {
        // fallback
      }
      return { data: null, error: msg, status: res.status };
    }
    return { data: (await res.json()) as T, error: null, status: res.status };
  } catch {
    return { data: null, error: "Unable to connect to the backend API.", status: 0 };
  }
}

export const ngoApi = {
  register: (payload: { email: string; full_name: string; organisation_name: string; password: string }) =>
    ngoFetch<NGOUser>("/ngo/register", { method: "POST", body: JSON.stringify(payload) }),
  login: (email: string, password: string) =>
    ngoFetch<{ user: NGOUser; expires_in: number }>("/ngo/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  logout: () => ngoFetch<{ message: string }>("/ngo/logout", { method: "POST" }),
  me: () => ngoFetch<NGOUser>("/ngo/me"),
  updateProfile: (payload: Partial<NGOProfile>) =>
    ngoFetch<NGOProfile>("/ngo/profile", { method: "PUT", body: JSON.stringify(payload) }),
  recommendations: () => ngoFetch<MatchRecommendation[]>("/ngo/recommendations"),
  saved: () => ngoFetch<SavedOppRow[]>("/ngo/saved"),
  saveOpportunity: (opportunity_id: string, notes?: string) =>
    ngoFetch<{ id: string; status: string }>("/ngo/saved", {
      method: "POST",
      body: JSON.stringify({ opportunity_id, notes }),
    }),
  removeSaved: (opportunity_id: string) =>
    ngoFetch<{ status: string }>(`/ngo/saved/${opportunity_id}`, { method: "DELETE" }),
  applications: () => ngoFetch<ApplicationRow[]>("/ngo/applications"),
  upsertApplication: (opportunity_id: string, status: string, notes?: string) =>
    ngoFetch<{ id: string; status: string }>("/ngo/applications", {
      method: "POST",
      body: JSON.stringify({ opportunity_id, status, notes }),
    }),
  notifications: () => ngoFetch<NGONotification[]>("/ngo/notifications"),
  markRead: (id: string) =>
    ngoFetch<{ status: string }>(`/ngo/notifications/${id}/read`, { method: "POST" }),
};
