import { API_BASE_URL } from "@/lib/constants";
import type { OpportunityDetail, OpportunitySummary, PaginatedResponse } from "@/lib/types";

export interface AdminUser {
  id: string;
  email: string;
  full_name: string;
  role: "super_admin" | "editor" | "reviewer" | "viewer" | string;
  is_active: boolean;
  last_login_at: string | null;
  created_at: string;
}

export interface AdminOverviewStats {
  total_opportunities: number;
  published_opportunities: number;
  pending_approvals: number;
  discovered_opportunities: number;
  expiring_soon: number;
  expired_opportunities: number;
  active_sources: number;
  total_sources: number;
  failed_jobs: number;
  pending_verification_count: number;
}

export interface ChangeFieldDiff {
  detected_at?: string;
  has_funding_changes?: boolean;
  corrigendum_detected?: boolean;
  deadline_change_type?: "extended" | "reduced" | "added" | null;
  changed_fields?: string[];
  changes?: Record<string, { old?: unknown; new?: unknown; change_type?: string; added?: string[]; removed?: string[] }>;
  new_pdf_links?: string[];
  removed_pdf_links?: string[];
  proposed_values?: Record<string, unknown>;
  summary?: string;
  resolution?: "pending" | "approved" | "dismissed" | string;
  resolved_at?: string;
  dismiss_reason?: string;
}

export interface VerificationRecord {
  id: string;
  opportunity_id: string;
  verifier_type: string;
  verified_by_admin_id: string | null;
  decision: string;
  source_authentic: boolean | null;
  deadline_verified: boolean | null;
  url_reachable: boolean | null;
  notes: string | null;
  field_diff?: ChangeFieldDiff | null;
  created_at: string;
}

export interface PendingChangeReviewItem {
  verification_record_id: string;
  opportunity_id: string;
  opportunity_title: string;
  opportunity_slug: string;
  opportunity_status: string;
  admin_approval_status: string;
  original_source_url: string;
  detected_at: string;
  notes: string | null;
  field_diff: ChangeFieldDiff;
  original_values: Record<string, unknown>;
}

export interface AdminOpportunityDetailResponse {
  opportunity: OpportunityDetail;
  verification_history: VerificationRecord[];
}

export interface SourceRecord {
  id: string;
  source_name: string;
  source_url: string;
  source_type: string;
  monitoring_method: string;
  monitoring_frequency_minutes: number;
  is_active: boolean;
  is_trusted_source: boolean;
  auto_publish_eligible: boolean;
  respects_robots_txt: boolean;
  last_checked_at: string | null;
  last_successful_check_at: string | null;
  consecutive_failures: number;
  monitoring_config: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface SourceCheck {
  id: string;
  source_id: string;
  started_at: string;
  completed_at: string | null;
  status: string;
  http_status: number | null;
  items_discovered: number;
  items_new: number;
  error_message: string | null;
}

export interface ExtractionJob {
  id: string;
  target_url: string;
  job_type: string;
  status: string;
  attempts: number;
  max_attempts: number;
  ai_provider: string | null;
  ai_model: string | null;
  error_message: string | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface AutomationLog {
  id: string;
  module_name: string;
  level: string;
  event_type: string;
  message: string;
  source_id: string | null;
  opportunity_id: string | null;
  job_id: string | null;
  details: Record<string, unknown> | null;
  created_at: string;
}

export interface AutomationOverview {
  total_sources: number;
  active_sources: number;
  queued_jobs: number;
  processing_jobs: number;
  completed_jobs: number;
  failed_jobs: number;
  pending_verification: number;
  recent_checks: SourceCheck[];
}

export interface SafeSettings {
  site_name: string;
  environment: string;
  ai_provider: string;
  gemini_configured: boolean;
  auto_publish_trusted_sources: boolean;
  worker_respect_robots_txt: boolean;
  worker_request_timeout_seconds: number;
  worker_rate_limit_delay_seconds: number;
  access_token_expire_minutes: number;
  secret_key_configured: boolean;
}

export interface LinkedInStatusResponse {
  configured: boolean;
  encryption_configured: boolean;
  connected: boolean;
  status: string;
  organization_name: string | null;
  organization_urn: string | null;
  scopes: string | null;
  token_expires_at: string | null;
  last_sync_at: string | null;
  last_successful_sync_at: string | null;
  last_error: string | null;
  post_counts: Record<string, number>;
}

export interface LinkedInOAuthStartResponse {
  authorization_url: string;
  state: string;
  expires_in_seconds: number;
}

export interface LinkedInSyncResponse {
  received: number;
  staged: number;
  change_detected: number;
  duplicate: number;
  non_funding_skipped: number;
  failed: number;
}

export interface LinkedInIngestedPost {
  id: string;
  post_urn: string;
  post_url: string | null;
  published_at_linkedin: string | null;
  extraction_status: string;
  opportunity_id: string | null;
  created_at: string;
}

export interface LinkedInSyncHistoryItem {
  id: string;
  level: string;
  event_type: string;
  message: string;
  details: Record<string, number | string> | null;
  created_at: string;
}

export interface AdminApiResult<T> {
  data: T | null;
  error: string | null;
  status: number;
}

const V1 = `${API_BASE_URL}/api/v1`;

async function adminFetch<T>(
  path: string,
  init?: RequestInit
): Promise<AdminApiResult<T>> {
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
        if (body?.error?.message) msg = String(body.error.message);
        else if (typeof body?.detail === "string") msg = body.detail;
      } catch {
        // Keep status message fallback.
      }
      return { data: null, error: msg, status: res.status };
    }

    const data = (await res.json()) as T;
    return { data, error: null, status: res.status };
  } catch {
    return {
      data: null,
      error: "Unable to reach the backend API. Confirm FastAPI is running.",
      status: 0,
    };
  }
}

export const adminApi = {
  login: (email: string, password: string) =>
    adminFetch<{ user: AdminUser; expires_in: number }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  logout: () => adminFetch<{ message: string }>("/auth/logout", { method: "POST" }),
  me: () => adminFetch<AdminUser>("/auth/me"),
  overview: () => adminFetch<AdminOverviewStats>("/admin/overview"),
  listOpportunities: (params: Record<string, string | number | undefined>) => {
    const sp = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && String(v).trim() !== "") sp.set(k, String(v));
    });
    const qs = sp.toString();
    return adminFetch<PaginatedResponse<OpportunitySummary>>(
      `/admin/opportunities${qs ? `?${qs}` : ""}`
    );
  },
  getOpportunity: (id: string) =>
    adminFetch<AdminOpportunityDetailResponse>(`/admin/opportunities/${id}`),
  createOpportunity: (payload: Record<string, unknown>) =>
    adminFetch<AdminOpportunityDetailResponse>("/admin/opportunities", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateOpportunity: (id: string, payload: Record<string, unknown>) =>
    adminFetch<AdminOpportunityDetailResponse>(`/admin/opportunities/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  approveOpportunity: (id: string, payload: { notes?: string; source_authentic?: boolean; deadline_verified?: boolean; url_reachable?: boolean }) =>
    adminFetch<AdminOpportunityDetailResponse>(`/admin/opportunities/${id}/approve`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listPendingChanges: () =>
    adminFetch<PendingChangeReviewItem[]>("/admin/changes/pending"),
  approveOpportunityChange: (
    id: string,
    payload: { notes?: string; source_authentic?: boolean; deadline_verified?: boolean; url_reachable?: boolean }
  ) =>
    adminFetch<AdminOpportunityDetailResponse>(`/admin/opportunities/${id}/approve-change`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  dismissOpportunityChange: (id: string, reason: string) =>
    adminFetch<AdminOpportunityDetailResponse>(`/admin/opportunities/${id}/dismiss-change`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    }),
  rejectOpportunity: (id: string, reason: string) =>
    adminFetch<AdminOpportunityDetailResponse>(`/admin/opportunities/${id}/reject`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    }),
  publishOpportunity: (id: string) =>
    adminFetch<AdminOpportunityDetailResponse>(`/admin/opportunities/${id}/publish`, {
      method: "POST",
    }),
  unpublishOpportunity: (id: string) =>
    adminFetch<AdminOpportunityDetailResponse>(`/admin/opportunities/${id}/unpublish`, {
      method: "POST",
    }),
  listSources: () => adminFetch<SourceRecord[]>("/admin/sources"),
  createSource: (payload: Record<string, unknown>) =>
    adminFetch<SourceRecord>("/admin/sources", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateSource: (id: string, payload: Record<string, unknown>) =>
    adminFetch<SourceRecord>(`/admin/sources/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  automationOverview: () => adminFetch<AutomationOverview>("/admin/automation/overview"),
  automationJobs: (status?: string) =>
    adminFetch<ExtractionJob[]>(
      `/admin/automation/jobs${status ? `?status=${encodeURIComponent(status)}` : ""}`
    ),
  automationLogs: () => adminFetch<AutomationLog[]>("/admin/automation/logs"),
  listUsers: () => adminFetch<AdminUser[]>("/admin/users"),
  createUser: (payload: { email: string; full_name: string; password: string; role: string }) =>
    adminFetch<AdminUser>("/admin/users", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateUser: (id: string, payload: { full_name?: string; role?: string; is_active?: boolean }) =>
    adminFetch<AdminUser>(`/admin/users/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  settings: () => adminFetch<SafeSettings>("/admin/settings"),
  linkedinStatus: () => adminFetch<LinkedInStatusResponse>("/admin/linkedin/status"),
  linkedinOAuthStart: () =>
    adminFetch<LinkedInOAuthStartResponse>("/admin/linkedin/oauth/start"),
  linkedinOAuthCallback: (code: string, state: string) =>
    adminFetch<LinkedInStatusResponse>("/admin/linkedin/oauth/callback", {
      method: "POST",
      body: JSON.stringify({ code, state }),
    }),
  linkedinDisconnect: () =>
    adminFetch<LinkedInStatusResponse>("/admin/linkedin/disconnect", {
      method: "POST",
    }),
  linkedinSync: (count = 20) =>
    adminFetch<LinkedInSyncResponse>(`/admin/linkedin/sync?count=${count}`, {
      method: "POST",
    }),
  linkedinPosts: (limit = 30) =>
    adminFetch<LinkedInIngestedPost[]>(`/admin/linkedin/posts?limit=${limit}`),
  linkedinHistory: (limit = 20) =>
    adminFetch<LinkedInSyncHistoryItem[]>(`/admin/linkedin/history?limit=${limit}`),
};
