import { OPPORTUNITY_TYPE_LABELS } from "@/lib/constants";

export function formatDate(value: string | null | undefined): string {
  if (!value) return "Not specified";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Not specified";
  return new Intl.DateTimeFormat("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
  }).format(date);
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return "Not specified";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Not specified";
  return new Intl.DateTimeFormat("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
  }).format(date);
}

export function formatFundingAmount(
  text: string | null | undefined,
  min?: string | number | null,
  max?: string | number | null,
  currency?: string | null
): string {
  if (text && text.trim().length > 0) return text.trim();
  const unit = currency || "INR";
  const fmt = (val: string | number) => {
    const num = Number(val);
    if (!Number.isFinite(num)) return String(val);
    return new Intl.NumberFormat("en-IN", {
      style: unit === "INR" ? "currency" : "decimal",
      currency: unit === "INR" ? "INR" : undefined,
      maximumFractionDigits: 0,
    }).format(num);
  };

  if (min != null && max != null) return `${fmt(min)} – ${fmt(max)}`;
  if (min != null) return `From ${fmt(min)}`;
  if (max != null) return `Up to ${fmt(max)}`;
  return "Not specified";
}

export function formatOpportunityType(value: string | null | undefined): string {
  if (!value) return "Not specified";
  return OPPORTUNITY_TYPE_LABELS[value] ?? value.replace(/_/g, " ");
}

export function getDeadlineMeta(
  deadline: string | null | undefined,
  openingDate?: string | null
): {
  label: string;
  tone: "open" | "upcoming" | "soon" | "expired" | "unspecified";
} {
  const today = new Date();
  today.setHours(0, 0, 0, 0);

  if (deadline) {
    const target = new Date(deadline);
    if (!Number.isNaN(target.getTime())) {
      target.setHours(0, 0, 0, 0);
      const diffDays = Math.round((target.getTime() - today.getTime()) / 86400000);
      if (diffDays < 0) return { label: "Closed", tone: "expired" };
      if (openingDate) {
        const opens = new Date(openingDate);
        if (!Number.isNaN(opens.getTime())) {
          opens.setHours(0, 0, 0, 0);
          if (opens.getTime() > today.getTime()) {
            return { label: "Upcoming", tone: "upcoming" };
          }
        }
      }
      if (diffDays === 0) return { label: "Closes today", tone: "soon" };
      if (diffDays <= 30) return { label: `${diffDays}d left`, tone: "soon" };
      return { label: "Open", tone: "open" };
    }
  }

  // Only treat as upcoming when openingDate is explicitly in the future.
  if (openingDate) {
    const opens = new Date(openingDate);
    if (!Number.isNaN(opens.getTime())) {
      opens.setHours(0, 0, 0, 0);
      if (opens.getTime() > today.getTime()) {
        return { label: "Upcoming", tone: "upcoming" };
      }
    }
  }

  return { label: "Rolling / Not specified", tone: "unspecified" };
}
