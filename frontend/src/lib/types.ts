export interface OpportunityRef {
  id: string;
  name: string;
  slug: string;
}

export interface OpportunitySummary {
  id: string;
  slug: string;
  title: string;
  organisation_name: string | null;
  organisation: OpportunityRef | null;
  category: OpportunityRef | null;
  sector: OpportunityRef | null;
  opportunity_type: string;
  short_description: string | null;
  geographic_eligibility: string | null;
  state_eligibility: string[] | null;
  funding_amount_text: string | null;
  currency: string | null;
  opening_date?: string | null;
  application_deadline: string | null;
  published_at: string | null;
  last_verified_at: string | null;
  eligible_applicants: string | null;
  original_source_url: string | null;
  status: string;
  is_featured: boolean;
}

export interface OpportunityDetail extends OpportunitySummary {
  organisation_website: string | null;
  description: string | null;
  funding_amount_min: string | number | null;
  funding_amount_max: string | number | null;
  district_eligibility: string[] | null;
  registration_requirements: string | null;
  required_documents: string[] | null;
  opening_date: string | null;
  announcement_date: string | null;
  official_application_url: string | null;
  original_source_url: string;
  financial_year?: string | null;
  ai_extraction_confidence: string | number | null;
  admin_approval_status: string;
  created_at: string;
  updated_at: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface PlatformStats {
  total_published_opportunities: number;
  open_opportunities: number;
  funding_organisations: number;
  opportunities_added_recently: number;
}

export interface HealthResponse {
  status: string;
  service: string;
  environment: string;
  database_connected: boolean;
  database_error: string | null;
  ai_provider: string;
  gemini_configured: boolean;
}

export interface CategoryRead {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  icon: string | null;
  display_order: number;
  is_active: boolean;
  opportunity_count: number;
}

export interface SectorRead {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  is_active: boolean;
  opportunity_count: number;
}

export interface OrganisationRead {
  id: string;
  name: string;
  slug: string;
  organisation_type: string;
  website_url: string | null;
  description: string | null;
  headquarters_state: string | null;
  is_verified: boolean;
  opportunity_count: number;
}

export interface NewsletterSubscribeRequest {
  email: string;
  organisation_name?: string;
  preferred_categories?: string[];
}

export interface NewsletterSubscribeResponse {
  id: string;
  email: string;
  organisation_name: string | null;
  is_active: boolean;
  subscribed_at: string;
  message: string;
}

export interface OpportunityQueryParams {
  q?: string;
  category?: string;
  opportunity_type?: string;
  sector?: string;
  organisation?: string;
  state?: string;
  district?: string;
  min_amount?: string;
  max_amount?: string;
  deadline_before?: string;
  deadline_after?: string;
  eligibility?: string;
  status?: "open" | "upcoming" | "closing_soon" | "expired" | "published";
  sort?: "newest" | "oldest" | "closing_soon" | "organisation_name" | "funding_amount" | "relevance";
  page?: number;
  page_size?: number;
}
