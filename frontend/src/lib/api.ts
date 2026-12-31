import { API_BASE_URL } from "@/lib/constants";
import type {
  CategoryRead,
  HealthResponse,
  NewsletterSubscribeRequest,
  NewsletterSubscribeResponse,
  OpportunityDetail,
  OpportunityQueryParams,
  OpportunitySummary,
  OrganisationRead,
  PaginatedResponse,
  PlatformStats,
  SectorRead,
} from "@/lib/types";

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export interface ApiResult<T> {
  data: T | null;
  error: string | null;
  status: number;
}

const V1 = `${API_BASE_URL}/api/v1`;

async function requestJson<T>(
  url: string,
  init?: RequestInit & { next?: { revalidate?: number } }
): Promise<ApiResult<T>> {
  try {
    const response = await fetch(url, {
      ...init,
      headers: {
        Accept: "application/json",
        ...(init?.body ? { "Content-Type": "application/json" } : {}),
        ...init?.headers,
      },
      cache: init?.cache ?? "no-store",
    });

    if (!response.ok) {
      let message = `Request failed (${response.status})`;
      try {
        const errBody = await response.json();
        if (errBody?.error?.message) {
          message = String(errBody.error.message);
        } else if (errBody?.detail) {
          message =
            typeof errBody.detail === "string"
              ? errBody.detail
              : "Invalid request.";
        }
      } catch {
        // Keep fallback HTTP status message.
      }
      return { data: null, error: message, status: response.status };
    }

    const data = (await response.json()) as T;
    return { data, error: null, status: response.status };
  } catch {
    return {
      data: null,
      error:
        "Unable to connect to the funding intelligence API. Please ensure the backend service is running.",
      status: 0,
    };
  }
}

function buildOpportunityQuery(params: OpportunityQueryParams): string {
  const sp = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && String(value).trim() !== "") {
      sp.set(key, String(value).trim());
    }
  });
  const qs = sp.toString();
  return qs ? `?${qs}` : "";
}

export async function fetchHealth(): Promise<ApiResult<HealthResponse>> {
  return requestJson<HealthResponse>(`${V1}/health`);
}

export async function fetchStats(): Promise<ApiResult<PlatformStats>> {
  return requestJson<PlatformStats>(`${V1}/stats`);
}

export async function fetchCategories(): Promise<ApiResult<CategoryRead[]>> {
  return requestJson<CategoryRead[]>(`${V1}/categories`);
}

export async function fetchCategoryBySlug(
  slug: string
): Promise<ApiResult<CategoryRead>> {
  return requestJson<CategoryRead>(`${V1}/categories/${encodeURIComponent(slug)}`);
}

export async function fetchSectors(): Promise<ApiResult<SectorRead[]>> {
  return requestJson<SectorRead[]>(`${V1}/sectors`);
}

export async function fetchOrganisations(): Promise<ApiResult<OrganisationRead[]>> {
  return requestJson<OrganisationRead[]>(`${V1}/organisations`);
}

export async function fetchOpportunities(
  params: OpportunityQueryParams = {}
): Promise<ApiResult<PaginatedResponse<OpportunitySummary>>> {
  const query = buildOpportunityQuery(params);
  return requestJson<PaginatedResponse<OpportunitySummary>>(
    `${V1}/opportunities${query}`
  );
}

export async function fetchFeaturedOpportunities(
  limit = 6
): Promise<ApiResult<OpportunitySummary[]>> {
  return requestJson<OpportunitySummary[]>(
    `${V1}/opportunities/featured?limit=${limit}`
  );
}

export async function fetchClosingSoonOpportunities(
  days = 30,
  limit = 6
): Promise<ApiResult<OpportunitySummary[]>> {
  return requestJson<OpportunitySummary[]>(
    `${V1}/opportunities/closing-soon?days=${days}&limit=${limit}`
  );
}

export async function fetchOpportunityBySlug(
  slug: string
): Promise<ApiResult<OpportunityDetail>> {
  return requestJson<OpportunityDetail>(
    `${V1}/opportunities/${encodeURIComponent(slug)}`
  );
}

export async function subscribeNewsletter(
  payload: NewsletterSubscribeRequest
): Promise<ApiResult<NewsletterSubscribeResponse>> {
  return requestJson<NewsletterSubscribeResponse>(`${V1}/newsletter/subscribe`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
