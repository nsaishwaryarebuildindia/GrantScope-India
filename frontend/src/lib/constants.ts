export const SITE_NAME =
  process.env.NEXT_PUBLIC_SITE_NAME?.trim() || "GrantScope India";

export const SITE_URL =
  process.env.NEXT_PUBLIC_SITE_URL?.trim().replace(/\/+$/, "") ||
  "http://localhost:3000";

// Server-side (SSR) calls use server-only BACKEND_API_URL directly.
// Browser calls use relative same-origin paths ("") routed via Next.js rewrites
// so HttpOnly, Secure, SameSite=Lax cookies work reliably across Render domains.
export const API_BASE_URL =
  typeof window === "undefined"
    ? (process.env.BACKEND_API_URL?.trim() || "http://localhost:8000").replace(
        /\/+$/,
        ""
      )
    : "";

export interface CategoryFallbackMeta {
  name: string;
  slug: string;
  description: string;
  icon: string;
  /** Optional sector query used when a category maps cleanly to a seeded sector. */
  sectorSlug?: string;
}

export const PRIMARY_CATEGORIES: CategoryFallbackMeta[] = [
  {
    name: "CSR Funding",
    slug: "csr-funding",
    description:
      "Corporate Social Responsibility grants, RFPs, and partnership calls from Indian companies and corporate foundations.",
    icon: "building-2",
  },
  {
    name: "Government Grants & Schemes",
    slug: "government-grants-schemes",
    description:
      "Central and state government funding schemes, ministry grants, tenders, and public-sector calls for proposals.",
    icon: "landmark",
  },
  {
    name: "NGO & Foundation Grants",
    slug: "ngo-foundation-grants",
    description:
      "Grants and fellowships from philanthropic foundations, multilateral agencies, and nonprofit funding networks.",
    icon: "heart-handshake",
  },
  {
    name: "Skill Development & Education",
    slug: "skill-development-education",
    description:
      "Funding for vocational training, foundational literacy, STEM, higher education, and employability initiatives.",
    icon: "graduation-cap",
  },
  {
    name: "Environment & Sustainability",
    slug: "environment-sustainability",
    description:
      "Climate action, conservation, clean energy, water stewardship, waste management, and biodiversity grants.",
    icon: "leaf",
  },
  {
    name: "Rural Development & Livelihood",
    slug: "rural-development-livelihood",
    description:
      "Programs supporting smallholder farmers, FPOs, micro-enterprises, rural infrastructure, and income generation.",
    icon: "sprout",
  },
  {
    name: "Women Empowerment",
    slug: "women-empowerment",
    description:
      "Funding focused on women-led enterprises, self-help groups, gender equality, safety, and maternal health.",
    icon: "users",
  },
  {
    name: "Coffee Board",
    slug: "coffee-board",
    description:
      "Subsidies, research grants, extension schemes, and development announcements from the Coffee Board of India.",
    icon: "coffee",
  },
  {
    name: "Spices Board",
    slug: "spices-board",
    description:
      "Schemes, export promotion programs, quality improvement grants, and calls from the Spices Board of India.",
    icon: "sparkles",
  },
  {
    name: "Plantation Boards",
    slug: "plantation-boards",
    description:
      "Funding schemes and notices from India's statutory plantation boards (including Tea, Rubber, and allied boards).",
    icon: "trees",
  },
];

export const SEARCH_SUGGESTIONS = [
  "Education",
  "CSR Funding",
  "Rural Livelihood",
  "Climate Action",
  "Women Empowerment",
  "Coffee Board",
  "Spices Board",
];

export const OPPORTUNITY_TYPE_LABELS: Record<string, string> = {
  csr_funding: "CSR Funding",
  government_grant: "Government Grant",
  foundation_grant: "Foundation Grant",
  tender: "Tender",
  rfp: "RFP",
  call_for_proposals: "Call for Proposals",
  fellowship: "Fellowship",
  subsidy: "Subsidy",
  other: "Other",
};
